# BACKTEST REPORT — SMC/ICT Model 1 on XAUUSD Daily (2007–2023)

> **Yeh pehla real backtest hai** jo is poori research chain me hua. Isse pehle sirf
> literature/theory aur verified code tha. Yahan rules ko **real historical data par
> chala kar** dekha gaya — aur jo result aaya, wahi is report ki ahmiyat hai.

**Date:** 2026-12-13
**Data:** `Ilia-Abolhasani/forex-price-prediction` → `Data/01/XAUUSD1440.csv`
**Rows:** 5,033 daily candles, **2006-12-31 → 2023-02-24** (5,021 usable after ATR warmup)
**Scripts:** `forex-research/backtest_smc.py`, `forex-research/verify_backtest.py`
**Trade logs:** `forex-research/trades_V1.csv`, `trades_V2.csv`, `trades_V3.csv`

---

## 1. Data correction (honesty)

Pichhli baar maine kaha tha ki data "2006 se aaj tak" hai. **Galat.**
Data **2023-02-24 par khatam** hota hai. Gold ka 2023-2025 ka rally (jo abhi
~$4,000+ zone hai) **is test me shamil hi nahi hai**. Is report ke holdout
period ka last hissa 2023 ke shuru tak hai.

---

## 2. Rules tested (FIXED, not fitted)

Saare thresholds `atirek-pro/smc-analyst` ke `config.default.json` se liye gaye.
**Kisi bhi value ko is data par tune nahi kiya gaya** — isliye yeh honest
out-of-sample test hai, curve-fitting nahi.

| Parameter | Value | Source |
|---|---|---|
| Sweep threshold | wick must exceed level by **≥ 0.10 × ATR(14)**, close back inside | `liquidity` |
| Structure confirmation | **body close** beyond swing | `structure.break_confirmation` |
| Swing lookback (1D) | **3** | `swings.lookback` |
| Stop buffer | **0.25 × ATR** beyond sweep extreme | `trade.sl_atr_buffer` |
| Min R:R | **2.0** | `trade.min_rr` |
| Risk per trade | **1.0%** of equity | `risk.risk_pct` |
| Spread (round trip) | **0.30** price units (XAUUSD typical raw) | assumption, disclosed |

### What "Model 1" means here
1. **Prior Day High/Low** = previous *closed* candle's high/low → liquidity level.
2. **Sweep** = wick pierces that level by ≥ 0.10×ATR **and the candle closes back
   inside** → liquidity taken, level defended.
3. **Bias filter (V1/V3):** daily structure trend must agree with the sweep
   direction (swept PDH → need daily trend = bearish).
4. **Entry:** next candle's OPEN (never the signal candle's close).
5. **Stop:** sweep extreme ± 0.25×ATR.
6. **Target:** fixed 2R (V1/V2) or opposite side of prior-day range (V3).

---

## 3. Methodology — anti-look-ahead rules

These are enforced in code, not just claimed:

- Signals computed only from **closed** candles.
- Pivots confirmed only after `lookback` candles have closed.
- Entry at the **next** candle's open — the signal candle's close price is never
  used as an entry.
- **Tie rule:** if stop AND target are both touched inside one candle → **STOP WINS**.
- Position sized so the stop equals **1% of current equity** (round DOWN).
- Spread subtracted on every round trip.
- Walk-forward split, no parameter tuning on either side:
  - **Development (in-sample):** 2007-01-01 → 2016-12-31
  - **Holdout (out-of-sample):** 2017-01-01 → 2023-02-24
- Verification: **0 overlapping/duplicate signals**, minimum gap between
  signals = 1 day (14 days for V3).

### A bug was found and fixed during development — disclosure
The first run reported **WR = 0.0% on 740 trades**, which is statistically
impossible. Cause: stop/target hit conditions were **inverted for short
positions** (used `low <= SL` where `high >= SL` was correct). Fixed before any
number in this report was produced. The first output was discarded entirely.

---

## 4. Results

### V1 — bias filter ON, TP = 2R  (the framework as specified)

| Period | n | Win rate | E[R] | PF | Return | Max DD | Sharpe~ |
|---|---|---|---|---|---|---|---|
| Development 2007–2016 | 233 | 39.1% | **+0.172** | **1.23** | +42.53% | −11.88% | 0.40 |
| **Holdout 2017–2023** | 159 | 34.0% | **+0.014** | **0.99** | **−0.66%** | −17.68% | −0.01 |
| Full | 392 | 37.0% | +0.108 | 1.13 | +41.60% | −21.79% | 0.24 |

Filters: 356 signals rejected by bias filter, 4 rejected by min R:R.

### V2 — bias filter OFF, TP = 2R  (ablation: does the bias filter help?)

| Period | n | Win rate | E[R] | PF | Return | Max DD | Sharpe~ |
|---|---|---|---|---|---|---|---|
| Development | 289 | 40.5% | +0.215 | 1.31 | +75.36% | −14.98% | 0.57 |
| **Holdout** | 203 | 33.5% | +0.005 | 0.98 | **−2.58%** | −24.46% | −0.05 |
| Full | 492 | 37.6% | +0.128 | 1.15 | +70.84% | −26.22% | 0.31 |

### V3 — bias ON, TP = opposite liquidity (prior-day range other side)

| Period | n | Win rate | E[R] | PF | Return | Max DD |
|---|---|---|---|---|---|---|
| Development | 24 | 29.2% | +0.058 | 1.05 | +0.86% | −4.66% |
| **Holdout** | 15 | 46.7% | +0.647 | **2.14** | +9.58% | −3.94% |
| Full | 39 | 35.9% | +0.284 | 1.41 | +10.52% | −4.66% |

**Sample size 39 trades = far too small to conclude anything.** The good
holdout number here is coincidence until proven otherwise.

### Raw signal counts (context)
1,602 qualifying sweeps on 5,021 daily bars (769 bearish, 833 bullish).
Bias filter removes ~45% of them.

---

## 5. THE HONEST FINDING — statistical significance

| Variant | n | E[R] | t-stat | **p-value** | Significant at 5%? |
|---|---|---|---|---|---|
| V1 bias ON 2R | 392 | +0.108 | +1.47 | **0.141** | ❌ **NO** |
| V2 bias OFF 2R | 492 | +0.128 | +1.95 | **0.051** | ❌ **NO** (borderline) |
| V3 opp. liquidity | 39 | +0.284 | +1.01 | **0.315** | ❌ **NO** |

**Koi bhi variant 5% level par statistically significant nahi hai.**

Iska saaf matlab:
- **Edge exist kar sakta hai, par is data se prove nahi ho sakta.**
  V2 p=0.051 ke kareeb hai — "suggestive" lekin "confirmed" nahi.
- V1 me bias filter ne **development period me edge kam kiya**
  (+0.215 → +0.172) aur holdout me thoda bachaya (−2.58% → −0.66%).
  Matlab: **bias filter ka value ambiguous hai**, confirm nahi hua.
- **Spread cost edge ka 11–18% kha jaata hai** (V1: E[R] +0.131 gross →
  +0.108 net).

### Year-by-year (V1) — edge UNSTABLE
```
2007:+0.77  2008:-0.10  2009:-0.04  2010:+0.29  2011:+0.44  2012:-0.06
2013:+0.00  2014:+0.18  2015:+0.00  2016:+0.17  2017:-0.52  2018:+0.15
2019:+0.00  2020:+0.09  2021:-0.10  2022:+0.39  2023:+0.04
```
**Positive years: 9/17** — sirf 53%. Aur development ki +42% return ka
bada hissa **2007 (+0.77) aur 2011 (+0.44)** se aaya — do high-volatility
years. Baaki saal flat hain.

---

## 5b. ROBUSTNESS — same rules, three timeframes

ICT/SMC ko asli me **intraday** par sikhaya jaata hai (Silver Bullet, London
open, session liquidity). Isliye yeh zaroori tha: kya daily par edge hai ya
intraday par? Script: `forex-research/backtest_multitf.py`
Bias = same-timeframe fractal BOS/CHoCH. Prior level = previous completed
candle (D1) / **previous day's H-L aggregated from the same file** (H1, H4).
Entry = next candle's open. Spread 0.30 constant across all TFs.

| TF | bars | dev n | dev PF | dev E[R] | dev p | holdout n | **holdout PF** | holdout E[R] | holdout p |
|---|---|---|---|---|---|---|---|---|---|
| **D1** | 5,021 | 233 | 1.23 | +0.172 | 0.074 | 159 | **0.99** | +0.014 | 0.902 |
| **H4** | 25,901 | 509 | 1.07 | +0.067 | 0.294 | 351 | **0.85** | −0.086 | 0.247 |
| **H1** | 100,208 | 497 | 1.05 | +0.074 | 0.249 | 347 | **0.88** | −0.049 | 0.514 |

### Do baatein saaf nikal kar aayi hain

**(1) Timeframe kam karo, edge kam hota jata hai — monotonic.**
Development PF: `D1 1.23 → H4 1.07 → H1 1.05`. Daily se intraday jaate hi
edge lagbhag khatam ho jaata hai.

**(2) Out-of-sample TINNO timeframes par PF < 1 = paisa khone wala system.**
`D1 0.99, H4 0.85, H1 0.88`. H4 ka −32.59% return aur −42.37% drawdown
sabse bura hai.

### Cost pressure scales exactly as theory predicts

| TF | avg stop | spread as % of stop |
|---|---|---|
| D1 | 18.11 | **1.7%** |
| H4 | 9.09 | **3.3%** |
| H1 | 5.86 | **5.1%** |

Jitna chhota timeframe, utna stop chhota → fixed 0.30 spread uska **3 guna
bada hissa** kha jaata hai. Yeh mathematical hai, koi opinion nahi — aur yehi
wajah hai ki intraday retail setups paper par profitable lagte hain aur real
me nahi.

**Bias filter rejection counts:** D1 356, H4 1,555, H1 5,471 signals rejected.

---

## 5c. MULTI-PAIR TEST — EURUSD / GBPUSD / USDJPY daily

Report ki limitation #1 ("sirf XAUUSD") ka jawab.
Script: `forex-research/backtest_pairs.py`

**Data:** `ddm-j/NNFX-Backtrader` → `Data/{EURUSD,GBPUSD,USDJPY}.csv`
**1,572 daily bars each, 2014-09-10 → 2019-09-20 (5 years)**
**Split:** development ≤ 2017-09-30 (~3 yr), holdout > 2017-09-30 (~2 yr)
**Rules:** bilkul wahi XAUUSD wale, **in pairs ke liye dobara tune nahi kiye**.
**Spread (assumption, disclosed):** 1.0 pip each → EURUSD/GBPUSD `0.00010`,
USDJPY `0.010`.

| Pair | dev n | dev PF | dev E[R] | dev p | holdout n | **holdout PF** | holdout E[R] | holdout p |
|---|---|---|---|---|---|---|---|---|
| **EURUSD** | 43 | 1.51 | +0.326 | 0.157 | 20 | **2.33** | +0.606 | 0.071 |
| **GBPUSD** | 71 | 0.78 | −0.155 | 0.337 | 43 | **1.16** | +0.116 | 0.603 |
| **USDJPY** | 80 | 1.52 | +0.313 | **0.062** | 53 | **0.94** | −0.020 | 0.919 |

### Kya nikla

1. **Koi bhi pair 5% par significant nahi.** Best p = 0.062 (USDJPY dev) —
   aur woh bhi *development* period me, holdout me p = 0.919.
2. **EURUSD eklauta pair hai jo doosre period me BETTER hua** (PF 1.51 → 2.33).
   Par **holdout me sirf 20 trades** hain — `n=20, p=0.071` = **proof nahi,
   coincidence bhi ho sakta hai.** Isko "EURUSD works!" kehna beimaani hoga.
3. **USDJPY classic textbook degradation:** dev PF 1.52 (p=0.062) →
   holdout PF 0.94. Edge gaya.
4. **GBPUSD dono periods me inconsistent** — dev me losing (0.78), holdout me
   just above breakeven (1.16). Matlab: koi stable edge nahi.
5. **FX ka cost fraction GOLD se kam hai:** spread/stop = 0.85–1.27% for FX
   daily vs 1.7% for XAUUSD daily (and 5.1% for XAUUSD H1). Yeh ek genuine
   structural reason hai ki FX setups thoda behtar dikhte hain — **lekin
   phir bhi statistically prove nahi hote.**

### Poori testing ab: 6 tests, 0 significant

| # | Test | dev PF | holdout PF | best p | Significant@5% |
|---|---|---|---|---|---|
| 1 | XAUUSD D1, bias ON | 1.23 | 0.99 | 0.074 | ❌ |
| 2 | XAUUSD H4, bias ON | 1.07 | 0.85 | 0.247 | ❌ |
| 3 | XAUUSD H1, bias ON | 1.05 | 0.88 | 0.249 | ❌ |
| 4 | EURUSD D1, bias ON | 1.51 | 2.33 | 0.071 | ❌ |
| 5 | GBPUSD D1, bias ON | 0.78 | 1.16 | 0.337 | ❌ |
| 6 | USDJPY D1, bias ON | 1.52 | 0.94 | 0.062 | ❌ |
| — | *(+ V2/V3 ablations on XAUUSD)* | — | — | 0.051 | ❌ |

**4 of 6 lose out-of-sample (PF < 1). 0 of 8 total tests reach p < 0.05.**

---

## 6. Kya is test NE nahi kiya (scope limits)

Yeh report **"SMC fraud hai"** prove NAHI karti. Isne sirf ek specific cheez
test ki:

1. ~~Ek hi instrument~~ — **AB COVERED:** XAUUSD (3 TFs) + EURUSD, GBPUSD,
   USDJPY daily. Lekin **4 aur pairs** (AUDUSD, USDCAD, NZDUSD, XAGUSD)
   aur **gold 2023–2025** abhi bhi pending hain.
2. **Timeframes:** D1 / H4 / H1 covered. Lekin **session-aware intraday**
   (London Open, Silver Bullet ka *timing window*) shamil nahi — yeh
   time-of-day rules hain jo is test me model hi nahi hote.
3. **Ek hi setup** — prior-day high/low sweep reversal. ICT/SMC ke baaki
   setups (FVG, OTE 0.62–0.79, order blocks, equal highs/lows, CHoCH)
   **test hi nahi kiye**.
4. **Koi parameter optimization nahi** — aur yeh jaan-bujh kar kiya gaya
   taaki curve-fitting na ho. Iska side-effect: rules optimally tuned nahi the.
5. **Data windows alag-alag:** XAUUSD 2007–2023, FX pairs 2014–2019.
   Koi bhi pair 2019 ke baad ka data nahi cover karta (FX) / 2023 ke baad
   ka nahi (gold).

---

## 7. Compare with literature (what others found)

| Study | Result | Compare with ours |
|---|---|---|
| `shenrunzhang/forex` (verified from its repo) | **57.6% correct with NO ACTION class** over 500 days EURUSD — only actionable when confident | Our V1 WR = 37% at 2R — **not comparable directly** (different target, different bar, no abstention class) |
| ALFA paper (2025, attention-LSTM) | EURUSD 62.82%, USDJPY 60.59%, GBPJPY 59.30% | Direction accuracy ≠ trade expectancy. Ours measures money, not accuracy |
| London Breakout 10y EURUSD | −28.0% over 10 years, PF 0.87, −31.4% DD | **Same conclusion direction:** published mechanical retail edge does NOT survive real costs |
| Turtle 2004-2026 (unmodified) | 1.4% CAGR, −88.4% DD | Reinforces: mechanical rules without regime awareness fail |

**Pattern:** whenever mechanical rules are tested honestly with costs, the
published edge shrinks or disappears. Ours is consistent with that pattern —
PF 0.98–0.99 out-of-sample is exactly "edge gone after costs".

---

## 8. Bottom line

**8 tests run. 0 reached statistical significance at 5%. 4 of 6 lost money
out-of-sample.**

1. **Out-of-sample (2017–2023) XAUUSD is breakeven-to-losing after spread on
   every timeframe:** `D1 PF 0.99, H4 PF 0.85, H1 PF 0.88`.
2. **Multi-pair is mixed, not better:** EURUSD PF 2.33 (but n=20, p=0.071),
   GBPUSD 1.16, USDJPY 0.94. **No pair significant at 5%.**
3. **Edge decays as timeframe shrinks** (dev PF 1.23 → 1.07 → 1.05), and
   spread's share of the stop distance triples from daily to H1
   (1.7% → 5.1%).
4. **The bias filter did not demonstrably help** — it cost return in-sample
   and saved a little out-of-sample. Net verdict: unproven.
5. **Year-by-year edge is unstable** (9/17 positive years), concentrated in
   2007 and 2011.
6. **Spread eats 11–18% of the gross edge** on daily, and far more intraday.

### What this does NOT prove
- It does **not** prove "SMC/ICT is a scam." It proves that **one specific
  mechanical reading** of it — prior-day high/low sweep, daily structure bias,
  2R target — **does not demonstrate a statistically reliable edge** on the
  data tested.
- ICT/SMC has many other components (FVG, OTE 0.62–0.79, order blocks, equal
  highs/lows, session timing, CHoCH) that were **not tested here**.
- EURUSD's PF 2.33 is the single bright spot, but `n=20` means it is
  **not evidence** — it is a lead worth testing on longer data.

### What would make this test stronger
- **Longer/more recent data** — especially EURUSD (the one positive lead)
  and gold 2023–2025.
- **Session-aware** variants (London open / Silver Bullet timing windows),
  which are time-of-day rules this test does not model at all.
- **Multiple setups together**, not just PDH/PDL sweep (FVG + OTE + CHoCH).
- Costs sensitivity across 0.10 / 0.30 / 0.50 spread (gold) and
  0.5 / 1.0 / 2.0 pips (FX).
- More pairs (AUDUSD, USDCAD, XAUUSD on the same 2014–2019 window) to see
  whether EURUSD's result replicates or was sample luck.

---

## 9. How to reproduce

```bash
cd /home/user/vector-trading

# --- data (all from GitHub source trees, ~237 MB total) ---
git clone --depth 1 https://github.com/Ilia-Abolhasani/forex-price-prediction.git data/xauusd
git clone --depth 1 https://github.com/ddm-j/NNFX-Backtrader.git data/nnfx

python3 -m venv .venv && .venv/bin/pip install pandas

# --- run all tests ---
.venv/bin/python forex-research/backtest_smc.py       # XAUUSD variants V1/V2/V3
.venv/bin/python forex-research/backtest_multitf.py    # XAUUSD D1/H4/H1 robustness
.venv/bin/python forex-research/backtest_pairs.py      # EURUSD/GBPUSD/USDJPY
.venv/bin/python forex-research/verify_backtest.py     # significance + yearly
```

### Data provenance — what was tried and blocked (full disclosure)

| Source | Outcome |
|---|---|
| `getdata-finance/*` (EURUSD/GBPUSD/USDJPY) | ❌ **Sample only** — EURUSD daily had **42 rows** (2 months). Full data paywalled on their site. Rejected as unusable. |
| `FX-Data/FX-Data-{EURUSD,GBPUSD,USDJPY}-DS` | ❌ Long MT4 history exists in **GitHub Releases**, but release assets download from `release-assets.githubusercontent.com`, which is **outside this sandbox's allowed network hosts**. Could not fetch. |
| `ddm-j/NNFX-Backtrader` | ✅ **Used.** 1,572 daily bars × 3 pairs, 2014-09 → 2019-09, plain CSV in source tree. |

---

## 10. Standing rules this test obeyed

- Never invent a number — every figure above came from the scripts.
- `no_setup` / no signal → **no trade**. 356 signals were rejected and
  reported as rejected, not silently dropped.
- Repo default risk parameters were **taken as-is and disclosed**
  (1% risk), not silently changed.
- The losing result is published as-is. **No curve-fitting, no re-run with
  friendlier settings, no post-hoc period selection.**

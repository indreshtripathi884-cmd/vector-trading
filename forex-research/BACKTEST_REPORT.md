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

## 6. Kya is test NE nahi kiya (scope limits)

Yeh report **"SMC fraud hai"** prove NAHI karti. Isne sirf ek specific cheez
test ki:

1. **Ek hi instrument** — XAUUSD. EURUSD/GBPUSD/USDJPY par nahi chala.
2. **Ek hi timeframe** — daily. Intraday (H1/H4) Silver Bullet, London Open
   breakout, session liquidity wali strategies **shamil hi nahi**.
3. **Ek hi setup** — prior-day high/low sweep reversal. ICT/SMC ke baaki
   setups (FVG, OTE 0.62–0.79, order blocks, equal highs/lows, CHoCH)
   **test hi nahi kiye**.
4. **Koi parameter optimization nahi** — aur yeh jaan-bujh kar kiya gaya
   taaki curve-fitting na ho. Iska side-effect: rules optimally tuned nahi the.
5. **Data 2023 tak** — 2023-2025 ka gold regime shamil nahi.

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

1. **Out-of-sample (2017–2023) the strategy is breakeven-to-losing**
   after spread: PF 0.98–0.99, return −0.66% to −2.58%.
2. **No variant reaches statistical significance** (best p = 0.051).
3. **The bias filter did not demonstrably help** — it cost return in-sample
   and saved a little out-of-sample. Net verdict: unproven.
4. **Year-by-year edge is unstable** (9/17 positive years), concentrated in
   2007 and 2011.
5. **Spread eats 11–18% of the gross edge.** Any retail setup that looks
   marginal on paper becomes negative after realistic costs.

### What would make this test stronger
- Same rules on **EURUSD, GBPUSD, USDJPY** (the pairs the user actually watches).
- **H1/H4 timeframes** — where ICT/SMC content is actually taught to be used.
- **Multiple setups**, not just PDH/PDL sweep (FVG + OTE + CHoCH together).
- Longer/more recent data including 2023–2025 gold regime.
- Costs sensitivity across 0.10 / 0.30 / 0.50 spread.

---

## 9. How to reproduce

```bash
cd /home/user/vector-trading
git clone --depth 1 https://github.com/Ilia-Abolhasani/forex-price-prediction.git data/xauusd
python3 -m venv .venv && .venv/bin/pip install pandas
.venv/bin/python forex-research/backtest_smc.py       # runs V1, V2, V3
.venv/bin/python forex-research/verify_backtest.py    # significance + yearly
```

---

## 10. Standing rules this test obeyed

- Never invent a number — every figure above came from the scripts.
- `no_setup` / no signal → **no trade**. 356 signals were rejected and
  reported as rejected, not silently dropped.
- Repo default risk parameters were **taken as-is and disclosed**
  (1% risk), not silently changed.
- The losing result is published as-is. **No curve-fitting, no re-run with
  friendlier settings, no post-hoc period selection.**

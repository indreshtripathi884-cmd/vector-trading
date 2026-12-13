# 🧩 A-TO-Z: 291 SKILLS → TUMHARA AI TRADING PREDICTION APP

**Kis ke liye:** `vector-trading` (Vektor Forex AI) repo me in skills ko integrate karne ka complete guide
**Date:** 13 December 2026
**Language:** Roman Urdu / Hindi + English technical terms
**Companion files:** `COMPLETE_FOREX_MASTER_KNOWLEDGE_BASE.md` (Part 15 = saari 291 skills), `BACKTEST_REPORT_SMC_Model1_8_Tests.md`

---

## ⚠️ PEHLE YE PADHO — 3 HONEST FACTS

**FACT 1 — 291 skills me se sirf ~35 tumhare app ke liye useful hain.**

`alpha-skills` ke **229 skills US equities/options ke hain** — canslim-screener,
0dte-flow, earnings-calendar, dividend-growth-pullback-screener, breadth-chart-analyst.
Maine verify kiya: **un229 me sirf 5 Forex mention karte hain.** Tumhara app
EUR/USD forex prediction karta hai. **Wo 229 install mat karo** — sirf clutter.

**FACT 2 — Kuch skills tumhare app me DIRECT kaam nahi aayenge.**

`fx-trader-skill` (10 skills) aur `forex-trader-skill` (11 skills) **MT5 ke liye**
hain — broker execution, ticket, order. Tumhara app **read-only prediction app**
hai (README kh kehta hai: "It does not trade"). To unka **execution part chhodo,
unka ANALYSIS logic borrow karo.**

**FACT 3 — Ye guide tumhe "accuracy badhane" ka wada NAHI karti.**

Tumhara app abhi logistic regression baseline hai. In skills se tumhe
**better features, better validation, better risk layer** mil sakta hai.
**Guaranteed profit / guaranteed accuracy — koi skill nahi deta.**

---

# 📱 PART 1: TUMHARA APP KYA HAI (taaki mapping samajh aaye)

```
vector-trading/
├── backend/
│   ├── app.py                 ← FastAPI main (predictions, train, evaluate)
│   ├── forecast_research.py   ← forecasting research logic
│   ├── pattern_memory.py      ← pattern memory store
│   ├── configuration.py       ← API & AI config center (APInex, Twelve Data)
│   ├── biquote_feed.py        ← quote feed
│   ├── live_ingestion.py      ← live ingestion
│   └── collect_fx_reading.py  ← FX reading collector
├── scripts/
│   ├── dukascopy_*.py         ← Dukascopy .bi5 candle pipeline (5 files)
│   ├── twelvedata_backfill.py ← Twelve Data backfill
│   └── train_from_dukascopy.py← training entry point
├── mobile/                    ← Expo Android client (read-only)
├── web/                       ← HTML dashboard (Overview/Market/Predictions/...)
├── supabase/migrations/       ← tick bars schema
├── tests/                     ← 17 test files (mostly Dukascopy reliability)
└── ingestion_worker.py        ← Railway tick collector → Supabase RPC
```

**Model pipeline jo abhi hai:**
```
1-min candles (EUR/USD) → 2,000-candle window → logistic regression
→ 60/20/20 chronological split → UP / DOWN / NO SIGNAL (5-min horizon)
→ evaluate (close vs entry close, no spread/slippage)
```

**README khud kehti hai ye limitations hain:**
- ❌ "not complete walk-forward validation"
- ❌ "Logistic regression baseline only, not LSTM/GRU/XGBoost/Transformer"
- ❌ "without bid/ask, spread/slippage"
- ❌ "NO SIGNAL is abstention"

**In 4 limitations ko solve karne me hi skills ka asli kaam hai.** Baaki sab cosmetic hai.

---

# 🏗️ PART 2: 5-LAYER INTEGRATION ARCHITECTURE

Har skill ko ek me se kahi ek layer me daalo. Kuch ek se zyada layer me kaam
aate hain — unko primary layer me daalo.

```
┌─────────────────────────────────────────────────────────────────┐
│ L5  OUTPUT / UI        snap-and-trade, trading-coach            │
│     (dashboard pe kya dikhana hai)                              │
├─────────────────────────────────────────────────────────────────┤
│ L4  RISK / SIZING      forex-intraday-risk, trader-budget,      │
│     (kitna size, kab NO TRADE)     fx-budget, trader-risk       │
├─────────────────────────────────────────────────────────────────┤
│ L3  VALIDATION         pybroker (walkforward, bootstrap,        │
│     (model sahi hai?)        optimize), trader-timemachine      │
├─────────────────────────────────────────────────────────────────┤
│ L2  SIGNAL / FEATURES  smc-analyst, forex-edge, trader-scanner, │
│     (model ko kya do)       fx-scanner, session-profiler,       │
│                            generating-trading-signals           │
├─────────────────────────────────────────────────────────────────┤
│ L1  DATA / CONTEXT     fx-news, fx-sentiment, trader-news,      │
│     (market ka background)     market-forex-comm                │
└─────────────────────────────────────────────────────────────────┘
```

**Rule:** Pehle L3 (validation) pe kaam karo. Agar model hi validate nahi hua,
to L2 ke features ka koi faida nahi — overfitting ho jayega.

---

# 🔧 PART 3: INSTALL — A TO Z (exact commands)

## Step 1 — Skill files ko repo me laao

Skills ko **matlab ka folder structure** me daalo taaki Claude/Cursor/agent unhe
automatic discover kare:

```bash
cd /home/user/vector-trading
mkdir -p .claude/skills .agents/skills
```

Ab har skill ko uske path se copy karo. **Sabse important 5 (Priority 0):**

```bash
# 1. smc-analyst — best forex skill (verified threshold values ke saath)
git clone --depth 1 https://github.com/atirek-pro/smc-analyst.git /tmp/smc
mkdir -p .claude/skills/smc-analyst
cp -r /tmp/smc/skills/smc-analyst/* .claude/skills/smc-analyst/
#   → isme aata hai: config.default.json (SAARE thresholds verified)

# 2. forex-trader-skill (xcry99) — 11 trader-* skills
git clone --depth 1 https://github.com/xcry99/forex-trader-skill.git /tmp/fts
cp -r /tmp/fts/skills/* .claude/skills/

# 3. fx-trader-skill (EngAlhassan404) — 10 fx-* skills
git clone --depth 1 https://github.com/EngAlhassan404/fx-trader-skill.git /tmp/fxs
cp -r /tmp/fxs/skills/* .claude/skills/

# 4. claude-forex-trader — forex-intraday-risk (risk-first, 0.25% default)
git clone --depth 1 https://github.com/shoaibmanuk-lang/claude-forex-trader.git /tmp/cft
mkdir -p .claude/skills/forex-intraday-risk
cp /tmp/cft/.claude/skills/forex-intraday-risk/SKILL.md .claude/skills/forex-intraday-risk/

# 5. pybroker — walkforward + bootstrap + Optuna (L3 validation ka core)
git clone --depth 1 https://github.com/edtechre/pybroker.git /tmp/pyb
pip install pybroker
#   → skills/ folder me 6 trading skills hain (list PART 4 me)
```

**Baaki (Priority 1-2):**
```bash
# forex-edge-skill → composite score formula
git clone --depth 1 https://github.com/forex-edge-skill/forex-edge-skill.git /tmp/fe
# forex-analyst-skill → CRT
git clone --depth 1 https://github.com/forex-analyst-skill/forex-analyst-skill.git /tmp/fa
# gizzyfx-skills → session-profiler + generating-trading-signals
git clone --depth 1 https://github.com/gizzyfx/gizzyfx-skills.git /tmp/gf
# Snap-Trade → screenshot → LONG/SHORT/NO TRADE card
git clone --depth 1 https://github.com/Snap-Trade/snap-trade.git /tmp/st
```

> ⚠️ **Note:** upar ke exact owner names repo ke Part 14/15 se verify karo pehle
> (`grep -A3 "## 14.xx" google_drive/COMPLETE_FOREX_MASTER_KNOWLEDGE_BASE.md`).
> Mera clone session reset ke baad hai — URL confirm karke hi clone karna,
> warna 404 aayega. **Bina verify ke kisi URL par blind mat chalo** — yahi wajah
> hai ki `RAFSuNX/trading-skills` ka purana claim galat nikla tha.

## Step 2 — `.gitignore` me daalo

```gitignore
# skill clones (source of truth = upstream repos)
.claude/skills/
.agents/skills/
/tmp/
```

Ya agar skills ko **git me rakhna** hai (recommended — taaki reset me na
kho jaye, kyunki workspace ek baar reset ho chuka hai):
```bash
git add .claude/skills/ && git commit -m "Add priority-0 trading skills"
```

## Step 3 — Agent ko batao ki skills available hain

Claude Code / Cursor ke liye project instruction (`CLAUDE.md` ya `.cursorrules`):

```markdown
## Available trading skills (.claude/skills/)
- smc-analyst        → rules-based SMC reading; statuses: no_bias|no_setup|waiting|in_poi|ready
- forex-intraday-risk→ risk-first entries, 0.25% default risk, 1.5R min, no-trade conditions
- trader-* / fx-*    → scanner, budget, timemachine, backtest, journal, risk, news
- pybroker           → walkforward validation, bootstrap metrics, Optuna optimization

## Hard rules
1. NEVER invent a number. No data → write "DATA REQUIRED".
2. no_setup / NO SIGNAL / abstention → NEVER convert into a trade.
3. NEVER adopt a repo's default risk parameter blindly — disclose it, justify it.
4. Signals from CLOSED candles only. Entry at next bar's open.
5. Any strategy must pass walk-forward validation before being called "working".
```

---

# 🎯 PART 4: SKILL-BY-SKILL MAPPING (kaunsa skill, kahan, kya karega)

## L2 — SIGNAL / FEATURES (model ko kya input do)

### 4.1 `smc-analyst` ⭐ SABSE ZYADA VALUE — `backend/feature_builder.py` (NAYA FILE)

**Kya karta hai:** Chaar-anchored mechanical reading — trend, POI, liquidity,
displacement. Status codes: `no_bias | no_setup | waiting | in_poi | ready`.
Stage: `passed | failed | waiting | skipped`.

**Tumhare app me kya hoga:**
```python
# backend/feature_builder.py  (NAYA)
# Har candle ke liye smc-analyst ke verified thresholds se features banao:
#   sweep_wick_ok      = wick >= 0.10 * ATR        (liquidity.sweep)
#   displacement_ok    = body >= 1.20 * ATR        (zones.displacement_body_atr)
#   structure_stage    = passed|failed|waiting|skipped
#   smc_status         = no_bias|no_setup|waiting|in_poi|ready
#   trend              = +1 | -1 | 0               (fractal lookback 1D=3, 4H=4)
```

**Kyun:** Abhi tumhara model sirf raw OHLC dekh raha hai. `smc-status` ek
**categorical feature** ban sakta hai jo batata hai "abhi market setup de raha
hai ya nahi". **`no_setup` ko feature banao, trade mat banao.**

**Verified thresholds (config.default.json se — inhe mat badlo bina wajah):**
```
sweep            ≥ 0.10 × ATR
displacement     ≥ 1.20 × ATR body
FVG              ≥ 0.10 × ATR
equal H/L        ≤ 0.10 × ATR
OTE zone         [0.62, 0.79]
stop buffer      0.25 × ATR
min R:R          2.0
swing lookback   1W/1D=3, 4H=4, ≤1H=5, internal=2
break confirm    body_close
```

---

### 4.2 `forex-edge` — `backend/pattern_memory.py` me second opinion

**Formula (verified):**
```
edge_score = R²×50 + PF×20 + WR×0.5 + Sharpe×5 + Consistency×0.3 − MaxDD×10
```

**Kya karo:** Isko ek **competing baseline** banao. Tumhara logistic regression
vs `forex-edge` composite score — dono ko same walk-forward par chalao, dekho
kaun better hai. **Agar baseline jeet jaye to logistic regression hata do.**

> ⚠️ Ye formula kisi repo se aaya hai — **iska apna backtest nahi hai.**
> Ise "edge" mat maano jab tak walk-forward par prove na ho jaye.

---

### 4.3 `trader-scanner` / `fx-scanner` — 5 setups + session windows

Session windows (verified, DST-aware NY time):
```
Asia     19:00–04:00    London 03:00–12:00    Overlap 08:00–12:00
NY       08:00–17:00    flatten by 16:55
Silver Bullet  3-4 AM / 10-11 AM / 2-3 PM EST
News blackout  −30 min / +60 min
```

**Kya karo:** `session` ko **time feature** banao (`backend/app.py` ke feature
extraction me). Aur `news_blackout` flag → jab true ho tab prediction **abstain**
karo (NO SIGNAL force karo).

**Kyun important:** Tumhara model abhi pata nahi ki prediction London me ho
rahi hai ya Asia me. **Session feature ek free edge hai jo tumhare data me
pehle se maujood hai.**

---

### 4.4 `session-profiler` (gizzyfx-skills) — session ka profile

`market-forex-comm`, `generating-trading-signals` bhi yahi repo se hain.
Session kevolatility/range profile nikalo → feature ke roop me do.

---

## L3 — VALIDATION (sabse pehle yahi karo)

### 4.5 `pybroker` ⭐ TUMHARE APP KI SABSE BADI PROBLEM SOLVE KARTI HAI

**README ki limitation:**
> "Training is a chronological 60/20/20 split ... **not complete walk-forward
> validation**; purge overlapping label horizons near split boundaries."

**pybroker ke 6 trading skills isko solve karte hain:**

| Skill | Kya karega tumhare app me |
|---|---|
| **`pybroker-strategy-creator`** | Tumhare logistic regression ko ek Strategy banao |
| **`pybroker-rotational-trading`** | (Agar multi-symbol kabhi aaye) |
| **`pybroker-optimize`** | Optuna se hyperparameter tuning — abhi tum manually tune karte ho |
| **`pybroker-multi-interval`** | 1-min data + 5-min/15-min confirmation — **tumhara exact use case** |
| **`pybroker-model-trainer`** | train/predict fn wiring + **lookahead leakage prevention** |
| **`pybroker-indicator-creator`** | Custom indicators (ATR, structure) NumPy/Numba me vectorize |

**A-to-Z kya karo:**
```python
# scripts/validate_walkforward.py  (NAYA)
from pybroker import Strategy, ModelSource

# 1. Tumhare candles ko Strategy me do
# 2. Walkforward analysis chalao  → har window par retrain + test
# 3. Bootstrap metrics nikalo     → confidence interval on PF / Sharpe
# 4. Optuna optimize karo         → sirf train windows par (test par KABHI nahi)
```

**Kyun:** Abhi tumhara 60/20/20 split **ek hi boundary** hai. Ek boundary
luck se accha/bura result de sakta hai. Walk-forward **har mahine naya split**
leta hai — isi liye wo credible hai.

**⚠️ Purge karna mat bhoolna:** tumhare labels 5-min horizon ke hain, to split
boundary ke aas-paas ke overlapping labels **hatao** (README ne khud kaha hai).

---

### 4.6 `trader-timemachine` / `fx-timemachine` — 10,000 Monte Carlo

**Kya karo:** Tumhare model ke prediction outcomes par **10,000 Monte Carlo
replays** chalao → confidence interval banao.

**Output app me aise dikhao:**
```
Prediction: UP @ 1.08450
Confidence interval (10k replays): P(favorable) = 54%  [95% CI: 49%–59%]
Verdict: +0.04R  → marginal, below +0.10R threshold
```

**Verdict thresholds (verified):**
```
> +0.10R  → positive
< −0.10R  → negative
```

**Kyun:** Abhi tumhara app sirf `UP/DOWN/NO SIGNAL` deta hai — **koi
uncertainty nahi**. Monte Carlo se confidence interval aata hai, aur jahan
interval zero cross kare wahan **NO SIGNAL** hona chahiye.

---

### 4.7 `trader-backtest` — walk-forward replay

"Replays the live rules day by day" — yahi chahiye tumhare evaluation ke liye.
`/admin/evaluate` endpoint ko iski logic se replace/compare karo.

---

## L4 — RISK / SIZING (prediction ke saath kya aaye)

### 4.8 `forex-intraday-risk` ⭐ TUMHARE "NO SIGNAL" KA PERFECT PARTNER

**Verified rules (SKILL.md se):**
```
default risk        0.25% of equity   (0.50% only after documented demo profit)
max risk/day        1.0%
max across positions 1.5%
attempts/direction  3 per day
min R:R             1.5R (prefer 2R)
pairs               EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CHF, USD/CAD
session             London/NYSE overlap preferred; avoid last 30 min
timeframes          5m entry · 15m/1h context · 4h bias; ≥2 HTF levels must agree
```

**NO-TRADE conditions (inko tumhare app me `NO SIGNAL` ke reasons banao):**
```
1. Spread abnormally wide
2. Tier-1 economic release within 15 minutes
3. 1-hour ATR unavailable
4. Position size < 0.01 lot ya broker margin limit ke bahar
5. Entry / stop / invalidation levels ambiguous
```

**A-to-Z:**
```python
# backend/risk_gate.py  (NAYA)
def risk_gate(prediction, spread, atr_1h, calendar, session, equity):
    reasons = []
    if spread > SPREAD_MAX:            reasons.append("spread_wide")
    if tier1_release_within_15min:     reasons.append("news_blackout")
    if atr_1h is None:                 reasons.append("atr_unavailable")
    if session in ("last_30min_of_session",): reasons.append("session_tail")
    if not htf_alignment:              reasons.append("htf_misaligned")
    if reasons:
        return {"signal": "NO SIGNAL", "reasons": reasons}   # ← KABHI trade mat banao
    size = round_down(equity * 0.0025 / (stop_pips * pip_value))
    return {"signal": prediction, "size": size, "reasons": []}
```

**Kyun:** Tumhare app ka `NO SIGNAL` abhi sirf **model ki abstention** hai.
Is skill se wo **5 explicit rules** ban jaati hain — jo user ko dikha bhi sakte
ho ("kyun NO SIGNAL: news blackout").

> ⚠️ **0.25% default risk = REPO ka parameter.** Ise blindly adopt mat karo.
> Disclose karo: "skill ka default 0.25% hai; maine X wajah se Y rakha."

---

### 4.9 `trader-budget` / `fx-budget` — sizing formula (VERIFIED)

```
Lots = Risk$ ÷ (stop_pips × pip_value_per_lot)     ← ALWAYS round DOWN
```

Pip values per 1.0 lot (verified):
```
EURUSD/GBPUSD/AUDUSD/NZDUSD  $10
USDJPY  pip 0.01 → $6.36      USDCAD $7.07     USDCHF $12.07
EURGBP  $13.25                XAUUSD pip 0.10 (100 oz)   XAGUSD 0.01 (5,000 oz)
```

**Kya karo:** `backend/app.py` ke prediction response me `suggested_size`
field add karo — sirf tab jab risk gate pass ho.

---

### 4.10 `trader-risk` / `fx-risk` — daily loss cap

```
risk per trade  1%     daily loss cap  2%     max heat  3%
drawdown halt   10%
```
> ⚠️ **Ye PetteKay `ai-forex-trading-bot` ke verified values hain** (maine
> `config.py` se khud padhe the: `RISK_PER_TRADE_PCT=0.5`, `DAILY_LOSS_CAP_PCT=2.0`).
> Do alag repos ke alag values hain — **kisi ek ko blindly follow mat karo.**

---

## L1 — DATA / CONTEXT

### 4.11 `fx-news` / `trader-news` / `fx-sentiment`

Tumhare app me abhi **koi news/sentiment input nahi hai.**
```python
# backend/news_filter.py  (NAYA)
# Calendar se tier-1 events nikalo → risk_gate ko do
# EUR/USD ke liye tier-1: NFP, CPI, FOMC, ECB decision, GDP
```
**Ye prediction ACCURACY nahi badhayega — ye tumhe galat time pe prediction
karne se rokega.** Usko alag samjho.

---

## L5 — OUTPUT / UI

### 4.12 `snap-and-trade` — dashboard ke liye

Chart screenshot → concise **LONG / SHORT / NO TRADE** card with entry, stop,
targets, R/R, sizing.

**Kya karo:** `web/` dashboard me ek panel jahan user chart upload kare aur
structured card aaye. **Ye tumhare existing candlestick canvas ka add-on hai,
replacement nahi.**

### 4.13 `trading-coach` (claude-trading-skills) — explanation layer

Prediction ke saath **kyun** wala explanation. Lekin:
> ⚠️ Ye skill coaching-oriented hai. **Financial advice mat do.** Sirf
> "model ne ye features dekhe" wala objective explanation.

---

# 📅 PART 5: 4-WEEK PHASED PLAN

## WEEK 1 — VALIDATION (sabse pehle, warna baaki sab bekaar)
```
Day 1-2  pybroker install + tumhare candles ko Strategy me wrap karo
Day 3-4  Walkforward chalao  → 60/20/20 vs walk-forward ka comparison nikalo
Day 5    Bootstrap metrics → PF/Sharpe ka confidence interval
Day 6-7  PURGE overlapping labels near split boundaries + report likho
```
**Exit criteria:** Tumhe pata chale ki tumhara baseline **walk-forward par
positive hai ya nahi.** Agar negative hai → ruko, L2 features mat add karo.

## WEEK 2 — FEATURES + RISK
```
Day 1-2  smc-analyst clone + config.default.json padho
Day 3-4  backend/feature_builder.py banao (sweep, displacement, status, trend)
Day 5    session feature + news blackout flag add karo
Day 6-7  backend/risk_gate.py banao (5 no-trade conditions)
```
**Exit criteria:** Model ke paas ab session + SMC status features hain;
NO SIGNAL ke paas explicit reasons hain.

## WEEK 3 — UNCERTAINTY + SIZING
```
Day 1-3  trader-timemachine → 10k Monte Carlo replays
Day 4    Confidence interval ko prediction response me add karo
Day 5    trader-budget sizing → suggested_size field
Day 6-7  UI me confidence + reasons dikhao
```

## WEEK 4 — COMPARE + CLEANUP
```
Day 1-2  forex-edge composite score ko competing baseline banao
Day 3-4  Logistic regression vs SMC-features vs forex-edge → kaun jeeta?
Day 5    jo skills kaam nahi aaye unhe hatao (clutter mat rakho)
Day 6-7  Final report + Drive upload
```

---

# 🚫 PART 6: KYA MAT KARO (equally important)

1. **❌ 229 alpha-skills install mat karo.** Wo US equities/options ke hain.
   Tumhara app EUR/USD forex hai. Verify: un229 me sirf 5 forex mention.

2. **❌ Repo ke default risk parameters blindly adopt mat karo.** Har repo ka
   alag hai (0.25% / 0.5% / 1%). Disclose + justify karo.

3. **❌ `no_setup` / `NO SIGNAL` ko trade me convert mat karo.** Ye 4 independent
   sources ki consensus hai aur tumhare app ki apni philosophy bhi ("NO SIGNAL
   is abstention").

4. **❌ Accuracy claim mat karo jo verify nahi hui.** `LSTM 82.3%` suspect hai
   (aur wahi document khud kehta hai "85% = almost certainly overfitted").
   `R² 0.98` currency forecasting me almost certainly overfitting/leakage hai.

5. **❌ Koi number invent mat karo.** Data nahi hai → **"DATA REQUIRED"** likho.

6. **❌ MT5 execution skills ko execution samjho.** Tumhara app read-only hai.
   `fx-*`/`trader-*` ke broker/ticket parts SKIP karo; sirf analysis wale use karo.

7. **❌ Pehle features mat banao validation ke bina.** Week 1 = validation.
   Ulta kiya to overfitting ka pata bhi nahi chalega.

8. **❌ `metatrader-ai` (57 MQL) / `metatrader5` (48 MQL) ko Python app me
   integrate karne ki koshish mat karo.** Alag language, alag runtime.
   Sirf unke RULES padho, code copy mat karo.

---

# ✅ PART 7: VERIFICATION CHECKLIST (har step ke baad)

```bash
# 1. Skills actually present?
find .claude/skills -name "SKILL.md" | wc -l        # expected: 15-20

# 2. smc-analyst config verified? (thresholds match honi chahiye)
grep -E "sweep|displacement|min_rr|sl_atr" .claude/skills/smc-analyst/config.default.json

# 3. Walk-forward actually chala?
.venv/bin/python scripts/validate_walkforward.py --report

# 4. Koi look-ahead leakage? (sabse important test)
#    → feature at time T only uses data with timestamp <= T
grep -rn "shift(-" backend/          # negative shift = lookahead嫌疑

# 5. NO SIGNAL kabhi trade to nahi ban raha?
grep -rn "NO SIGNAL" backend/ | grep -i "trade\|entry\|size"   # should be empty

# 6. Risk parameter disclosed hai?
grep -rn "0.25\|0.5\|1.0" backend/risk_gate.py                # comment me wajah honi chahiye

# 7. Tests pass?
.venv/bin/python -m pytest tests/ -q
```

---

# 🎫 PART 8: STANDING RULES (ye hamesha apply honge)

1. **Never invent a number.** No data → write `DATA REQUIRED`.
2. **`no_setup` / `NO SIGNAL` / abstention → NEVER convert into a trade.**
3. **Never blindly adopt a repo's default risk parameter.** Disclose + justify.
4. **Signals from CLOSED candles only. Entry at next bar's open.**
5. **Stop and target in same candle → STOP WINS.**
6. **Any strategy must pass walk-forward validation before being called "working."**
7. **Spread/slippage always in the math** (EUR/USD ~1.0 pip = 0.00010;
   XAUUSD ~0.30 price units — disclosed assumption, not a fact).
8. **Educational only. Not financial advice.** Trading me poora capital loss
   ho sakta hai.

---

# 📌 PART 9: SEEDHA SUMMARY (ek page me)

**Tumhare app ke liye 3 SKILLS sabse zyada important hain:**

| # | Skill | Kyun | Kahan |
|---|---|---|---|
| 🥇 | **`pybroker`** | Tumhari sabse badi limitation (60/20/20 ≠ walk-forward) solve karta hai | `scripts/validate_walkforward.py` |
| 🥈 | **`smc-analyst`** | Verified thresholds se structured features + `no_setup` state | `backend/feature_builder.py` |
| 🥉 | **`forex-intraday-risk`** | Tumhare `NO SIGNAL` ko 5 explicit rules deti hai + sizing | `backend/risk_gate.py` |

**Next 3 (baad me):**
| 4 | `trader-timemachine` | Monte Carlo confidence interval → uncertainty dikhao |
| 5 | `trader-budget` | `Lots = Risk$ ÷ (stop_pips × pip_value)`, round DOWN |
| 6 | `forex-edge` | Competing baseline — logistic regression se compare karo |

**Baaki 285 skills:** reference ke liye rakho, install mat karo.

---

## ⚠️ FINAL HONEST NOTE

Ye guide tumhe **integrate karne ka tarika** deta hai — **koi guarantee nahi.**

Mera backtest (`BACKTEST_REPORT_SMC_Model1_8_Tests.md`) dikha chuka hai ki
**8 tests me se 0 statistically significant thi** aur **4 of 6 out-of-sample
me lose ki.** SMC/ICT ka mechanical reading abhi proven nahi hai.

Iska matlab ye NAHI ki skills kaam ke nahi — iska matlab hai:
- **Validation pehle karo** (Week 1), features baad me
- **Koi bhi skill aane se pehle walk-forward par prove karo**
- **Accuracy claim tabhi karo jab khud ke numbers ho**

*Skills tumhe discipline dete hain, profit nahi. Discipline ke bina profit
bhi nahi aata — lekin sirf discipline, profit ki guarantee nahi.*

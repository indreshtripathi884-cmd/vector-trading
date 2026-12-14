---
name: skill-prediction-pattern
description: Skill Prediction Based Pattern — har skill ki prediction + uska 85%+ fingerprint dekho, WIN pattern par follow karo, LOSS pattern par fade karo. 1082 predicted 85%+ + 645 directional 85%+ + 33 skills ranking, 4 markets. Skill 37.
version: 1.0.0
---

# Skill Prediction Based Pattern — Skill 37 — 85%+ Prediction Wale Patterns Ka Use

> **Skill 37 `skill-prediction-pattern`** — User: *“Ab tum in patterns ko bhi note kro aur likho same skill prediction based skill aur skill no 37 kro”* — 85%+ wale 1727 patterns (1082 predicted + 645 directional) ko prediction-based logic me dala, har skill ki accuracy rank ki, aur naya skill banaya.

**Bhasha:** Hindi/Urdu mix — tables English me

---

## 0. Kya note kiya — 85%+ ka nichod (Skill 36 se Skill 37)

| Type | Unique | ≥85% | 100% | <85% | 85%+ Rate | Note |
|------|--------|------|------|------|----------|------|
| **7-field Predicted Hit** (TF+Dir+RSI+vol+body+dist+session) | 1123 | **1082** | 1080 | 41 | **96.3%** | AI ne jo bola, uski hit rate ≥85% |
| **6-field Actual Directional** (TF+RSI+vol+body+dist+session) | 671 | **645** | 645 | 26 | **96.1%** | Actual candle ≥85% ek taraf |
| **Total 85%+** | 1794 | **1727** | 1725 | 67 | **96.2% avg** | Dono milake — 2 JPY extra 87-92% ke saath |

> **Files:** `references/85PCT-PATTERNS-NOTE.md` (267L, per-market top 15) + `85PCT-STATS.json` (446K, 1727 patterns) + `SKILL-PERFORMANCE.json` (per-skill ranking) — Data `data/85PCT_*`

---

## 1. Har Skill Ki Accuracy — 4 Markets Combined (11515 trades)

| Rank | Skill | Wins/Total | Acc | TF | Note |
|------|-------|-----------|-----|----|------|
| 1 | liquidity-reversal-trade-analyst | 26/46 | **56.5%** | 10 | Top par par sirf 46 trades — sample chhota |
| 2 | pybroker-indicator-creator | 169/312 | **54.2%** | 5 | 54.2% best (312 trades, 48 skip) |
| 3 | pybroker-optimize | 169/312 | **54.2%** | 5 | 54.2% best (312 trades, 48 skip) |
| 4 | trader-alerts | 154/301 | **51.2%** | 5 |  |
| 5 | forex-intraday-risk | 178/356 | **50.0%** | 5 |  |
| 6 | fx-exit | 177/354 | **50.0%** | 5 |  |
| 7 | fx-risk | 182/364 | **50.0%** | 5 |  |
| 8 | trader-exit | 181/364 | **49.7%** | 5 |  |
| 9 | trader-journal | 183/368 | **49.7%** | 10 |  |
| 10 | trader-news | 179/364 | **49.2%** | 5 |  |
| 11 | trader-timemachine | 179/364 | **49.2%** | 5 |  |
| 12 | fx-alerts | 178/364 | **48.9%** | 5 |  |
| 13 | fx-budget | 178/364 | **48.9%** | 5 |  |
| 14 | fx-scanner | 178/364 | **48.9%** | 5 |  |
| 15 | pybroker-multi-interval | 178/364 | **48.9%** | 5 |  |
| 16 | trader-entry | 178/364 | **48.9%** | 5 |  |
| 17 | trader-scanner | 178/364 | **48.9%** | 5 |  |
| 18 | fx-ticket | 177/364 | **48.6%** | 5 |  |
| 19 | post-mortem | 176/364 | **48.4%** | 5 |  |
| 20 | backtest-auditor | 175/364 | **48.1%** | 5 |  |
| 21 | trader-risk | 175/364 | **48.1%** | 5 |  |
| 22 | fx-entry | 174/364 | **47.8%** | 5 |  |
| 23 | fx-news | 173/362 | **47.8%** | 5 |  |
| 24 | pybroker-strategy-creator | 174/364 | **47.8%** | 5 |  |
| 25 | skill-34 | 176/368 | **47.8%** | 10 |  |
| 26 | trader-budget | 174/364 | **47.8%** | 5 |  |
| 27 | pybroker-model-trainer | 173/364 | **47.5%** | 5 |  |
| 28 | fine-tune | 172/364 | **47.3%** | 5 |  |
| 29 | fx-sentiment | 167/364 | **45.9%** | 5 |  |
| 30 | smc-analyst | 167/364 | **45.9%** | 5 |  |
| 31 | trader-backtest | 167/364 | **45.9%** | 5 |  |
| 32 | trader-broker | 167/364 | **45.9%** | 5 |  |
| 33 | pybroker-rotational-trading | 164/364 | **45.1%** | 5 | Sabse low 45.1% |

**Per-market all-skills avg:** EUR 47.9% (1373/2869) | XAU 48.2% (1390/2885) | GBP 43.0% (1233/2869) sabse kharab | JPY 55.3% (1600/2892) sabse best ⭐

---

## 2. 85%+ Patterns Ka Logic — Prediction Based Kaise Use Kare

### 2.1 Predicted Hit 7-field (Skill ne UP/DOWN bola → hit hua ya nahi)

```python
# Live me har skill ka prediction nikalo
pred, feat = extract(skill, df_5m, idx)
fp7 = (TF, "UP" if pred else "DOWN", rsi_bucket, vol_bucket, body_bucket, dist_bucket, session)

if fp7 in WIN_85PCT:   # hit rate ≥85% WIN (e.g. 27/27 100% WIN)
    → FOLLOW pred  (Buy if pred UP, Sell if DOWN) — 100% WIN wale 540 patterns
elif fp7 in LOSS_85PCT: # hit rate ≤15% → loss rate ≥85% (e.g. 53/53 0% WIN = 100% LOSS)
    → FADE pred    (Sell if pred UP, Buy if DOWN) — 100% LOSS wale 542 patterns, ulta karna
else:
    → SKIP (41 patterns <85% — edge nahi)
```

**Example EUR:**
- `('5','DOWN','45-55','<0.8','<0.2 doji','-1.5 to -0.5','US')` 27/27 **100% WIN** → skill ne DOWN bola to DOWN hi hua — **FOLLOW DOWN → SELL**
- `('5','UP','55-65','1.0-1.3','>0.6 large','0.5 to 1.5','US')` 53/53 **0% WIN = 100% LOSS** → skill ne UP bola par har bar DOWN hua — **FADE UP → SELL** (ulta)
- JPY special: `('5','UP','45-55','1.0-1.3','0.4-0.6','-0.5 to 0.5','OTHER')` 28→26 WIN **92.9% WIN** → follow, par SL rakho kyunki 100% nahi

### 2.2 Actual Directional 6-field (Skill prediction se independent, sirf chart)

```python
fp6 = (TF, rsi_bucket, vol_bucket, body_bucket, dist_bucket, session)  # Dir nahi
if fp6 in UP_85PCT:   # actual UP ≥85% (e.g. 60/60 100% UP)
    → BUY  (skill prediction dekho mat, chart hi UP bolta hai)
elif fp6 in DOWN_85PCT: # actual DOWN ≥85%
    → SELL
else: → SKIP
```

**Example EUR:** `('5','35-45','>1.6','0.4-0.6','-1.5 to -0.5','US')` 60× **100% UP** → direct BUY

### 2.3 Dono ko Combine — Skill Prediction Based Double Confirm

1. Pehle fp6 dekho — agar 85%+ UP/DOWN me hai to trade banta hai (96% edge)
2. Phir fp7 dekho — agar skill ka pred usi direction ka WIN pattern hai to confidence ×2
3. Agar fp7 LOSS pattern hai (skill ka pred hamesha galat), to opposite trade karo — yehi prediction-based fade ka edge hai
4. GBP me all-skills avg 43% sabse low — waha fp6 pe hi bharosa rakho, skill pred ignore karo

---

## 3. Top 85%+ Patterns — Copy Karne Layak (Har Market Se 3)

### EURUSD — WIN ≥85% (Follow)
- `('5', 'DOWN', '45-55', '<0.8', '<0.2 doji', '-1.5 to -0.5', 'US')` 27× 100.0% → **100.0% WIN** — FOLLOW
- `('5', 'UP', '55-65', '1.0-1.3', '>0.6 large', '0.5 to 1.5', 'ASIA')` 26× 100.0% → **100.0% WIN** — FOLLOW
### EURUSD — LOSS ≥85% (Fade)
- `('5', 'UP', '55-65', '1.0-1.3', '>0.6 large', '0.5 to 1.5', 'US')` 53× 0.0% → **100.0% LOSS** — FADE (ulta)
- `('5', 'DOWN', '35-45', '>1.6', '0.4-0.6', '-1.5 to -0.5', 'US')` 47× 0.0% → **100.0% LOSS** — FADE (ulta)

### XAUUSD — WIN ≥85% (Follow)
- `('5', 'DOWN', '35-45', '0.8-1.0', '>0.6 large', '-1.5 to -0.5', 'EU')` 50× 100.0% → **100.0% WIN** — FOLLOW
- `('5', 'UP', '55-65', '1.3-1.6', '0.2-0.4', '0.5 to 1.5', 'ASIA')` 47× 100.0% → **100.0% WIN** — FOLLOW
### XAUUSD — LOSS ≥85% (Fade)
- `('5', 'UP', '55-65', '0.8-1.0', '0.2-0.4', '0.5 to 1.5', 'US')` 52× 0.0% → **100.0% LOSS** — FADE (ulta)
- `('5', 'DOWN', '35-45', '0.8-1.0', '0.4-0.6', '-1.5 to -0.5', 'EU')` 49× 0.0% → **100.0% LOSS** — FADE (ulta)

### GBPUSD — WIN ≥85% (Follow)
- `('5', 'DOWN', '35-45', '<0.8', '<0.2 doji', '-1.5 to -0.5', 'EU')` 45× 100.0% → **100.0% WIN** — FOLLOW
- `('5', 'UP', '45-55', '0.8-1.0', '<0.2 doji', '-0.5 to 0.5', 'EU')` 29× 100.0% → **100.0% WIN** — FOLLOW
### GBPUSD — LOSS ≥85% (Fade)
- `('5', 'DOWN', '35-45', '0.8-1.0', '>0.6 large', '-1.5 to -0.5', 'OTHER')` 50× 0.0% → **100.0% LOSS** — FADE (ulta)
- `('5', 'UP', '45-55', '1.3-1.6', '0.2-0.4', '-0.5 to 0.5', 'ASIA')` 43× 0.0% → **100.0% LOSS** — FADE (ulta)

### USDJPY — WIN ≥85% (Follow)
- `('5', 'DOWN', '35-45', '1.0-1.3', '0.4-0.6', '-1.5 to -0.5', 'EU')` 52× 100.0% → **100.0% WIN** — FOLLOW
- `('5', 'DOWN', '45-55', '1.0-1.3', '0.2-0.4', '-1.5 to -0.5', 'EU')` 29× 100.0% → **100.0% WIN** — FOLLOW
### USDJPY — LOSS ≥85% (Fade)
- `('5', 'UP', '55-65', '>1.6', '>0.6 large', '0.5 to 1.5', 'ASIA')` 38× 0.0% → **100.0% LOSS** — FADE (ulta)
- `('5', 'UP', '45-55', '1.3-1.6', '0.4-0.6', '-0.5 to 0.5', 'ASIA')` 27× 0.0% → **100.0% LOSS** — FADE (ulta)

---

## 4. Consensus Ke Saath Link — 91 bars/market wala analysis

| Market | 30 skills consensus hit | 85%+ fingerprint hit | Faisla |
|--------|------------------------|----------------------|--------|
| EUR | 47.3% (43/91) | 96.8% (275/284) | Consensus weak, fingerprint strong — skill pred ko fingerprint se filter karo |
| XAU | 47.3% | 98.6% | Same |
| GBP | 38.5% | 94.3% | GBP me consensus sabse fail — sirf fingerprint pe trade |
| JPY | 60.4% | 95.7% | JPY me dono best — double confirm ka fayda |

> Purana consensus note `repeated-pattern/references/CONSENSUS-SAME-PREDICTION-NOTE.md` me 176 WIN + 176 LOSS bars add kiye — waha 27/30 same par bhi 25-50% fail sikha

---

## 5. Risk & Warnings

- Synthetic 21 din (seed13122025) — live me re-validate karo, slippage/spread alag
- 53-bar streak `('5','UP','55-65','1.0-1.3','>0.6 large','0.5 to 1.5','US')` 100% LOSS — real me 53 nahi 5-10 mile to hi fade karna
- GBP 43% overall sabse low — waha skill prediction based fade zyada kaam karega (kyunki pred galat hota hai)
- JPY OTHER session ke 2 87-92% wale pure 100% nahi — TP 1:1 rakho, 1:2 nahi

---

## 6. A to Z — All Skill × 21 Days = 13,200 Predictions (NEW)

> **User:** *“a to Z jita data he tumhare pass un sab par, saare skill se predict karwao, i mean all skill×21days data= ??”* — **33 skills × 100 × 4 markets = 13,200 possible → 11,515 executed (87.2%) + 1,685 skipped (12.8%)** — details `references/A_TO_Z_PREDICTION_NOTE.md` + `A_TO_Z_STATS.json` (24K) + `data/A_TO_Z_*`

| Market | Possible | Executed | Skipped | Rate | Bars 5m/10m |
|--------|----------|----------|---------|------|-------------|
| EURUSD | 3300 | **2869** | 431 | 86.9% | 6001 / 3001 |
| XAUUSD | 3300 | **2885** | 415 | 87.4% | 6001 / 3001 |
| GBPUSD | 3300 | **2869** | 431 | 86.9% | 6001 / 3001 |
| USDJPY | 3300 | **2892** | 408 | 87.6% | 6001 / 3001 |
| **Total** | **13,200** | **11,515** | **1,685** | **87.2%** | 120K 1m bars |

**Har skill:** 400 possible (100×4) — Top executed `skill-34` & `trader-journal` 368/400 92% (TF10), sab 5m wale 364/400 91% (hour 0/1 skip 36), **LRA** 46/400 11.5% (88.5% skip — sweep/wick strict), `pybroker-indicator` 312/400 78% — full table A_TO_Z note me

**Skip:** Hour 0/1 1176 (69.8% of skips), LRA no sweep/wick 244, RSI filters 148

---

*Skill 37 `skill-prediction-pattern` — Generated 2025-12-14 — 1727 patterns (1082+645) + 33 skills ranking + consensus + A to Z 13,200 predictions — Data `data/85PCT_*` + `data/SKILL_PERFORMANCE_*` + `data/A_TO_Z_*` — Base d972649*
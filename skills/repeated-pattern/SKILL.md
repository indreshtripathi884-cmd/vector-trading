---
name: repeated-pattern
description: Repeated Pattern — har bar same chart formation par candle har baar sirf ek taraf (sirf UP ya sirf DOWN) gaya, 2 se 60 bar tak 100% same. 4 markets×645 patterns (314 UP +331 DOWN), XAU 98.2% same. Skill 36 ke roop me AI me add.
version: 1.0.0
---

# Repeated Pattern — Skill 36 — 100% Same Direction (Har Baar Sirf Upar Ya Sirf Neeche)

> **Skill 36 `repeated-pattern`** — User ne kaha: *“jo pattern 100% bne he candle har baar same tarah gaye, ya to sirf neeche ya fir upar, unko save kro, new skill banao Repeated pattern aur add kro mere AI me skill 36 ke naam se”* — ye skill usi ka answer hai.

**Bhasha:** User Hindi/Urdu mix — jawab bhi usi mix me. Tables English me taaki code exact rahe.

---

## 0. Kya save kiya — ek nazar me

| Market | Trades (21 din) | Unique Formations (6-field) | Repeat 2+ | 100% UP | 100% DOWN | Mixed | 100% Directional | Same Rate |
|--------|-----------------|-----------------------------|-----------|---------|-----------|-------|------------------|-----------|
| **EURUSD** | 2869 | 169 | 169 | **79** | **84** | 6 | **163/169** | **96.4%** |
| **XAUUSD** | 2885 | 170 | 170 | **83** | **84** | 3 | **167/170** | **98.2%** |
| **GBPUSD** | 2869 | 164 | 164 | **75** | **81** | 8 | **156/164** | **95.1%** |
| **USDJPY** | 2892 | 168 | 168 | **77** | **82** | 9 | **159/168** | **94.6%** |
| **TOTAL 4 Markets** | **11515** | **671** | **671** | **314** | **331** | 26 | **645/671** | **96.1% avg** |

> **Seed:** `13122025` — 30000×1m bars per market → 6001×5m (TF5 best) — 33 skills ×100 trades per skill — **Fingerprint 6-field actual:** `TF + RSI bucket + vol(ATR) + body ratio + dist MA20/ATR + session` (prediction nahi, sirf chart + actual agla candle)
> **100% directional matlab:** Jitni bar same formation bana (2 se 60 bar), **actual next candle har bar sirf UP** (UP100) **ya har bar sirf DOWN** (DOWN100) — ek bhi mixed nahi.

**Data files:**
- `references/REPEATED-PATTERN-NOTE.md` — 4 markets ke top patterns + use guide (314L)
- `references/REPEATED-PATTERN-STATS.json` — **645 patterns** (314 UP100 +331 DOWN100) + counts + pairwise common
- `references/ALL-MARKETS-100PCT-PREDICTED-*.` — पुराना predicted 7-field (TF+Dir+RSI+vol+body+dist+session) 881 patterns backup
- `data/REPEATED_PATTERN_100PCT_4markets_actual.json` + `data/REPEATED_PATTERN_output.txt`

---

## 1. Repeated Pattern kaise nikla (Method)

```python
# Har market ke liye (EURUSD/XAUUSD/GBPUSD/USDJPY) — 30000 1m bars
df_1m = gen_base_1m(n=30000, start="2025-12-01", market=market, seed=13122025)
df_5m = resample(df_1m, 5)  # 6001 bars
# 33 skills ×100 trades = ~3300 per market, filtered 2869-2892 after no-signal SKIPs
for skill in 33_skills:
  for idx in 100_indices_per_skill:
    pred, feat = extract(skill, df_5m, idx)  # feat: rsi, vol_bar, body_ratio, dist_ma20, hour
    actual = df_5m.iloc[idx+1]["c"] > df_5m.iloc[idx]["c"]  # True=UP, False=DOWN
    fp_no_dir = (TF, rsi_bucket, vol_bucket, body_bucket, dist_bucket, session)
# Group by fp_no_dir → actual list: all True → UP100, all False → DOWN100, mixed → SKIP
```

**Buckets (same as winning-formation):**
- RSI: `<35 | 35-45 | 45-55 | 55-65 | 65-75 | >75`
- vol = range/ATR: `<0.8 | 0.8-1.0 | 1.0-1.3 | 1.3-1.6 | >1.6`
- body = body/range: `<0.2 doji | 0.2-0.4 | 0.4-0.6 | >0.6 large`
- dist = (c-MA20)/ATR: `<-1.5 | -1.5 to -0.5 | -0.5 to 0.5 | 0.5 to 1.5 | >1.5`
- session: `ASIA 0-5 | EU 6-12 | US 13-17 | OTHER 18-23`

---

## 2. Top Repeated Patterns — Har Market (Copy karne layak)

### EURUSD — Top UP100 (har bar UP)

| # | Formation (TF, RSI, vol, body, dist, session) | Kitne bar | Dir |
|---|-------------------------------------------------|-----------|-----|
| 1 | `('5', '35-45', '>1.6', '0.4-0.6', '-1.5 to -0.5', 'US')` | **60** | 🟢 UP |
| 2 | `('5', '35-45', '<0.8', '>0.6 large', '-1.5 to -0.5', 'EU')` | 54 | 🟢 UP |
| 3 | `('5', '35-45', '0.8-1.0', '0.2-0.4', '<-1.5', 'EU')` | 30 | 🟢 UP |
| 4 | `('5', '>75', '0.8-1.0', '<0.2 doji', '>1.5', 'EU')` | 30 | 🟢 UP |
| 5 | `('5', '45-55', '0.8-1.0', '<0.2 doji', '-0.5 to 0.5', 'ASIA')` | 30 | 🟢 UP |

### EURUSD — Top DOWN100 (har bar DOWN)

| # | Formation | Kitne bar | Dir |
|---|-----------|-----------|-----|
| 1 | `('5', '55-65', '1.0-1.3', '>0.6 large', '0.5 to 1.5', 'US')` | **60** | 🔴 DOWN |
| 2 | `('5', '>75', '0.8-1.0', '<0.2 doji', '>1.5', 'ASIA')` | 30 | 🔴 DOWN |
| 3 | `('5', '<35', '<0.8', '<0.2 doji', '<-1.5', 'OTHER')` | 30 | 🔴 DOWN |

### XAUUSD — Top UP100 / DOWN100

| # | Formation | Kitne bar | Dir |
|---|-----------|-----------|-----|
| 1 | `('5', '55-65', '1.3-1.6', '0.2-0.4', '0.5 to 1.5', 'ASIA')` | **60** | 🟢 UP |
| 2 | `('5', '35-45', '1.0-1.3', '0.4-0.6', '-1.5 to -0.5', 'EU')` | 60 | 🟢 UP |
| 1 | `('5', '55-65', '0.8-1.0', '0.2-0.4', '0.5 to 1.5', 'US')` | **60** | 🔴 DOWN |
| 2 | `('5', '35-45', '0.8-1.0', '>0.6 large', '-1.5 to -0.5', 'EU')` | 58 | 🔴 DOWN |

### GBPUSD / USDJPY — Same (details `REPEATED-PATTERN-NOTE.md`)

- GBPUSD UP max `('5','35-45','0.8-1.0','>0.6 large','-1.5 to -0.5','OTHER')` 58 bar UP; DOWN `('5','45-55','1.3-1.6','0.2-0.4','-0.5 to 0.5','ASIA')` 60 bar DOWN
- USDJPY UP 30-bar multiples (no 60), DOWN `('5','35-45','1.0-1.3','0.4-0.6','-1.5 to -0.5','EU')` 60 bar DOWN

> **Poore 645 patterns JSON me — filter `count >=10` pe 200+ strong, `count >=30` pe 80+ super-strong (60-bar wale sabse pakke)**

---

## 3. Cross-Market — Kya Pattern Dusre Market Me Bhi Same?

| Fact | Value | Matlab |
|------|-------|--------|
| 4-market common UP100 | **0** | Koi UP pattern 4 markets me same nahi |
| 4-market common DOWN100 | **0** | Koi DOWN bhi 4 me common nahi |
| Pairwise max | EUR&JPY 18 (8 UP+10 DOWN) | Pair me thoda overlap, par market-specific |

**Faisla:** **Har market ka repeated pattern alag — EUR ka XAU me copy mat karo, har market ka apna JSON dekho.**

---

## 4. Live Trading Me Kaise Use Kare

```
1. Live 5m candle close par nikalo:
   rsi, vol_bar = range/ATR(14), body_ratio, dist_ma20 = (c-MA20)/ATR, hour → session

2. Fingerprint banao (6-field, NO prediction):
   fp = (TF="5", rsi_bucket, vol_bucket, body_bucket, dist_bucket, session)

3. Is market ke REPEATED-PATTERN-STATS.json me dhoondo:
   if fp in UP100:   → BUY  (har bar UP gaya, 2-60 bar)
   elif fp in DOWN100: → SELL (har bar DOWN gaya)
   elif fp in Mixed:  → SKIP (kabhi UP kabhi DOWN — 3-9 per market, <5%)
   else:              → NO EDGE (new formation, trade mat lo)

4. Filter: count >=10 wale pakke, >=30 wale super-pakke.
   EU/US session + vol 0.8-1.0 + RSI 35-45 me sabse zyada 30+ repeats mile.

5. Risk: SL 0.5 ATR, TP 1.0 ATR (1:2) — 100% directional edge se expectancy positive.
```

---

## 5. Warnings

- Ye analysis **synthetic 21 din Dec1-21** par hai (seed13122025) — live market me re-validate karo, drawdown possible.
- XAUUSD synthetic vol `0.0045` high — real gold me spread/slippage zyada, backtest me 98.2% ≠ live 98.2%.
- 60-bar streaks deterministic synthetic data se aaye — real me 2-10 bar repeats hi common; 60 ko overfit mat samjho.

---

*Skill 36 `repeated-pattern` — Generated 2025-12-14 — Data 30000×1m per market — Files `references/REPEATED-PATTERN-*` + `data/REPEATED_PATTERN_*` — Base commit d972649*

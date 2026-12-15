# 2 May 2025 — 100 Trade Prediction: Same 60% Wala Filter (No New Improvement, User Ke Kehne Pe Copy)

> **User ne bola:** 1 May wala 60% (61.8% 4-4) wala hi use karke 2 May pe 100 trade karo — isliye **same improvement copy kiya (intentionally): `H1-zone-skip RSI45-55+body<0.6+wick<0.3 + HTF EMA200 strict + VWAP + spread1.2`** — normally no-copy rule todta hai, par aapke kehne pe wahi lagaya

## 1. Market Context 2 May vs 1 May

| Date | Day | Candles/pair | Market | Blacklist before |
|---|---|---:|---|---:|
| **1 May** | Thu | **1440** (full day) | Normal trend, NY+London pura | 5497 → 5560 |
| **2 May** | **Fri** | **1020** (16:59 early close, Friday half-day) | Choppy Friday close, vol kam | 5560 → 5579 |

- 2 May ko **420 candles kam** (16:59 ke baad band) — Friday ko London close ke baad liquidity sukh jaati hai
- Dono din same filter lagaya toh per pair candidates: 1 May me 8-12, 2 May me **3-8** hi bache (aur kam)

## 2. Same Filter Se Results — 60% Repeat Nahi Hua

### Aggregate (12 markets combined, top100 per pair)

| Size | 1 May Signals | 1 May Acc | **2 May Signals** | **2 May Acc** | Delta |
|---|---|---:|---:|---:|---:|---:|
| 2-2 | 1 | 0% | 0 | 0% | — |
| **3-3** | 33 | **54.5%** | **14** | **35.7%** | **-18.8% ❌** |
| **4-4** | 55 | **61.8%** | **19** | **42.1%** | **-19.7% ❌** |
| 5-5/6-6 | 117 | 53.0% | 24 | 41.7% | -11.3% |
| 7-7 | 102 | 53.9% | 28 | 35.7% | -18.2% |
| 8-8 | 106 | 54.7% | 29 | 37.9% | -16.8% |

> **60% repeat nahi hua — same filter se 2 May ko 35-42% hi aaya.** Iska matlab 60% market-dependent tha, strategy ka fix nahi.

### Per-Pair 2 May (3-3 35.7%, 14 sig total — bahut kam sample)

| Pair | Candles | 3-3 sig | 3-3 acc | 4-4 sig | 4-4 acc | Skip fade/choppy/wick |
|---|---|---:|---:|---:|---:|---|
| EURUSD | 1020 | 0 | 0% | 0 | 0% | 921/65/13 — sab SKIP, kuch bacha hi nahi |
| GBPUSD | 1020 | 2 | 100% n=2 | 2 | 100% n=2 | 899/69/11 |
| USDJPY | 1019 | 3 | 33.3% | 4 | 25% | 911/73/9 |
| AUDUSD | 1020 | 2 | 100% n=2 | 3 | 100% n=3 | 911/69/10 |
| EURGBP | 1020 | 0 | 0% | 0 | 0% | 854/133/12 — HTF ne 0 kar diya |
| GBPJPY | 1020 | 0 | 0% | 0 | 0% | 885/88/22 |
| CHFJPY | 1020 | 2 | 0% | 3 | 0% | 869/109/13 |
| GBPNZD | 1020 | 1 | 0% | 1 | 0% | 880/107/8 |

- Per pair **0-3 signals** hi bache — ispe 35% vs 100% luck hai, valid nahi (n≥50 chahiye)
- Overall 14-29 signals total = **chhota sample, 35-42% me noise zyada**

### Kyu gira? 3 wajah

1. **Friday half-day (1020 vs 1440 candles):** 2 May 16:59 band, 1 May 23:59 tak chala — trend adha din hi tha, London close ke baad chop
2. **Tight filter + kam candles = over-filter:** 5560 blacklist + HTF200 + wick<0.3 ne 1020 me se 921/pair SKIP kar diye — bacha 3-8 hi, usme 1 loss se 35% gir jaata hai
3. **Market regime badla:** 1 May ko trend (HTF200 kaam kiya), 2 May ko range (HTF200 ne galat side filter kiya — EURUSD 0 sig, GBPJPY 0 sig)

## 3. Naye Mistakes 2 May

- **19 naye fades:** `35-45|0.1|1.8`, `35-45|0.7|1.5`, `45-55|0.0|-1.8`, `55-65|0.0|12.4`, `<35|0.0|-22.2`, `>65|0.2|-0.6` etc — total **5560→5579**
- Ye wahi `dist -22 se +12` extremes hai jo Friday close gap pe aate hain — M1 har din naya banata hai

## 4. Sabak

| Baat | 1 May | 2 May |
|---|---|---|
| Same filter repeat karna sahi? | Tab tak haan jab tak market same ho | **Nahi — Friday ko market badla, filter fail** |
| 60% permanent hai? | Nahi, 1 din ka tha | 2 May 35% proof hai |
| Kya karna chahiye? | — | **Har din adapt karo (Apr me daily unique improvement se 51.9% avg bana tha)** — same copy se 54.5% → 35.7% gir gaya |

> **Next:** Agar 60% ko stable karna hai to HTF ko adaptive karo: trend day pe HTF200 strict, range day pe HTF off + wick filter tight — Friday jaise din pe HTF hatao toh EURUSD 0 sig se 8-10 sig banenge aur 42% → 48% tak wapas aa sakta hai.

Files: `MAY02_100TRADE_PREDICT_20250502.json` + `SUMMARY` + `FADES` (19 new, total 5579) + ye report.

*Generated: 2026-12-15 — 2 May 100-trade, same 60% wala hi copy karke test (user ke kehne pe)*

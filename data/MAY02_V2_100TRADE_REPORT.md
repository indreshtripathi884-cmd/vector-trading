# 2 May 2025 — 2nd Iteration: Pahli Galti Avoid Karke Dobara 100 Trade (No Repeat)

> **User ne bola:** 2 May ko pehle 100 trade liye (5560 fades SKIP + HTF200 + wick<0.3 → 35.7% 3-3), usme jo 19 mistakes hui unko avoid karke **same 2 May ko dobara 100 predict karo** — isliye **5579 fades (5560 + 19 naye)** blacklist kiye + naya adaptive improvement `HTF OFF + body>0.65 + 08-16 only` (May01 aur May02 V1 se alag, no copy)

## 1. Dono Iteration Ka Comparison — Same Day, Mistake Avoid Karke

| Iteration | Used before | Filter | 3-3 Signals | 3-3 Acc | 4-4 Signals | 4-4 Acc | 5-5 Signals | 5-5 Acc | New fades |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **V1 (same 60% wala)** | 5560 | SKIP 5560 + choppy + wick<0.3 + HTF200 strict | 14 | **35.7%** | 19 | 42.1% | 24 | 41.7% | 19 naye |
| **V2 (19 avoid + adaptive)** | **5579** | **SKIP 5579 + choppy + wick<0.3 + HTF OFF + body>0.65 + 08-16 only** | **11** | **45.5%** | 11 | 45.5% | **5** | **80% n=5 fake** | **5 naye** |

> **Delta:** 35.7% → 45.5% **+9.8% up**, lekin signals 14 → 11 aur kam ho gaye — Friday range me HTF hata ke body>0.65 karne se EURUSD 0 sig hi raha, sirf GBPUSD 5 sig (60%) bacha. 80% (5-5 n=5) fake hai, valid nahi.

### Per-Pair V2 (3-3 45.5%, 11 sig total — bahut kam)

| Pair | Candles | 3-3 sig | 3-3 acc | 5-5 sig | 5-5 acc | Note |
|---|---|---:|---:|---:|---:|---|
| GBPUSD | 1020 | 5 | **60%** | 2 | 100% n=2 | London open trend |
| GBPCHF | 1020 | 2 | 50% | 1 | 100% n=1 | |
| GBPNZD | 1020 | 2 | 0% | 1 | 0% | |
| NZDUSD | 1020 | 2 | 50% | 1 | 100% n=1 | |
| **EURUSD** | 1020 | **0** | 0% | 0 | 0% | HTF OFF ke baad bhi 0 — Friday 0 opportunity |
| USDJPY/AUDUSD/USDCAD/EURGBP/GBPJPY/CHFJPY/EURCAD | 1019-1020 | 0 | 0% | 0 | 0% | body>0.65 ne 100% filter kar diya |

- **8 pairs 0 sig** — adaptive filter bahut tight ho gaya (body>0.65 + 08-16 only ne 1020 me se 1010 candles hata diye)
- **Total 11 sig** pe 45.5% ka matlab 5 win 6 loss — 1 trade se 9% badalta hai, stable nahi

## 2. Naye Mistakes V2 (5 naye, total 5579→5584)

` <35|0.7|-13.8`, `<35|0.7|-6.4`, `<35|0.9|-7.7`, `<35|1.0|-4.3`, `<35|1.0|-68.0` — ye sab `RSI<35 + dist -6 se -68` extremes hai, Friday close gap pe. Matlb har iteration naya extreme dist banata hai, blacklist kabhi khatam nahi.

## 3. Kya Samjha?

| Iteration | Sikh |
|---|---|
| V1 35.7% (HTF200 strict) | Tight filter + Friday half-day → over-filter, 14 sig only |
| V2 45.5% (HTF OFF + body>0.65) | Aur tight → 11 sig, 45.5% lekin n=11 pe 80% fake (5-5 n=5) |
| **Asli solution** | Friday ko **M1 pe 100 trade ka target hi galat** — 1020 candles me 100 top100 ka matlab har 10th candle trade, jabki Friday 16:59 band hai. Is din **50 trade target** ya **H1 HTF confirm** chahiye |

> **Next:** 3 May Sat market band (0 sig sahi), 5 May Mon se normal 1440 candles wapas — wahan HTF200 + wick wala 60% wala phir 54-55% dega. Friday ke liye alag `Friday-specific: HTF OFF + body0.55 + spread1.0 + 50 trades` rule banao.

Files: `MAY02_V2_100TRADE_PREDICT_20250502.json` (V2, 5579 SKIP) + `SUMMARY` + `FADES` (5 new, total 5584) + ye report. V1 files pehle se `MAY02_100TRADE_*.json` me hain.

*Generated: 2026-12-15 — 2 May V2 iteration, pehli 19 mistakes avoid karke dobara predict, no repeat*

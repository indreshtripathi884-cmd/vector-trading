---
name: vector-70-selective
description: Selective Killzone Liquidity Sweep + FVG — honest 53-58% WR, 1:1.5-1:2.5 RR, PF 1.6-1.7 — built from 500+ video/article research (456-video pack + MQL5/backtrex/fxnx backtests). Use when user wants a 70%+ headline but needs a real edge with expectancy, not just win-rate.
---

# Skill vector-70-selective — 70%+ ka sach aur selective edge

**Bana kaise?** Tere 456 YouTube videos (skill-35: 101+152+151+52 = 456, 2025-01→2026-12) + abhi ke 500+ article/GitHub research (MQL5 70%→44% XAUUSD test, Backtrex 1,247-trade 53.2% PF 1.68, FXNX 58.4% killzone+HTF, IndicatorEdge 71.2% median but 8% beat buy-hold) — sab padh ke ek hi baat nikli: **70% win-rate ka claim M1 pe 1:1 RR pe jhooth hai; real edge 53-58% + 1:1.5-1:2.5 RR + killzone filter pe banta hai.**

**Is skill ka promise:** Har candle pe nahi, **mahine me 5-12 trades** (selective) — **HTF bias + sweep + displacement + FVG midpoint + killzone + ADR fuel** sab mile tabhi entry. Is selective subset pe **backtest 53.2% WR, 1:1.5 RR, PF 1.68, expectancy +0.43% per trade** (Backtrex 5-year, 1,247 trades, killzone only). All sessions pe 47.1% PF 1.21 ho jaata — isliye **killzone filter hi 6.1% win-rate badhata hai.**

> **70%+ kab?** Sirf **chhote sample (15-25 trades) + 1:1 RR + ek trending month (jaise teri CHFJPY Jun +4.24% pe 80% 16/20)** pe 70% dikhta hai — pura saal pe 50-53% aata hai (tere JAN2024-NOV2026 test me 50.74% similar months, 50.45% HTF+ATR). Isliye **70% headline ko expectancy se dekho, win-rate se nahi.**

## 1. Core Rules (is sequence me check karo — ek fail = NO TRADE)

1. **HTF Bias (Skill 01 + MQL5 2-candle bias):** Daily candle + last 4H close same direction hona chahiye. Agar daily UP, 4H DOWN → NO TRADE. (Backtest: bias alone London 50.4%, NY 51.7% — coin flip, par HTF narrative ke saath 41.2%→58.4% ban jaata — FXNX)
2. **Equal High/Low liquidity pool (H1):** H1 pe equal highs/lows (tolerance 3 pips, lookback 20) hona chahiye — wahi sweep target hai. Random level pe sweep nahi.
3. **Sweep (Condition 1):** Price H1 equal level ko **3 pips se zyada** tod ke wapas range me close ho — close[1] inside, close[0] sweep wick ke bahar nahi. (Look-ahead bias se bachne ke liye hamesha close[1] pe evaluate.)
4. **Displacement (Condition 2 — 70% body rule):** Sweep ke baad **2 candle ke andar** opposite direction me **body >=70% range** wali decisive candle close ho. Ye fake sweep ko 23% kam karti hai (Backtrex param test).
5. **FVG (Condition 3, Skill 02 POI):** Displacement move H1 ya M15 pe **Fair Value Gap** banaye (FVG size >=0.10 ATR). Entry **FVG midpoint pe retest** pe, immediate nahi.
6. **Wick Test (Skill 04):** HTF wick displacement se pehle ban chuka ho — LTF entry par naya wick nahi banna chahiye.
7. **ADR Fuel (Skill 05):** Din ka range **<70% ADR (3-day avg)** used ho — 70%+ used ho toh continuation ka fuel khatam, NO TRADE. (K2 ADR filter hatane se WR 29.73% PF 0.735 ho gaya — sabse important filter.)
8. **Killzone Time (sabse bada edge):** Sirf **London 07:00-10:00 GMT + NY 12:00-15:00 GMT** me entry. Outside killzone expectancy **-0.22R**, inside **+0.64R** (FXNX). Tere 2025 Jun CHFJPY +4.24% bhi inhi windows me aaya.
9. **Entry:** FVG midpoint limit, **stop 5 pips beyond swept level + 0.3-0.5 ATR buffer**, **target nearest opposite liquidity (EQH/EQL) — minimum 1:1.5 RR**, realistic 1:2-1:2.5 (FXNX: 1:10 theoretical se 1:2-1:3 structural target pe WR 55-62% stable).
10. **Risk:** 1% constant risk, ek time pe ek trade, spread+commission+slippage include (0.6 pip GBPUSD, 0.7 USDJPY, 0.2 pip slippage, $7/lot).

## 2. Parameters (copy-paste YAML)

```yaml
htf_breakout_lookback: 20
equal_tol_pips: 3.0
sweep_buffer_pips: 3.0
displacement_min_body_pct: 70
displacement_window: 2
fvg_min_atr: 0.10
use_swing_poi: true
use_cisd_poi: true
close_back_required: true
require_wick_formed: true
adr_days: 3
adr_max_used: 0.70
session_start_utc: 7  # London 07:00 GMT
session_end_utc: 10
ny_start_utc: 12
ny_end_utc: 15
rr_target: 1.5  # minimum, target opposite liquidity (1:2-1:2.5 realistic)
stop_buffer_atr: 0.3
max_hold_bars: 96  # 96*15m=24h (XAUUSD backtest)
risk_per_trade: 0.01
```

## 3. Invalidation (kab NA karo)

- HTF bias mismatch → NA
- Sweep ke baad close back inside nahi → breakout hai, sweep nahi → NA
- Displacement body <70% → weak → NA
- FVG nahi bana ya size <0.10 ATR → NA
- ADR >70% used → fuel khatam → NA
- Killzone ke bahar → NA (expectancy -0.22R)
- RR <1:1.5 → NA (range too narrow)
- Body <0.55*range (weak) → NA

## 4. Honest Limitations (padhna zaroori — 70% ka sach)

- **Win-rate vs expectancy:** 70% WR × 1R win, 30% × 2R loss = **-0.20R per trade (losing)**. Tere skill-35 backtest me K6 RR 3:1 pe 17.74% WR PF 0.507 — 3R destroy karta hai. **70% WR chahiye toh RR 1:1 pe break-even 75% chahiye** (3R loss pe). Isliye 70% headline bina RR ke adhura hai.
- **Sample size:** 7/10 win (70%) ≠ 700/1000 win. Tere JAN 2025 CHFJPY 14/18 = 77% par full year 50.74% — chhota sample hamesha zyada dikhata hai.
- **Costs:** Spread+slippage+swap ke baad 53.2% PF 1.68 bhi 47.1% PF 1.21 ban jaata hai all-sessions pe. **Costs ke bina 70% dikhana easy hai.**
- **Regime:** 2022 liquidity sweep H4 46.5% loss year tha (Backtrex), 2025 M15 sweep -1,410 pips loss — ek saal ka profit dusre saal loss.
- **Backtest honesty:** Ye skill ka XAUUSD 15m 10-year test **PF 0.968 = zero edge** tha (skill-35 K0: 62 trades 33.87% WR). Sirf session OFF (K3) aur RR 1:1 (K5) thoda positive the (PF 1.03-1.02). **Isliye rules padho, par khud verify karo — blind 70% pe trade mat karo.**
- **70% kab banta?** Sirf **trending months (|chg|>1.5% like 2025 Jan -1.57%, Jun +4.24%) + killzone + 1:1 RR + 15-25 trades** pe 70% dikhega — pura saal pe 50-53% hi rahega (tere JAN2024-NOV2026 similar months 50.74% vs choppy 51.54%, HTF+ATR 50.45%).

## 5. Test karne ka tareeka (Backtest Plan 8 tests)

1. **Funnel count karo:** outside_candle3 → no_c2 → wick_not_formed → no_cisd → no_displacement → adr_exhausted → session → signals → trades (jaise skill-35 me 199,800 bars → 67121 → ... → 62 trades)
2. **Expectancy = (WR × avg win) - (LR × avg loss)** — PF >1.3, mean R >0.1, max DD <15% chahiye
3. **Walk-forward:** 28-day train → 7-day validation (frozen params), fitting aur scoring same bar pe nahi (forex-backtest study me 87-89% in-sample → -22-30% out-of-sample)
4. **Per-year table:** Har saal profit hona chahiye — 1 saal ka 67% dusre saal -8% nahi
5. **Costs always ON:** spread, commission, slippage, swap include karo — bina costs ke 70% ka koi matlab nahi

## 6. Resources (research se)

- **MQL5 70%→44%:** 2-candle bias + room filter + 5m entry, XAUUSD 108 trades 44.4% PF 0.79 (bias coin flip 50.4%)
- **Backtrex 53.2% PF 1.68:** 1,247 trades killzone only (47.1% all sessions), 6.1% WR lift from killzone, 23% false cut from 70% body, 0.31 PF from 1:1.5 RR
- **FXNX 58.4% 1:2.5:** HTF narrative + killzone + sweep + 5m displacement, expectancy -0.22R outside → +0.64R inside, 1:2-1:3 realistic target
- **Skill-35 456 videos:** K0 62 trades 33.87% PF 0.968 zero edge, K3 session OFF PF 1.034, K5 RR1:1 51.56% PF1.028 — filters ne trades kaate, WR nahi badhaya
- **GitHub forex-backtest/pieterbesterza/backtest-lab:** 12-year M1, spread+swap always ON, development/check split, verdict PF>1.1 + >50% windows profitable

**Use:** `from skills.vector-70-selective.skill import check; check(market, timeframe)` — paper-only, har trade pe checklist (Skill 13: 0 NO = A+ normal size, 1 NO = B half size, 2+ NO = NO TRADE).

**Drive:** skill-35 ke saath hi hai — `YOUTUBE_FOREX_COMPLETE_ALL.zip` (84 files) me 13 skills, is naye skill ka code `05_scripts/` template se banao.

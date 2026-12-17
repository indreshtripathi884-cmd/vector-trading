---
name: inside_bar_H1
description: H1 Inside Bar Breakout — Mother + Inside + Breakout close, NY 03-11 window, ATR filtered, 2R. JAN 2025 best 51.28% across 12 markets.
---

# inside_bar_H1 — JAN 2025 me sabse best (51.28%)

> Yehi ek skill JAN 2025 me 39 trades me 20 win diya (51.28%). Baaki 4 skills 32-39% pe fail.

## Rules (from fxbacktest + JAN test)

1. **H1 Mother candle** (any hour) -> next H1 **completely inside** mother (high <= mother high, low >= mother low)
2. **Signal candle** next H1 **close beyond mother**: close > mother high = BUY, close < mother low = SELL
3. **Window**: signal open 03:00-11:00 NY = **08:00-16:00 UTC** only
4. **ATR filter**: mother range 0.05 - 0.5 ADR (ADR = ATR(H1,14)*24). Tiny/huge mothers skip
5. **Entry**: next H1 open
6. **SL**: opposite end of mother (BUY SL = mother low, SELL SL = mother high)
7. **TP**: 2R (2x stop distance)
8. **Time exit**: if not hit, close at 16:00 NY (M1 evaluation uses 600-bar timeout)

## JAN 2025 Performance (RR 1:2, 12 markets)

| Market | Result |
|---|---|
| EURUSD | 75% 3/4 |
| GBPUSD | 100% 3/3 |
| EURGBP | 60% 3/5 |
| CHFJPY | 75% 3/4 |
| GBPNZD | 100% 1/1 |
| **TOTAL** | **51.28% 20/39** |

Baaki skills (ict_1m_sweep_fvg 38%, ict_london_ny 36%, orb_1m_ny 32%, goldmine_asian 39%) isse kam thi, isliye user ne sirf ye rakhne bola.

## Code reference
See `/tmp/predict_new_skills_jan2025.py` -> `skill_inside_bar_h1()` — build_h1 + atr_calc + mother/inside/signal check.

## Usage
Use only this skill for next backtests (FEB-DEC 2025).


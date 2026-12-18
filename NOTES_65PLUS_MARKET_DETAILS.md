# NOTES — Jab 65%+ Accuracy Aayi (Future ke liye)

> Branch: `arena/00fc4f5d-vector-trading` | Period: **2025 JAN-DEC (12 markets, M1)** | Ensemble: **8-skill 58.03% combo + KING 2-2** | Filter: **Unanimous/Majority 5/8 + EMA200 HTF + Chop RSI45-55 skip**
> Generated: 2026-12-16 | Files: `JAN2025_TOP88_ACCURACY.json`, `GBPJPY_CHFJPY_8SKILL_MONTHLY_2025.json`, `KING_MONTHLY_2025_JAN_DEC.json`, `EVERGREEN_2025_1JAN_31DEC_1to9.json`, `PREDICTIONS_1JAN31JAN2025.json`

**Rules:** Sirf **5+ signals** wali 65%+ entries li hain. **10+ signals wali reliable** maano, 5-9 wali small-sample outlier.

## TOP 65%+ List (reliable first)

| Date/Period | Market | Accuracy | Wins/Signals | Candles | Strategy | Note |
|-------------|--------|----------|--------------|---------|----------|------|
| **2025-01 overall 2-pair** | GBPJPY+CHFJPY (combined) | **75.86%** | 22/29 | — | 8-skill 58.03% | Best 2-pair month, Jan |
| 2025-01 | **CHFJPY** | **77.78%** | 14/18 | 31489 | 8-skill A | Yen weak Jan, breakout HTF |
| 2025-01 (pred) | CHFJPY | 77.78% | 14/18 | 31489 | same as above (PREDICTIONS file) | Confirm |
| 2025-01 | **GBPJPY** | **72.73%** | 8/11 | 31559 | 8-skill A | Same yen move |
| 2025-01 | GBPNZD | 66.67% | 8/12 | 31523 | 8-skill A | — |
| 2025-01 (B combo) | CHFJPY | **78.95%** | 15/19 | 31489 | 8-skill B (9-skill) | 1 extra win vs A |
| 2025-01 (B) | GBPNZD | 69.23% | 9/13 | 31523 | 8-skill B | — |
| 2025-01 (C alt) | EURGBP | 80.0% | 4/5 | 31574 | 8-skill C | Small sample ⚠️ |
| 2025 full year (2-2) | **AUDUSD** | **78.12%** | 25/32 | 371210 | 2-2 fx-scanner+pybroker (EVERGREEN) | **Yearly outlier, 32 sig only** — check HTF |
| 2025-02 | GBPJPY | 64.29% | 9/14 | — | 8-skill | Feb bhi ok, not in list but near 65 |
| 2025-03 | GBPJPY | **65.22%** | 15/23 | 30477 | 8-skill | Mar GBPJPY best |
| 2025-05 | GBPJPY | 50.0% | 10/20 | — | 8-skill | Drops |
| 2025-06 | **CHFJPY** | **80.0%** | 16/20 | 30465 | 8-skill | **Jun CHFJPY top, yen selloff** |
| 2025-06 (KING) | GBPNZD | 66.67% | 4/6 | 30384 | KING 2-2 scanner+pybroker | Small sample |
| 2025-07 | AUDUSD (KING) | **100%** | 5/5 | 32941 | KING 2-2 | Small sample, July king |
| 2025-09 (KING) | GBPUSD | 80.0% | 4/5 | 31441 | KING 2-2 | Small sample |
| 2025-09 (KING) | EURGBP | 66.67% | 4/6 | 31432 | KING 2-2 | Small sample |
| 2025-12 (KING) | GBPUSD | 100% | 5/5 | 31294 | KING 2-2 | Small sample |

**Key pattern:**
- **65%+ kab?** Mostly **yen pairs (GBPJPY/CHFJPY) Jan-Mar, Jun** pe — jab yen trend clear tha (HTF EMA200 aligned). **Jul-Oct me 32-43% pe gir gayi** (range).
- **Kaunsa market?** **CHFJPY (77-80%) > GBPJPY (65-72%) > GBPNZD > AUDUSD** — **JPY aur NZD volatile months me best**.
- **Kaunsi strategy?** **8-skill majority 5/8** ne Jan me 75.86% diya (best), KING 2-2 ne July/Dec me 100% (5 signals, small sample, use with caution).

## Reliable vs Small-sample

- **Reliable (10+ sig):** CHFJPY 77.78% 14/18 (Jan), CHFJPY 80% 16/20 (Jun), GBPJPY 72.73% 8/11 (Jan, borderline), AUDUSD 78.12% 25/32 (yearly) — **in par focus karo future me**.
- **Small sample (5-9 sig):** EURGBP 80% 4/5, KING 100% 5/5 — **ignore karo, 1-2 trades se 80% aa jaata hai**.

## Market detail for future

- **CHFJPY / GBPJPY** — trade karo jab **HTF EMA200 trend + ATR expansion >1.2*avg** ho (fine-tune filter). Jan-Jun me yehi condition thi.
- **AUDUSD** — 2025 full year 78.12% 2-2 pe yearly outlier — check karo: 32 signals me se 25 win, 372k candles me se — rare, but repeat test Feb 2025 me 52.94% tha (normal).
- **Avoid:** Jul-Aug-Oct — sab pairs 40-43% (range), yen consolidation months.

## Kya karna future me?

1. **Har month ka yahi note update karo** — `data/GBPJPY_CHFJPY_8SKILL_MONTHLY_2025.json` ko append karo.
2. **Trade only when 65%+ condition met:** yen pair + HTF aligned + ADR bacha ho + session London/NY.
3. **Small-sample 65% ko trade mat karo** — kam se kam 10 signals wala 65% hi trade.

---
*Generated from 65%+ hits across 5 files, 25 entries with ≥5 sig, 14 with ≥10 sig.*

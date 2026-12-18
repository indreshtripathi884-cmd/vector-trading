# HTF+ATR Filter Result — Similar Months (JAN 2024 - NOV 2026)

> Filter: **HTF strict (EMA20 + close both vs EMA200) + ATR>1.15*avg + body>0.55** | Similar months only (|chg|>=1.3% trending like 2025 Jan -1.57% / Jun +4.24%) | Markets: GBPJPY+CHFJPY

## Overall (35 months similar)

| Version | Accuracy | Wins/Signals | Signals |
|---------|----------|--------------|---------|
| **Plain (no HTF+ATR)** | **50.74%** | 443/873 | 873 |
| **HTF+ATR strict** | **50.45%** | 279/553 | 553 |
| **Improvement** | **-0.29%** | — | **-320 signals (-36.7% cut)** |

> **No edge:** HTF+ATR ne signals 36% kaat diye par accuracy same rahi.

## Kahan HTF+ATR ne help kiya vs nuksan kiya

**Help kiya (improve):**
| Month | Market | Plain -> HTF+ATR | Note |
|-------|--------|------------------|------|
| 202502 CHFJPY -1.20% | 50.0% 13/26 -> **62.5% 5/8** | +12.5% | Down trend, ATR ne chop kaata |
| 202504 CHFJPY +2.55% | 60.0% 6/10 -> **83.33% 5/6** | +23.3% | Strong up, HTF aligned |
| 202506 CHFJPY +4.24% | 80.0% 16/20 -> **91.67% 11/12** | +11.6% | Jun TOP, HTF perfect |
| 202607 GBPJPY -1.50% | 73.91% 17/23 -> **75.0% 12/16** | +1% | Jan 2025 jaisa down, HTF helped |
| 202504 GBPJPY -1.25% | 62.5% 10/16 -> 54.55% 6/11 | -8% | Actually down |

**Nuksan kiya (worse):**
| Month | Market | Plain -> HTF+ATR | Note |
|-------|--------|------------------|------|
| 202402 GBPJPY +2.03% | 43.75% 7/16 -> **28.57% 2/7** | -15.1% | Up trend par HTF ne rok diya |
| 202404 GBPJPY +3.01% | 52.63% 10/19 -> **25.0% 1/4** | -27.6% | Trending but HTF too strict |
| 202412 CHFJPY +2.18% | 72.73% 16/22 -> **62.5% 5/8** | -10% | Good plain, HTF cut winners |
| 202501 GBPJPY -2.20% | 72.73% 8/11 -> **50.0% 2/4** | -22.7% | Jan BEST month, HTF ruined |

## Conclusion

- **Similar months pe HTF+ATR ka koi fayda nahi** — plain 50.74% vs HTF 50.45% same hai, bas signals kam hue.
- **Kuch months me +23% improve (202504 CHFJPY), kuch me -27% loss (202404 GBPJPY)** — net zero.
- **2025 Jan ka 77.78% bhi HTF+ATR se 81.82% 9/11 hua (thoda better), par GBPJPY Jan 72.73% -> 50.0% big loss** — isliye overall same.

**Next:** Sirf HTF+ATR se nahi hoga. **RR 1:1.5 (take profit bada) ya session filter (London 14:30-17:30 IST) try karna padega** — wahi XAUUSD backtest me K3 session OFF se PF 1.034 hua tha.

*File: `/tmp/htf_atr.log` full monthly table, `data/PREDICT_2024_2026_SIMILAR.json` base.*

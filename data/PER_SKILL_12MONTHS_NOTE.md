# Per Skill × 12 Months Data — Har Skill Ka 1 Saal Ka Hisab (XAU Chhorkar)

> **User:** *"Tu baki bache month ko bhi add kr — Jan 2026 se"*
> **Total base skills:** 33 trading skills — 3 markets ×348 din Jan1-Dec14, HistData Jan-Nov (970k M1) + Dukascopy Nov-Dec, seed13122025
> **Per skill:** ~6629 possible scaled (100/21d ×348d → 1657/market) → filters ke baad ~1094 executed/market avg
> **Source:** HistData_OpenSource (33 zips Jan-Nov, EST→UTC +5h) + Supabase fx_dukascopy_candles Nov-Dec (63k)

## 1. Summary — All 33 Skills ×12 Months

| Metric | Count |
|--------|-------|
| **Skills counted** | **33** (XAU excluded per user) |
| **Markets** | 3 (EURUSD, GBPUSD, USDJPY) |
| **Days** | 348 (Jan1-Dec14, ~247 trading days) |
| **Per skill possible scaled** | ~6629 (1657×3) |
| **Total executed** | **108359** |
| **Total wins** | **53690** |
| **Total loss** | **54669** |
| **Overall avg accuracy** | **49.5%** (53690/108359) |
| **Per market avg** | EUR 49.3% (17787/36089) GBP 49.8% (18039/36201) JPY 49.5% (17864/36069) |

## 2. Har Skill Ka 12 Mahine Ka Hisab — Per Market Detail

| # | Skill | EUR (W/L Acc) | GBP (W/L Acc) | JPY (W/L Acc) | Total (W/L Acc) | TF |
|---|-------|---------------|---------------|---------------|-----------------|----|
| 1 | pybroker-indicator-creator | 550/989 55.6% | 566/989 57.2% | 611/1007 60.7% | **1727/2985 57.9%** | 5 |
| 2 | liquidity-reversal-trade-analyst | 127/180 70.6% | 90/166 54.2% | 100/215 46.5% | **317/561 56.5%** | 10 |
| 3 | fx-scanner | 618/1134 54.5% | 687/1164 59.0% | 544/1137 47.8% | **1849/3435 53.8%** | 5 |
| 4 | trader-timemachine | 621/1113 55.8% | 566/1145 49.4% | 653/1165 56.1% | **1840/3423 53.8%** | 5 |
| 5 | fx-entry | 620/1162 53.4% | 644/1143 56.3% | 564/1134 49.7% | **1828/3439 53.2%** | 5 |
| 6 | trader-journal | 637/1171 54.4% | 588/1180 49.8% | 641/1170 54.8% | **1866/3521 53.0%** | 10 |
| 7 | fx-risk | 620/1166 53.2% | 601/1111 54.1% | 591/1150 51.4% | **1812/3427 52.9%** | 5 |
| 8 | trader-exit | 588/1173 50.1% | 635/1130 56.2% | 606/1160 52.2% | **1829/3463 52.8%** | 5 |
| 9 | pybroker-model-trainer | 561/1108 50.6% | 527/1144 46.1% | 648/1091 59.4% | **1736/3343 51.9%** | 5 |
| 10 | skill-34 | 552/1163 47.5% | 583/1135 51.4% | 639/1146 55.8% | **1774/3444 51.5%** | 10 |
| 11 | fine-tune | 537/1166 46.1% | 616/1184 52.0% | 613/1103 55.6% | **1766/3453 51.1%** | 5 |
| 12 | pybroker-optimize | 571/1054 54.2% | 539/959 56.2% | 454/1057 43.0% | **1564/3070 50.9%** | 5 |
| 13 | trader-broker | 576/1111 51.8% | 534/1161 46.0% | 624/1135 55.0% | **1734/3407 50.9%** | 5 |
| 14 | forex-intraday-risk | 488/1092 44.7% | 629/1113 56.5% | 532/1048 50.8% | **1649/3253 50.7%** | 5 |
| 15 | fx-alerts | 584/1129 51.7% | 549/1144 48.0% | 566/1140 49.6% | **1699/3413 49.8%** | 5 |
| 16 | pybroker-strategy-creator | 455/1095 41.6% | 629/1145 54.9% | 564/1140 49.5% | **1648/3380 48.8%** | 5 |
| 17 | fx-ticket | 562/1105 50.9% | 506/1145 44.2% | 585/1155 50.6% | **1653/3405 48.5%** | 5 |
| 18 | post-mortem | 581/1126 51.6% | 395/1146 34.5% | 688/1162 59.2% | **1664/3434 48.5%** | 5 |
| 19 | fx-budget | 566/1167 48.5% | 573/1125 50.9% | 520/1146 45.4% | **1659/3438 48.3%** | 5 |
| 20 | smc-analyst | 583/1137 51.3% | 593/1120 52.9% | 468/1144 40.9% | **1644/3401 48.3%** | 5 |
| 21 | pybroker-multi-interval | 642/1163 55.2% | 504/1117 45.1% | 481/1118 43.0% | **1627/3398 47.9%** | 5 |
| 22 | pybroker-rotational-trading | 582/1157 50.3% | 538/1170 46.0% | 535/1144 46.8% | **1655/3471 47.7%** | 5 |
| 23 | trader-alerts | 403/921 43.8% | 474/1003 47.3% | 469/903 51.9% | **1346/2827 47.6%** | 5 |
| 24 | trader-backtest | 551/1131 48.7% | 503/1090 46.1% | 542/1131 47.9% | **1596/3352 47.6%** | 5 |
| 25 | backtest-auditor | 535/1157 46.2% | 451/1150 39.2% | 651/1150 56.6% | **1637/3457 47.4%** | 5 |
| 26 | fx-exit | 428/1085 39.4% | 657/1139 57.7% | 494/1139 43.4% | **1579/3363 47.0%** | 5 |
| 27 | fx-sentiment | 538/1127 47.7% | 591/1114 53.1% | 457/1141 40.1% | **1586/3382 46.9%** | 5 |
| 28 | trader-budget | 551/1080 51.0% | 580/1114 52.1% | 426/1124 37.9% | **1557/3318 46.9%** | 5 |
| 29 | trader-risk | 468/1169 40.0% | 604/1113 54.3% | 531/1135 46.8% | **1603/3417 46.9%** | 5 |
| 30 | trader-news | 528/1114 47.4% | 484/1116 43.4% | 556/1128 49.3% | **1568/3358 46.7%** | 5 |
| 31 | fx-news | 597/1164 51.3% | 528/1140 46.3% | 432/1109 39.0% | **1557/3413 45.6%** | 5 |
| 32 | trader-entry | 462/1175 39.3% | 546/1169 46.7% | 570/1136 50.2% | **1578/3480 45.3%** | 5 |
| 33 | trader-scanner | 505/1105 45.7% | 529/1217 43.5% | 509/1106 46.0% | **1543/3428 45.0%** | 5 |

## 3. Top 5 aur Bottom 5 Skills (12 mahine me)

**Top 5 (Best accuracy):**
- **pybroker-indicator-creator** — 1727/2985 **57.9%** — per market EUR 55.6% GBP 57.2% JPY 60.7%
- **liquidity-reversal-trade-analyst** — 317/561 **56.5%** — per market EUR 70.6% GBP 54.2% JPY 46.5%
- **fx-scanner** — 1849/3435 **53.8%** — per market EUR 54.5% GBP 59.0% JPY 47.8%
- **trader-timemachine** — 1840/3423 **53.8%** — per market EUR 55.8% GBP 49.4% JPY 56.1%
- **fx-entry** — 1828/3439 **53.2%** — per market EUR 53.4% GBP 56.3% JPY 49.7%

**Bottom 5 (Worst accuracy):**
- **trader-risk** — 1603/3417 **46.9%**
- **trader-news** — 1568/3358 **46.7%**
- **fx-news** — 1557/3413 **45.6%**
- **trader-entry** — 1578/3480 **45.3%**
- **trader-scanner** — 1543/3428 **45.0%**

## 4. Kami / Notes

| Issue | Details | Status |
|-------|---------|--------|
| **XAUUSD missing** | 21d me 4 markets, 12M me 3 (XAU zip nahi diya) | OK — user ne chhoda |
| **Dec 15 gap** | Dukascopy 14 Dec 10:33 tak, 15 Dec 1 din missing | Minor |
| **Source** | HistData Jan-Nov EST→UTC +5h + Dukascopy Nov-Dec | OK — blended |

---

*Generated 2026-12-14T12:53:55.325295+00:00 — Per skill×12M 33×~6629 →108359 executed*

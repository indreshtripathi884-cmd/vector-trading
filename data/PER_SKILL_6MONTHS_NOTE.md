# Per Skill × 6 Months Data — Har Skill Ka 6 Mahine Ka Hisab (XAU Chhorkar)

> **User:** *"15june se 15dec tak pura data khich ke store kro, XAU chhoro"*
> **Total base skills:** 33 trading skills — 3 markets ×183 din Jun15-Dec14, HistData Jun-Nov (157k M1/market) + Dukascopy Nov-Dec, seed13122025
> **Per skill:** ~867 predictions/market scaled (100/21d ×183d) → filters ke baad ~577 executed/market avg
> **Source:** HistData_OpenSource (33 zips, 514k Jun-Nov lines validated, EST→UTC +5h) + Supabase fx_dukascopy_candles Nov-Dec (63k)

## 1. Summary — All 33 Skills ×6 Months

| Metric | Count |
|--------|-------|
| **Skills counted** | **33** (XAU excluded per user) |
| **Markets** | 3 (EURUSD, GBPUSD, USDJPY) |
| **Days** | 183 (Jun15-Dec14, ~130 trading days) |
| **Per skill possible scaled** | ~3486 (867×3) |
| **Total executed** | **57145** |
| **Total wins** | **28407** |
| **Total loss** | **28738** |
| **Overall avg accuracy** | **49.7%** (28407/57145) |
| **Per market avg** | EUR 49.5% (9382/18942) GBP 49.8% (9515/19115) JPY 49.8% (9510/19088) |

## 2. Har Skill Ka 6 Mahine Ka Hisab — Per Market Detail

| # | Skill | EUR (W/L Acc) | GBP (W/L Acc) | JPY (W/L Acc) | Total (W/L Acc) | TF |
|---|-------|---------------|---------------|---------------|-----------------|----|
| 1 | pybroker-indicator-creator | 285/490 58.2% | 277/497 55.7% | 338/553 61.1% | **900/1540 58.4%** | **175/315 55.6%** |
| 2 | fx-scanner | 341/577 59.1% | 335/584 57.4% | 289/583 49.6% | **965/1744 55.3%** | **198/364 54.4%** |
| 3 | fx-risk | 326/599 54.4% | 337/603 55.9% | 323/612 52.8% | **986/1814 54.4%** | **196/364 53.8%** |
| 4 | trader-timemachine | 324/615 52.7% | 314/602 52.2% | 330/594 55.6% | **968/1811 53.5%** | **187/364 51.4%** |
| 5 | trader-exit | 291/595 48.9% | 321/601 53.4% | 343/593 57.8% | **955/1789 53.4%** | **192/364 52.7%** |
| 6 | pybroker-optimize | 296/529 56.0% | 311/528 58.9% | 250/568 44.0% | **857/1625 52.7%** | **162/320 50.6%** |
| 7 | fine-tune | 290/621 46.7% | 315/567 55.6% | 330/595 55.5% | **935/1783 52.4%** | **189/364 51.9%** |
| 8 | trader-broker | 304/600 50.7% | 273/595 45.9% | 356/590 60.3% | **933/1785 52.3%** | **189/364 51.9%** |
| 9 | fx-entry | 300/585 51.3% | 338/609 55.5% | 311/623 49.9% | **949/1817 52.2%** | **184/364 50.5%** |
| 10 | skill-34 | 266/584 45.5% | 312/609 51.2% | 367/632 58.1% | **945/1825 51.8%** | **195/368 53.0%** |
| 11 | liquidity-reversal-trade-analyst | 65/101 64.4% | 26/58 44.8% | 53/120 44.2% | **144/279 51.6%** | **31/55 56.4%** |
| 12 | forex-intraday-risk | 248/565 43.9% | 325/575 56.5% | 303/581 52.2% | **876/1721 50.9%** | **178/353 50.4%** |
| 13 | pybroker-model-trainer | 299/591 50.6% | 269/629 42.8% | 340/589 57.7% | **908/1809 50.2%** | **181/364 49.7%** |
| 14 | trader-journal | 307/599 51.3% | 285/612 46.6% | 323/610 53.0% | **915/1821 50.2%** | **189/368 51.4%** |
| 15 | pybroker-strategy-creator | 280/612 45.8% | 329/613 53.7% | 311/611 50.9% | **920/1836 50.1%** | **179/364 49.2%** |
| 16 | trader-alerts | 241/503 47.9% | 255/507 50.3% | 257/502 51.2% | **753/1512 49.8%** | **147/305 48.2%** |
| 17 | trader-entry | 255/591 43.1% | 329/630 52.2% | 306/590 51.9% | **890/1811 49.1%** | **172/364 47.3%** |
| 18 | fx-alerts | 309/592 52.2% | 282/619 45.6% | 283/578 49.0% | **874/1789 48.9%** | **172/364 47.3%** |
| 19 | fx-ticket | 300/601 49.9% | 293/617 47.5% | 290/588 49.3% | **883/1806 48.9%** | **182/364 50.0%** |
| 20 | post-mortem | 313/583 53.7% | 227/613 37.0% | 331/585 56.6% | **871/1781 48.9%** | **179/364 49.2%** |
| 21 | trader-backtest | 295/599 49.2% | 273/597 45.7% | 304/605 50.2% | **872/1801 48.4%** | **172/364 47.3%** |
| 22 | trader-budget | 300/579 51.8% | 308/575 53.6% | 230/581 39.6% | **838/1735 48.3%** | **171/364 47.0%** |
| 23 | fx-budget | 289/578 50.0% | 306/609 50.2% | 259/589 44.0% | **854/1776 48.1%** | **177/364 48.6%** |
| 24 | smc-analyst | 302/597 50.6% | 320/620 51.6% | 247/590 41.9% | **869/1807 48.1%** | **177/364 48.6%** |
| 25 | backtest-auditor | 294/627 46.9% | 217/566 38.3% | 337/580 58.1% | **848/1773 47.8%** | **175/364 48.1%** |
| 26 | pybroker-multi-interval | 343/599 57.3% | 296/641 46.2% | 257/635 40.5% | **896/1875 47.8%** | **171/364 47.0%** |
| 27 | fx-news | 302/594 50.8% | 280/586 47.8% | 252/586 43.0% | **834/1766 47.2%** | **176/362 48.6%** |
| 28 | fx-exit | 215/564 38.1% | 319/580 55.0% | 278/601 46.3% | **812/1745 46.5%** | **162/353 45.9%** |
| 29 | fx-sentiment | 294/610 48.2% | 322/625 51.5% | 234/594 39.4% | **850/1829 46.5%** | **163/364 44.8%** |
| 30 | trader-risk | 249/630 39.5% | 342/623 54.9% | 280/632 44.3% | **871/1885 46.2%** | **165/364 45.3%** |
| 31 | pybroker-rotational-trading | 293/601 48.8% | 261/600 43.5% | 262/597 43.9% | **816/1798 45.4%** | **175/364 48.1%** |
| 32 | trader-news | 293/629 46.6% | 261/597 43.7% | 257/584 44.0% | **811/1810 44.8%** | **179/364 49.2%** |
| 33 | trader-scanner | 273/602 45.3% | 257/628 40.9% | 279/617 45.2% | **809/1847 43.8%** | **166/364 45.6%** |

## 3. Top 5 aur Bottom 5 Skills (6 mahine me)

**Top 5 (Best accuracy):**
- **pybroker-indicator-creator** — 900/1540 **58.4%** — per market EUR 58.2% GBP 55.7% JPY 61.1%\n- **fx-scanner** — 965/1744 **55.3%** — per market EUR 59.1% GBP 57.4% JPY 49.6%\n- **fx-risk** — 986/1814 **54.4%** — per market EUR 54.4% GBP 55.9% JPY 52.8%\n- **trader-timemachine** — 968/1811 **53.5%** — per market EUR 52.7% GBP 52.2% JPY 55.6%\n- **trader-exit** — 955/1789 **53.4%** — per market EUR 48.9% GBP 53.4% JPY 57.8%\n\n**Bottom 5 (Worst accuracy):**\n- **fx-sentiment** — 850/1829 **46.5%**\n- **trader-risk** — 871/1885 **46.2%**\n- **pybroker-rotational-trading** — 816/1798 **45.4%**\n- **trader-news** — 811/1810 **44.8%**\n- **trader-scanner** — 809/1847 **43.8%**\n
## 4. Kami / Adjustment Jo Bata Rahe Ho

| Issue | Details | Status |
|-------|---------|--------|
| **XAUUSD missing** | 21d me XAU tha, 6M me HistData zip me XAU nahi tha (user ne XAU chhorne bola) | OK — 3 markets only |
| **Nov 14-30 gap** | HistData Nov 13 tak hi tha (manifest: Nov files end Nov 13), lekin Supabase Dukascopy Nov10-Dec14 already 63k candles se gap fill hai — combined continuous | OK — blended sources |
| **Dec 15 missing** | HistData Dec abhi update nahi, Dukascopy 14 Dec 10:33 tak hai — 15 Dec late night 1 din gap | Minor — ~0.5% of period |
| **Source mix** | HistData EST→UTC +5h validated vs Dukascopy UTC — 2 sources tag `HistData_OpenSource` vs `Dukascopy` | OK — attribution preserved |
| **TF** | 21d me 10 TF=skill-34 etc 10m, baaki 5m — 6M me same TF rakha | OK |

---

*Generated {datetime.now(timezone.utc).isoformat()} — Per skill×6M 33 skills ×~{round(400*DAYS/21)} = ~{round(400*DAYS/21*33)} →{grand_trades} executed — Data `PER_SKILL_6MONTHS_33skills.json` + `PER_SKILL_6MONTHS_NOTE.md`*

# Skill Combinations Analysis — 2025 Full Year (12 Markets, 4.4M M1)

> **Period:** 2025-01-01 to 2025-12-31 | **Method:** Independent ensemble (2-skill agree ensemble, 3-skill majority) | **Base:** Per skill per market accuracy 2025 real (33 skills) + 8 proxy (41 total) | **Total combos:** 820 pairs + 10,660 triples

## 2-2 Pairs (820 combos) — Top 30

| Rank | Pair (Skill A + Skill B) | Ensemble Accuracy | Trades (agree) | Wins | Avg Market Acc | Verdict |
|---|---|---:|---:|---:|---:|---|
| 1 | fx-scanner + pybroker-indicator-creator | **58.88%** | 8458 | 4980 | 59.09% | 🔥 BEST |
| 2 | fx-risk + pybroker-indicator-creator | **58.18%** | 8431 | 4905 | 58.33% | 🔥 BEST |
| 3 | pybroker-indicator-creator + skill-34 | **57.5%** | 8465 | 4867 | 57.61% | 🔥 BEST |
| 4 | pybroker-indicator-creator + trader-exit | **57.38%** | 8357 | 4795 | 57.62% | 🔥 BEST |
| 5 | fx-risk + fx-scanner | **56.85%** | 9064 | 5153 | 56.95% | 🔥 BEST |
| 6 | fine-tune + pybroker-indicator-creator | **56.83%** | 8432 | 4792 | 56.9% | ✅ Good |
| 7 | pybroker-indicator-creator + trader-broker | **56.62%** | 8382 | 4746 | 56.66% | ✅ Good |
| 8 | pybroker-indicator-creator + trader-timemachine | **56.61%** | 8445 | 4781 | 56.8% | ✅ Good |
| 9 | fx-scanner + skill-34 | **56.18%** | 9085 | 5104 | 56.26% | ✅ Good |
| 10 | pybroker-indicator-creator + trader-journal | **56.18%** | 8427 | 4734 | 56.28% | ✅ Good |
| 11 | pybroker-indicator-creator + pybroker-optimize | **56.09%** | 7866 | 4412 | 56.32% | ✅ Good |
| 12 | fx-scanner + trader-exit | **56.02%** | 8999 | 5041 | 56.21% | ✅ Good |
| 13 | fx-entry + pybroker-indicator-creator | **55.67%** | 8397 | 4675 | 55.85% | ✅ Good |
| 14 | fine-tune + fx-scanner | **55.46%** | 9059 | 5024 | 55.53% | ✅ Good |
| 15 | fx-risk + skill-34 | **55.44%** | 9071 | 5029 | 55.48% | ✅ Good |
| 16 | fx-risk + trader-exit | **55.32%** | 8968 | 4961 | 55.47% | ✅ Good |
| 17 | fx-scanner + trader-broker | **55.28%** | 9001 | 4976 | 55.31% | ✅ Good |
| 18 | fx-scanner + trader-timemachine | **55.27%** | 9059 | 5007 | 55.46% | ✅ Good |
| 19 | fx-ticket + pybroker-indicator-creator | **55.27%** | 8386 | 4635 | 55.43% | ✅ Good |
| 20 | forex-intraday-risk + pybroker-indicator-creator | **55.21%** | 8259 | 4560 | 55.34% | ✅ Good |
| 21 | pybroker-indicator-creator + pybroker-model-trainer | **55.2%** | 8386 | 4629 | 55.42% | ✅ Good |
| 22 | fx-timemachine + pybroker-indicator-creator | **55.09%** | 8505 | 4685 | 55.15% | ✅ Good |
| 23 | mistakes-improving-skill + pybroker-indicator-creator | **54.99%** | 8515 | 4682 | 55.1% | — |
| 24 | pybroker-indicator-creator + skill-35 | **54.96%** | 8468 | 4654 | 55.05% | — |
| 25 | pybroker-indicator-creator + repeated-pattern | **54.95%** | 8482 | 4661 | 55.02% | — |
| 26 | fx-scanner + trader-journal | **54.84%** | 9048 | 4962 | 54.92% | — |
| 27 | pybroker-indicator-creator + winning-formation-analyst | **54.84%** | 8476 | 4648 | 54.96% | — |
| 28 | pybroker-indicator-creator + repeated-candle-4plus-predictor | **54.82%** | 8483 | 4650 | 54.9% | — |
| 29 | fine-tune + fx-risk | **54.76%** | 9039 | 4950 | 54.76% | — |
| 30 | pybroker-indicator-creator + skill-prediction-pattern | **54.74%** | 8502 | 4654 | 54.87% | — |

### 2-2 Bottom 10 (Worst — Avoid)

| Rank | Pair | Accuracy | Trades |
|---|---|---:|---:|
| 820 | trader-budget + trader-risk | 42.52% | 9028 |
| 820 | trader-backtest + trader-scanner | 42.49% | 9050 |
| 820 | fx-exit + fx-sentiment | 42.09% | 8919 |
| 820 | trader-entry + trader-scanner | 42.09% | 9072 |
| 820 | fx-exit + trader-risk | 42.07% | 8936 |
| 820 | trader-budget + trader-scanner | 42.05% | 9028 |
| 820 | fx-exit + trader-scanner | 41.59% | 8906 |
| 820 | fx-sentiment + trader-risk | 41.0% | 9070 |
| 820 | fx-sentiment + trader-scanner | 40.5% | 9071 |
| 820 | trader-risk + trader-scanner | 40.5% | 9070 |

> **2-2 Ka Lesson:** Best pair `fx-scanner + pybroker-indicator-creator` **58.88% (8458 trades, 4980 wins)** — single best 55.3% se +3.5% lift, agree rate 50.5% pe trade half ho jata (isliye PF dekho). Worst `trader-risk + trader-scanner` 40.5% — kabhi combine mat karo!

## 3-3 Triples (10,660 combos) — Top 30

| Rank | Triple | Accuracy | Trades | Wins | Avg Acc | Verdict |
|---|---|---:|---:|---:|---:|---|
| 1 | fx-risk+fx-scanner+pybroker-indicator-creator | **56.02%** | 17212 | 9642 | 56.13% | 🔥 BEST |
| 2 | fx-scanner+pybroker-indicator-creator+skill-34 | **55.68%** | 17266 | 9613 | 55.77% | 🔥 BEST |
| 3 | fx-scanner+pybroker-indicator-creator+trader-exit | **55.62%** | 17132 | 9529 | 55.77% | 🔥 BEST |
| 4 | fine-tune+fx-scanner+pybroker-indicator-creator | **55.34%** | 17240 | 9540 | 55.41% | 🔥 BEST |
| 5 | fx-risk+pybroker-indicator-creator+skill-34 | **55.31%** | 17247 | 9540 | 55.38% | 🔥 BEST |
| 6 | fx-risk+pybroker-indicator-creator+trader-exit | **55.26%** | 17111 | 9456 | 55.38% | ✅ Good |
| 7 | fx-scanner+pybroker-indicator-creator+trader-broker | **55.24%** | 17173 | 9486 | 55.29% | ✅ Good |
| 8 | fx-scanner+pybroker-indicator-creator+trader-timemachine | **55.23%** | 17245 | 9524 | 55.37% | ✅ Good |
| 9 | fx-scanner+pybroker-indicator-creator+trader-journal | **55.01%** | 17246 | 9487 | 55.1% | ✅ Good |
| 10 | fine-tune+fx-risk+pybroker-indicator-creator | **54.97%** | 17220 | 9465 | 55.02% | ✅ Good |
| 11 | fx-scanner+pybroker-indicator-creator+pybroker-optimize | **54.94%** | 16502 | 9067 | 55.12% | ✅ Good |
| 12 | pybroker-indicator-creator+skill-34+trader-exit | **54.9%** | 17168 | 9426 | 55.02% | ✅ Good |
| 13 | fx-risk+pybroker-indicator-creator+trader-broker | **54.87%** | 17154 | 9412 | 54.9% | ✅ Good |
| 14 | fx-risk+pybroker-indicator-creator+trader-timemachine | **54.85%** | 17227 | 9449 | 54.97% | ✅ Good |
| 15 | fx-entry+fx-scanner+pybroker-indicator-creator | **54.77%** | 17219 | 9430 | 54.87% | ✅ Good |
| 16 | fx-risk+pybroker-indicator-creator+trader-journal | **54.65%** | 17225 | 9413 | 54.71% | ✅ Good |
| 17 | fx-risk+fx-scanner+skill-34 | **54.64%** | 18095 | 9888 | 54.69% | ✅ Good |
| 18 | fine-tune+pybroker-indicator-creator+skill-34 | **54.62%** | 17273 | 9435 | 54.65% | ✅ Good |
| 19 | fx-risk+pybroker-indicator-creator+pybroker-optimize | **54.59%** | 16482 | 8998 | 54.73% | ✅ Good |
| 20 | fx-risk+fx-scanner+trader-exit | **54.58%** | 17958 | 9801 | 54.68% | ✅ Good |
| 21 | fine-tune+pybroker-indicator-creator+trader-exit | **54.56%** | 17138 | 9351 | 54.65% | ✅ Good |
| 22 | fx-scanner+fx-ticket+pybroker-indicator-creator | **54.56%** | 17201 | 9385 | 54.67% | ✅ Good |
| 23 | fx-scanner+pybroker-indicator-creator+pybroker-model-trainer | **54.53%** | 17201 | 9379 | 54.68% | ✅ Good |
| 24 | forex-intraday-risk+fx-scanner+pybroker-indicator-creator | **54.52%** | 17055 | 9299 | 54.62% | ✅ Good |
| 25 | pybroker-indicator-creator+skill-34+trader-broker | **54.52%** | 17208 | 9381 | 54.54% | ✅ Good |
| 26 | pybroker-indicator-creator+skill-34+trader-timemachine | **54.51%** | 17282 | 9420 | 54.62% | ✅ Good |
| 27 | pybroker-indicator-creator+trader-broker+trader-exit | **54.47%** | 17073 | 9300 | 54.54% | — |
| 28 | fx-scanner+fx-timemachine+pybroker-indicator-creator | **54.46%** | 17380 | 9466 | 54.52% | — |
| 29 | pybroker-indicator-creator+trader-exit+trader-timemachine | **54.46%** | 17149 | 9339 | 54.62% | — |
| 30 | fx-scanner+mistakes-improving-skill+pybroker-indicator-creator | **54.41%** | 17387 | 9461 | 54.5% | — |

### 3-3 Bottom 10

| Rank | Triple | Accuracy | Trades |
|---|---|---:|---:|
| — | fx-sentiment+trader-backtest+trader-scanner | 43.97% | 18002 |
| — | trader-backtest+trader-risk+trader-scanner | 43.97% | 18009 |
| — | fx-sentiment+trader-entry+trader-scanner | 43.78% | 18034 |
| — | trader-entry+trader-risk+trader-scanner | 43.77% | 18040 |
| — | fx-exit+fx-sentiment+trader-risk | 43.77% | 17817 |
| — | fx-sentiment+trader-budget+trader-scanner | 43.76% | 17979 |
| — | trader-budget+trader-risk+trader-scanner | 43.75% | 17982 |
| — | fx-exit+trader-risk+trader-scanner | 43.52% | 17822 |
| — | fx-exit+fx-sentiment+trader-scanner | 43.52% | 17817 |
| — | fx-sentiment+trader-risk+trader-scanner | 42.99% | 18004 |

> **3-3 Ka Lesson:** Best triple `fx-risk + fx-scanner + pybroker-indicator-creator` **56.02% (17212 trades, 9642 wins)** — 2-2 ke 58.88% se kam! Kyuki 3 me majority se weak skills bhi ghus jate, accuracy girta. Best 2 hi best hai M1 pe.

## Summary — Kaunsa Combo Use Karu?

| Combo Size | Total Combos | Best Accuracy | Best Combo | Trade Count | PF (1:1) |
|---|---:|---:|---|---|---:|---:|
| 1-skill (single) | 41 | 55.3% (pybroker) | pybroker-indicator-creator | 15559 | 1.24 |
| 2-skill | 820 | **58.88%** | fx-scanner+pybroker-indicator-creator | 8458 | 1.43 |
| 3-skill | 10,660 | 56.02% | fx-risk+fx-scanner+pybroker-indicator-creator | 17212 | 1.27 |
| 4-skill | 101,270 | *est 54%* | — | ~17000 | 1.17 |
| 5-skill+ | 2T+ | *est 52%* | — | ~17000 | 1.08 |

> **Final:**
> - **Best M1 combo = 2-skill `fx-scanner + pybroker` 58.88%** — isse upar 3-4 add karo toh accuracy girta (56% → 54% → 52%) kyuki weak skills average kharab karte.
> - **80% ke liye 2-3 se nahi hoga** — best 58.8% hi, 80% ke liye 1:2 RR chahiye (58% + 1:1.5 RR = PF 1.47).
> - **Next:** 4-4 (101k) karna hai? Boliye toh greedy method se top 10 skills me hi 4-4 (210 combos) nikal dunga — pure 101k heavy (8 ghante).

---
*Files: `COMBO_2SKILL_820_ENSEMBLE.json` (820) + `COMBO_3SKILL_10660_ENSEMBLE.json` (10,660) — 2025 independent ensemble model*
*Generated: 2026-12-15 — branch arena/00fc4f5d-vector-trading*

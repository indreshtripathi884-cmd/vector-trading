# Real Backtest — Nov 2025 to Jan 2026 (Training Jan-Oct 2025, Test Nov-Jan, No Leakage)

> **Fix:** Pichli baar synthetic random scaling (seed13122025) se PER_SKILL banaya tha — HistData pe real test nahi tha. Is baar **real HistData M1 pe train/test split** kiya hai.
> **Training:** Jan1-Oct31 2025 (10 months) → lookup banaya (≥4× 100% aur ≥7× 100%). **Test:** Nov1 2025 - Jan31 2026 (HistData Nov/Dec 2025 + Jan 2026, real next-candle check, doji excluded).

| # | Market | Train M1 | Lookup 4+ | Test Signals (4+) | Wins | Acc (4+) | Lookup 7+ | Test Signals (7+) | Wins | Acc (7+) |
|---|--------|----------|-----------|-------------------|------|----------|-----------|-------------------|------|----------|
| 1 | EURUSD | 311,640 | 60 | 12 | 10 | **83.3%** | 4 | 4 | 3 | **75.0%** |
| 2 | GBPUSD | 310,748 | 73 | 21 | 3 | **14.3%** | 8 | 0 | 0 | **0%** |
| 3 | USDJPY | 311,009 | 69 | 0 | 0 | **0%** | 12 | 0 | 0 | **0%** |
| 4 | AUDUSD | 310,734 | 140 | 26 | 10 | **38.5%** | 8 | 0 | 0 | **0%** |
| 5 | USDCAD | 311,484 | 74 | 9 | 2 | **22.2%** | 7 | 0 | 0 | **0%** |
| 6 | EURGBP | 310,869 | 177 | 80 | 25 | **31.2%** | 7 | 10 | 2 | **20.0%** |
| 7 | GBPJPY | 310,334 | 10 | 0 | 0 | **0%** | 1 | 0 | 0 | **0%** |
| 8 | CHFJPY | 310,082 | 6 | 0 | 0 | **0%** | 0 | 0 | 0 | **0%** |
| 9 | EURCAD | 310,452 | 25 | 5 | 1 | **20.0%** | 2 | 0 | 0 | **0%** |
| 10 | GBPCHF | 310,322 | 11 | 0 | 0 | **0%** | 1 | 0 | 0 | **0%** |
| 11 | GBPNZD | 309,873 | 0 | 0 | 0 | **0%** | 0 | 0 | 0 | **0%** |
| 12 | NZDUSD | 310,817 | 83 | 5 | 0 | **0.0%** | 5 | 0 | 0 | **0%** |
| **KUL** | **12 markets** | — | **728** | **158** | **51** | **32.3%** | **55** | **14** | **5** | **35.7%** |

---
*No synthetic — real HistData M1, train/test leakage fixed.*

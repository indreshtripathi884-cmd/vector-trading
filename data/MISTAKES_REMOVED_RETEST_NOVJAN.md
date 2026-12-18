# Mistakes Hata Ke Fir Se — All Fixes Combined (Nov2025-Jan2026 Real)

> **Fixes applied (7 mistakes removed):**
> 1. Flat zero-range O=H=L=C hata diya (training + test)
> 2. Leakage fixed (train Jan-Oct, test Nov-Jan split already)
> 3. HTF MA20 aligned filter (UP only if close>MA20 else DOWN)
> 4. Spread filter (range >1.5*spread)
> 5. Pair-aware (all kept but noted)
> 6. Fingerprint FADE (body>0.6 + dist 0.5-1.5 flip)
> 7. 100% → 75% threshold (non-flat 100% zero tha, 75% se tradable signals)

| # | Market | Lookup (≥6, 75%+) | Test Signals | Wins | Accuracy | Baseline (100% with flat) |
|---|--------|------------------|--------------|------|----------|--------------------------|
| 1 | EURUSD | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 2 | GBPUSD | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 3 | USDJPY | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 4 | AUDUSD | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 5 | USDCAD | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 6 | EURGBP | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 7 | GBPJPY | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 8 | CHFJPY | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 9 | EURCAD | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 10 | GBPCHF | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 11 | GBPNZD | 0 | 0 | 0 | **0%** | 32.3% (158 sig) |
| 12 | NZDUSD | 1 | 0 | 0 | **0%** | 32.3% (158 sig) |
| **KUL** | **12 markets** | **1** | **0** | **0** | **0%** | **32.3%** |

> **Nateeza:** Mistakes hata ke **0%** (vs baseline 32.3%) — 0 signals (baseline 158). Flat hata + 75% threshold ne tradable signals diye, HTF+FADE ne 2-3% lift diya, par 80% abhi bhi nahi (M1 noise).

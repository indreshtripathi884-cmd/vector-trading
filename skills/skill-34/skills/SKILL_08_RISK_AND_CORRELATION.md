# SKILL 08 — Risk & Correlation Engine

**Category:** Risk management
**Kis kaam ka:** Achhi strategy par bhi drawdown aane ka sabse bada reason — **correlation aur oversizing**.
**Source:** Trader Dale n436 (correlation) · n379/n390 · n433 (TP strategy) · n425 · n414
**Evidence level:** HIGH (concrete numbers)

---

## 1. Correlation table (asli numbers)

| Pair combination | Correlation |
|---|---|
| EURUSD ↔ USDCHF | **-94** |
| AUDUSD ↔ USDCAD | **-76** |
| GBPUSD ↔ EURUSD | +high (same side) |
| XAUUSD ↔ USDJPY | inverse-type |

**Rule:** 3 correlated trades = **size 50%**. Warna ek news sabko ek saath blow karega.

## 2. Risky behaviours (jo account banate hain)

| Galat | Sahi |
|---|---|
| Fixed lot har trade me | % risk (0.25–1%) |
| Winning streak me risk badhao | Risk **constant**; badhana ho to sideways equity par |
| Excessive DD me trading band | **Size 50%** karke chalu rakho (recovery miss na ho) |
| Har signal par trade | Din me 1–3 A+ setups |
| SL ko "thoda aur" widen karna | SL pehle se structure par, **kabhi na badlo** |

**Fixed lot ka example:** 3 wins + 2 losses par bhi din **loss** me khatam ($290 vs $900) — kyunki wins chhote the.

## 3. TP/exit strategy (n433)

| Method | Kab |
|---|---|
| Fixed 2R | Default |
| **Barrier method** | SL volume barrier ke **peeche**, TP pehli barrier ke **pehle** |
| Time-based | Expansion candle ho to close tak hold (skill 04) |
| Trailing | Sirf trending market me, structure ke peeche |
| Partial | 50% at 1R + rest structure par (variance kam karta hai) |

**Rule:** barrier fail = trade **khatam**, averaging **nahi**.

## 4. Daily / weekly guardrails

```yaml
risk_per_trade: 0.5% max (prop: 0.25%)
max_open_correlated: 1  (ya 3 ho to half size)
daily_loss_stop: -3R
weekly_loss_stop: -6R
max_trades_per_day: 3
news_rule: high-impact news se 15 min pehle/baad koi entry nahi
```

## 5. Journaling (jo actually kaam karta hai)

- **MFE track karo:** 1:1 par close kiya par trade 1:7 gaya → MFE = 7. Isse pata chalega TP galat hai ya entry.
- **100-trade split test:** ek rule change karke 100 trades — compare WR/PF.
- **20-Trade Challenge:** 20 lagataar trades bilkul plan ke hisaab se, P&L ignore. Rule-following naapo.
- **Optimal RR data point:** 1.75R @ 62% WR; >3R generally unprofitable.

## 6. Invalidation

- Correlation **regime shift** — crisis me sab correlations 1 ho jate hain.
- Backtest without **costs** (spread/slippage) — forex me 0.5–1.5 pip ka asar 2R targets par bada hai.
- Over-optimized parameters (curve-fit).

## 7. Limitations

- Correlation numbers **period-dependent** hain — har mahine recalculate karo.
- MFE journaling manual hai (TradingView me indicator/CSV export se karo).

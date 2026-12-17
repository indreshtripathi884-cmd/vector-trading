# SKILL 07 — Prop Firm Maths & Sizing

**Category:** Account survival / risk engine
**Kis kaam ka:** Challenge pass karna **arithmetic** hai — isko arithmetic ki tarah treat karo, strategy ki tarah nahi.
**Source:** Trader Drysdale uUOQlEysBsA · Sterling/Trader Dale n437 (**177,000 traders data**) · Day Trading & Jesus n443
**Evidence level:** HIGH (177k sample) + arithmetic (verifiable)

---

## 1. Sabse pehla correction: account size

| Aap sochte ho | Reality |
|---|---|
| $50,000 account | **$2,000** hi asli working capital hai (max drawdown) |
| Target $3,000 | = **150%** of jo aap lose kar sakte ho → **1.5:1 hurdle** |

- **Futures:** 10% target / 10% DD nahi — typically $3k target vs $2k DD, **single phase** (tighter).
- **Forex:** 10% target / 10% DD, **double phase** (looser).
- Likh lo: *"Mera real account = max drawdown. Goal = uske 150% se pehle 100% na khona."*

## 2. Sizing ka asli hisaab

| Risk/trade | $ amount (50K/2K) | Kitne losses = fail |
|---|---|---|
| 1.0% ($500) | DD ka **25%** | **4** |
| 0.5% ($250) | DD ka 12.5% | 8 |
| **0.25% ($125)** | DD ka 6.25% | **16** |

> "1% risk karo" ka standard advice prop account par **suicide** hai. 0.25% se chhota lo to edge ko **time** milta hai.

**Counter-intuitive:** chhota size = dheema nahi, **zyada pass rate**. 1% par 6 winners chahiye par 4 losses me fail; 0.25% par 24 winners chahiye par 16 losses ki room.

## 3. Variance trap (ye samajhna zaroori hai)

Same strategy, same 6W/4L, sirf **order** alag:
- **Trader A** — winners pehle → **pass**
- **Trader B** — losers pehle → **fail**

| Setup | Variance | Prop me result |
|---|---|---|
| 55% WR @ 1:1 | Medium | Order par depend — kabhi pass, kabhi fail |
| **70% WR @ 0.5:1** | **Low** | **Zyada likely pass** (smooth equity) |
| 40% WR @ 3:1 | High | Home-run chahiye — zyadatar fail |

> Prop me **consistency > profitability**. Singles maaro, home runs nahi.

## 4. 177,000 traders ka data (n437) — benchmark table

| Metric | Payout rate |
|---|---|
| RR **2:1 – 2.5:1** | **60%** |
| Win rate **60%+** | **80%** |
| Max **3 trades/din** | Discipline correlate |
| Max **3 losses/din** | Capital preserve |
| Markets **≤ 3** | Focus correlate |

## 5. Ready-to-use ruleset

```yaml
account: 50000
max_drawdown: 2000
risk_per_trade: 0.25%      # $125
daily_loss_limit: 3R       # 3 losses = band
daily_trade_limit: 3
max_markets: 3
min_rr: 2.0                # kyunki data 2:1-2.5:1 par best
stop_after: target_hit     # din ka target aa gaya to band
correlation_rule: agar 3 correlated pairs khule hain -> size 50%
```

## 6. Invalidation / red flags

- Consistency rule (best day < 30-40% of total profit) → **ek bade din se fail** ho sakte ho.
- Trailing drawdown (futures) → profit lock karo, **breakeven par SL** shift.
- News day par overnight hold → gap se DD blow.
- "3 din me pass" wali videos (n443) **demo** hoti hain — repeatable nahi.

## 7. Limitations

- Firm ke rules badalte hain — apne firm ka **exact** DD type (static/trailing/EOD) verify karo.
- 177k data **survivorship-biased** ho sakta hai (sirf funded accounts).

# SKILL 05 — ADR Fuel Filter (Din ka Range Khatam?)

**Category:** Daily filter / overtrading control
**Kis kaam ka:** "Aaj aur trades lene chahiye ya nahi" ka **mechanical** jawab. PDH/PDL breakout ke fakeouts ka main reason yahi hai.
**Source:** TTrades n453 (70K) "ADR + PDH/PDL — No More Fakeouts"
**Evidence level:** MEDIUM (calculation clear, statistic nahi)

---

## 1. ADR kaise nikaalo

```
ADR = pichhle N din ke (high - low) ka average
Example (n453): (297 + 379 + 314) / 3 = 990 / 3 = 330 points
TradingView: indicator "ADR" (daily) add karo — manual maths ki zaroorat nahi
```

## 2. Core rule

> Level (PDH/PDL) tootne ke baad **continuation tabhi** expect karo jab **ADR ka kaafi range bacha ho**.

| Din ka range used | Expectation |
|---|---|
| 0–40% | Full continuation potential |
| 40–70% | Continuation possible, target chhota rakho |
| **70%+** | **Continuation nahi** — consolidation / retrace / reversal |
| 100%+ | Sirf mean-reversion / fade setups |

## 3. Teen filters ek saath (sirf ADR kaafi nahi)

```
1. ADR: range bacha hai?
2. HTF target: open/untapped target bacha hai?
3. Daily structure: level naya hai ya already tested?
-> teeno haan = continuation trade
```

Agar **target bhi toot gaya** aur ADR bhi khatam → continuation "less logical" (author ke shabd).

## 4. Kab sabse strong

- Target **ADR ke andar** ho (realistic distance).
- Sweep + CISD ke saath align ho (skill 03).
- **Session open** ke baad ka pehla expansion ho.

## 5. Practical workflow

```
Pre-market:
  1. ADR value note karo (points/pips)
  2. Aaj ka range so far naapo
  3. Bacha hua = ADR - used  -> ye aaj ka MAX target
Intraday:
  4. Har trade ka TP us "bacha hua range" ke andar rakho
  5. Range 75%+ used -> naye breakout trades band, sirf fade
```

## 6. Invalidation

- News day (NFP/CPI/FOMC) — ADR **override** ho jata hai, is din ADR filter lagao hi nahi.
- Bade gap / weekend open — ADR average distort hota hai.
- 3 din ka average short-term noise de sakta hai; **5–10 din** zyada stable.

## 7. Limitations

- ADR ek **average** hai — koi guarantee nahi ki aaj wahi range banegi.
- Author ne **koi backtest** nahi diya; sirf logic + examples.

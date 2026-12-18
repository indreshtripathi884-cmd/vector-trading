# SKILL 06 — Continuation over Reversal (behavioural fix)

**Category:** Trade selection / psychology
**Kis kaam ka:** Sabse common losing pattern band karta hai: **top/bottom pick karna**.
**Source:** TTrades n452 "Stop Trading Reversals" (99K) · n451 · n454
**Evidence level:** MEDIUM (live example diya, statistical proof nahi)

---

## 1. Problem (author ka apna admission)

```
Reversal dikha -> entry li -> SL hit -> dobara entry -> SL hit
-> "2 loss ho gaye, aaj bas" -> phir price aapki direction me chala gaya
```

Ye **guess** hai. Reversal trade ki win rate structurally kam hoti hai kyunki aap market se pehle decision le rahe ho.

## 2. Fix

> **Reversal ko pehle BANNE do, phir CONTINUATION trade karo.**

## 3. Reversal confirm hone ki 2 conditions

1. **HTF candle closure** support kare (candle 2 ka close sweep ke against).
2. **LTF CISD** ho gaya (origin series ke paar close).

Dono na ho → reversal **claim** nahi, sirf **doubt** hai.

## 4. Continuation entry (jo karna hai)

```
Reversal confirm
  -> price wapas POI me aaye (FVG/swing)
  -> naya PROTECTED SWING bane (ya intra-candle CISD)
  -> EQ cover ho (entry candle ke 50% se better)
  -> entry, SL protected swing ke paar, target 2R
```

## 5. Documented example (n452)

| Entry type | Result |
|---|---|
| Reversal entry (pehle) | **SL hit** |
| Continuation entry (baad me) | **2R–3R** |

Same setup, same direction — sirf **timing** ne farq kiya.

## 6. Kab reversal trade bhi theek hai

- HTF par **major level** (weekly/monthly) ho + sweep + CISD + displacement — teeno.
- Tab bhi **size 50%** — kyunki ye exception hai, rule nahi.
- Time-based exit use karo (skill 04), kyunki reversal me "hold to target" risky hai.

## 7. Invalidation

- Reversal ke baad price ne **naya protected swing nahi banaya** → continuation nahi, skip.
- CISD hua par displacement nahi → weak.
- Aap "miss ho gaya" ke dar se entry le rahe ho → skip (FOMO entry).

## 8. Journal me kya likho

Har reversal attempt ke saath: *kya maine CISD/close confirmation ka wait kiya?* 50 trades ke baad pattern saaf dikhega — zyadatar logon ka **sabse bada loss bucket** yahi hota hai.

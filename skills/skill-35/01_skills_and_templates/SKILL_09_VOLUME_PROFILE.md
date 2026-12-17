# SKILL 09 — Volume Profile Skill (POC / Value Area / HVN-LVN)

**Category:** Level engine (volume-at-price)
**Kis kaam ka:** Bina order-flow data ke bhi institutional levels nikalna. Forex par VP **sabse practical** volume tool hai.
**Source:** Trader Dale n410, n411, n412, n422, n428, n429, n430, n434, n416 · Casper n441 (vacuum) · Audacity n361 (naked POC)
**Evidence level:** MEDIUM-HIGH (rules repeatable; ek verified number: 66% @1:1 n416)

---

## 1. Teen basic cheezein

| Term | Matlab |
|---|---|
| **POC** | Sabse zyada volume wala price = fair price / magnet |
| **Value Area (VAH–VAL)** | 70% volume ka zone |
| **HVN** | Volume ka node/cluster (barrier + magnet) |
| **LVN** | Volume ka khali patla zone (**vacuum** = price tezi se cross karta hai) |

## 2. Profile shapes (aur valid rules)

| Shape | Matlab | Valid kab |
|---|---|---|
| **D** | Balance/rotation | Sabse common (~70% time) |
| **P** | Buyers ne upar accept kiya | Sirf jab close **daily range ke 50% ke upar** |
| **B** | Sellers ne neeche accept kiya | Sirf jab close **50% ke neeche** |
| **Thin** | Aggressive trend | Trend continuation |

## 3. Setup A — POC first touch (beginner-safe)

```
1. Daily POC mark karo
2. Pehla touch par fade (sirf PEHLA touch)
3. SL/TP = average daily range ka 10-20%  (EURUSD ~80 pips -> 8-16 pips)
4. Din me ek hi POC trade
```

## 4. Setup B — POC fail → Vacuum (n441, n411)

- POC **bina reaction** toot jaye = sentiment change.
- Usi level par **reversal entry** (limit pehle se) ya:
- **Vacuum method:** POC fail → price **agli LVN** tak tezi se jata hai → **LVN = target**, POC = invalidation.

## 5. Setup C — Trend continuation (heavy volume zone)

- Trend ke andar **heaviest cluster** ka **beginning** (poora zone nahi) → pullback entry.
- **Spent levels skip** (jahan pehle reaction aa chuka).
- Confirmation optional (first touch par entry lo, zone ke centre par nahi).

## 6. Setup D — Naked POC (n361)

- Pichhle session ka **untested** POC = magnet.
- **HTF trend ki direction me** retest par entry.
- 2–3 ATR proximity; level age ~**1 mahina** tak valid.

## 7. SL/TP ka universal rule (n371 — ek line ka risk model)

> **SL barrier ke far edge ke PAAR. TP pehli barrier ke BEGINNING par.**

Barrier = heavy volume zone / HVN. Barrier fail = trade khatam.

## 8. TradingView setup (n426, n434)

- Fixed Range VP **daily** anchors par (session ke hisaab se).
- "Value Area Volume" 70% default rakho.
- Visible Range VP sirf **structure confirm** ke liye — entry ke liye nahi.
- Multiple VP indicators ek saath = **confusion**, ek chuno.

## 9. Invalidation

- **Trending days par VAH/VAL clean toot jate hain** — pehle **day type** decide karo (rotation vs trend).
- News day par profile ban hi nahi pata.
- Forex volume **tick volume** hai (real volume nahi) — futures/CFD par hi best.

## 10. Limitations

- "Magnetic POC" ka **fill rate / time-to-fill** data koi nahi deta.
- VP settings (ticks per row, VA%) badalne se levels **badal jate hain** — fix rakho (Ticks per Row = 2 is pack me).

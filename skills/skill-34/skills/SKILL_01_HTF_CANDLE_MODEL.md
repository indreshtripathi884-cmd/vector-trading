# SKILL 01 — HTF Candle Model (Candle 2 → Candle 3 → Entry)

**Category:** Entry framework / top-down
**Kis kaam ka:** Ye poore system ki **backbone** hai. Isse decide hota hai ki *aaj trade kis direction me, kis candle me, aur kis level par* lena hai.
**Source:** TTrades (n439, n451, n452, n453, n454, n455, n456) · Harry Sharp (n445) · Jooviers Gems (n438)
**Evidence level:** MEDIUM (rules repeatable, win-rate claim nahi)

---

## 1. Candle ke 3 types (pehchano pehle)

| Type | Pehchan | Kya karo |
|---|---|---|
| **Expansion** | Chhota wick **dono side** + bada body + high/low ke paas close | **Yahi trade karo** |
| **Reversal** | Pichhli candle ka high/low sweep + wapas close | Sirf **candle 2** ke roop me use karo |
| **Consolidation** | Chhota body, dono side lambe wick, overlap | **Skip** — koi setup nahi |

> Expansion candle ka logic: chhota wick = price ne apna time/range low banane me **kharch nahi** kiya → woh range bachi hui hai → expansion hoga.

## 2. Framework ke 3 steps (top-down)

```
Step A: DAILY BIAS
   - previous daily candle + previous 4h candle SAME direction = bias
   - ye bias sirf "kis taraf dekhna hai" batata hai, entry nahi

Step B: INTRADAY REVERSAL (direction)
   - HTF par candle 2 closure (sweep + close)
   - LTF par CISD (neeche skill 02/03)

Step C: ENTRY (candle 3)
   - POI (FVG > swing > CISD level) me continuation
   - entry protected swing par, SL swing ke paar, target 2R
```

## 3. Candle-2 closure — exact definition

- HTF candle (1h ya 4h) ne apni **previous candle ka high/low sweep** kiya.
- Aur usi candle ne **opposite side close** kiya (sweep low → close upar).
- **Us candle ka EQ (50%)** mark karo — candle 3 isi ko respect karti hai.
- Candle 2 **ideally POI par** close ho (FVG/level) — random jagah ka close kamzor.

## 4. Entry timing (yahan sabse zyada paisa bachta hai)

| Rule | Detail |
|---|---|
| **Candle position** | **Candle 3 ke start** me entry — best. Candle 4 valid par kamzor. |
| **Late ho gaye?** | Candle bahut expand kar chuki hai → **agle candle** ka wait karo. |
| **Wick test** | HTF candle ka wick ban chuka hai? **Nahi = entry nahi** (skill 04). |
| **Time-frame combo** | 4h + 15m, ya 1h + 5m. Dono consistent rakho. |
| **Trade frequency** | Din me **1–2** A+ setups. Zyada = overtrading. |

## 5. Parameters (defaults)

```yaml
htf: 1h | 4h
ltf: 5m | 15m
entry: protected_swing_retest
stop: beyond_protected_swing
target: 2R (must be BEFORE the HTF target)
management: -1R | +2R
max_trades_per_day: 2
```

## 6. Invalidation (kab trade NAHI)

- Candle 2 ne sweep kiya par **close wapas range me nahi** hua → breakout, skip.
- Candle 3 ka wick **abhi bana hi nahi** → entry nahi.
- POI **already tapped** ho gaya → woh level spent hai.
- ADR khatam (skill 05) → continuation expect nahi.
- Bias aur candle direction **opposite** → wait, force na karo.

## 7. Honest limitations

- Author ka koi **verified track record** nahi.
- "Candle 3 best" ek **observation** hai, measured statistic nahi.
- Monthly/weekly par ye model noisy hota hai — intraday hi rakho.

## 8. Test karne ka tareeka

EURUSD 1h/5m, 2024–2026: har candle-2 closure par entry simulate karo aur **har step ke drop-off** naapo (kitne candle-2 closures, kitne CISD pass, kitne POI, kitne 2R). Jo filter sabse zyada filter karta hai = asli edge.

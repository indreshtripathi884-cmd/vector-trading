# SKILL 02 — POI Hierarchy (FVG > Swing > CISD level)

**Category:** Level selection
**Kis kaam ka:** "Entry kahan se lunga?" ka **single answer**. Isse random-FVG aur over-trading dono band ho jate hain.
**Source:** TTrades n456 (132K) · n451 · Trader Dale n409, n435 · Solomon King (n265)
**Evidence level:** MEDIUM-HIGH (priority order clear, author ne apne use ka bataya)

---

## 1. Sirf 3 POI — baaki sab noise

| Priority | POI | Kab use karo |
|---|---|---|
| **1** | **Fair Value Gap (FVG)** | Default. Har range me pehle FVG dhoondo. |
| **2** | **Swing high / low** | FVG na ho to. Sweep hone wala swing sabse strong. |
| **3** | **CISD level / Order Block** | Sirf jab **na FVG, na swing** ho. |

> Range hamesha **point of reversal se le kar aaj ki range tak** — poora chart scan na karo.

## 2. Double-POI rule (sabse valuable rule)

Agar **FVG + equal lows** (ya FVG + swing) dono ek hi jagah hain:

- **Dono hit hone do**, phir entry.
- Warna price aapka SL le kar nikal jayega — aur aap dekhoge ki "level kaam kar gaya par main stop out ho gaya".

## 3. Valid FVG ki quality check

| Filter | Rule |
|---|---|
| Size | Bada FVG > chhota (chhota FVG wick se miss ho jata hai) |
| Stacked | 2–3 stacked FVG = strong |
| Fresh | **Pehli baar** tap ho raha ho (spent FVG = dead) |
| Confluence | Volume cluster / VP level / VWAP ke saath ho to best |
| Entry point | FVG ke **beginning** par (poora zone nahi) ya 50% CE |

## 4. IFVG (inverted FVG) — kab valid

- FVG **fail** ho jaye (price usko close se paar kar de) → wahi zone ab **ulta** kaam karta hai.
- **Condition:** us direction me **koi bhi fresh FVG na bache** — warna IFVG trade skip.
- Confirmation: IFVG ke paar **CISD close** chahiye.

## 5. Process (mechanical)

```
1. Protected swing / point of reversal mark karo
2. Us se aaj ki range tak POI scan karo
3. priority: FVG? -> swing? -> CISD level?
4. multiple POI hain? -> sabse strong lo, aur "dono hit" wala case check karo
5. price POI tak aaye -> candle closure / CISD -> entry
```

## 6. Invalidation

- POI pehle tap ho chuka (mitigated) → skip.
- POI range ke bahar hai (purana level) → skip.
- FVG bana hi nahi to CISD level ka retest — par ye **weakest** entry hai, size chhota rakho.
- Guess na karo ki "kaunsa FVG chalega" — price ko batane do.

## 7. Limitations

- FVG definition different sources me different (ICT-style 3-candle vs "any gap") — is pack me **3-candle imbalance** maana gaya hai.
- Priority order author ki **opinion** hai; backtest se verify karna baaki hai.

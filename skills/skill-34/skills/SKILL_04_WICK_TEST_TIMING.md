# SKILL 04 — Wick Test (Entry Timing ka Gatekeeper)

**Category:** Timing filter
**Kis kaam ka:** "Jaldi entry" ki poori problem solve karta hai. Ek binary question se.
**Source:** TTrades n454 "Let The Wick Form, Trade The Body" (114K) · n455 (time-based exit)
**Evidence level:** MEDIUM (mechanism strong, numbers nahi)

---

## 1. Core idea

> Jab tak HTF candle ka **wick ban nahi jata**, entry lena = **aap khud us wick ki liquidity** ban jaate ho.

- Wick banna = price ne apna **extreme** bana liya aur opposite move shuru kar diya.
- Wick se pehle entry = aapka SL bilkul usi jagah hota hai jahan market ko fuel chahiye.

## 2. Har candle ke baad ek sawaal

```
"Kya is HTF candle ka wick ban gaya?"
   Haan  -> entry dhoondo
   Nahi  -> wait (aur candle ka expansion continue hoga)
   "Pata nahi" -> Nahi maano
```

## 3. Protected swing ki exact definition

> Price ek important level (high/low/FVG) tak pahunche, aur **us level ko banane wale candle-series ke paar close** kare — woh swing **protected** ban jata hai.

Iske baad:
- SL us protected swing ke **paar**
- Entry swing ke **retest** par ya naye intra-candle CISD par

## 4. Expansion candle + time-based exit (n455)

Agar candle **expansion** lagti hai (chhota wick, wick jaldi bana, time bacha):

| Exit option | Kab |
|---|---|
| **Fixed 2R** | Jab target candle ke andar nahi / trend weak |
| **Candle close** (time-based) | Jab expansion clear + trending market |

- Documented example: **2R ki jagah 3.78R** (1m entry, 15m candle close tak hold).
- Risk: 2R hit hone ke baad reversal aa sakta hai — range/choppy market me ye na karo.

## 5. Practical checklist (print kar lo)

```
[ ] HTF candle ka wick ban gaya?
[ ] Candle open ke paas entry mil rahi hai? (late nahi)
[ ] Candle me time/range bacha hai?
[ ] Protected swing exist karta hai?
[ ] 2R se pehle koi HTF barrier nahi?
-> sab tick = entry. ek bhi cross = wait.
```

## 6. Invalidation

- Candle ne **wick bana diya par body close nahi hui** → abhi confirm nahi, agle candle tak wait.
- Price equal highs/lows bana raha ho → wick confirm mat karo, ye liquidity build hai.
- Agar poori candle ke baad bhi wick "nahi" ho → **trade chhod do, kal dekho** (ye bhi valid decision hai).

## 7. Limitations

- Is rule se **kai acchi trades chhoot jati hain** (author khud maanta hai).
- "Wick ban gaya" ki ek-line definition par **reversal candles** me ambiguity hai — tab wick ka **close confirm** maango.

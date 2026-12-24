# SKILL 03 — Liquidity Sweep Classifier (sweep vs grab vs stop-hunt vs breakout)

**Category:** Structure / liquidity
**Kis kaam ka:** Chart par "sweep jaisa" dikhne wale move ka **sahi label** lagana. Ye ek distinction poore liquidity module ka leak band karti hai.
**Source:** Smart Risk WNkFCv0CJvI (1.1M ch) · JeaFx n448 (1.4M views) · Trader Tips n449 (561K) · TTrades n454, n456 · Trader Dale n420 · Solomon King n265
**Evidence level:** HIGH (mechanism clear, multiple independent sources)

---

## 1. Chaar alag cheezein — ek jaisi dikhti hain

| Pattern | Definition | Kya expect karo |
|---|---|---|
| **Liquidity grab** | Obvious **internal** level ke thoda paar, shallow move, turant reaction | Chhota reaction; major reversal **nahi** |
| **Stop hunt** | Equal highs/lows ke upar/below stop-cluster trigger, phir **usi direction** me continue | Continuation (trap mat bano) |
| **Liquidity sweep** | **External/key** level liya, **range me wapas close**, opposite side ka liquidity target | Reversal/expansion possible |
| **Genuine breakout** | Level ke **paar accept** (close + hold + retest hold) | Continuation — fade **nahi** |

## 2. Valid sweep ke 3 filter (teeno chahiye)

```
1. EXTERNAL level — PDH/PDL, session high/low, week high/low,
   equal highs/lows cluster, Asian range
   (internal swing = grab, sweep nahi)

2. TIME window — London open ya NY open (04:00-09:00 / 09:30 EST)
   Random time ka sweep = weak

3. DISPLACEMENT — tez, badi opposite candles (slow drift = nahi)
```

## 3. CISD — mechanical confirmation (sabse important)

> **CISD (Change In State of Delivery)** = price ne **sweep leg ko banane wali candle-series ke origin ke paar close** kiya.

- **Bearish sweep (buy-side liya):** jis bullish candle-series ne high banaya, uske **body ke pehle candle ke neeche close**.
- **Bullish sweep (sell-side liya):** jis bearish series ne low banaya, uske **origin ke upar close**.
- Sirf **wick** se CISD nahi hota — **close** chahiye.

## 4. Poora decision tree (10 steps)

```
1. Level external hai?                        nahi -> skip
2. Sweep hua ya accept?                       accept -> breakout logic
3. Wapas range me close?                      nahi -> skip
4. Time window hai?                           nahi -> confidence -1
5. Displacement aaya?                         nahi -> skip
6. CISD close hua?                            nahi -> wait
7. POI: FVG > swing > CISD level              koi nahi -> skip
8. Inducement check: koi chhupa swing/fake liquidity bacha?
9. Entry + SL protected swing ke paar
10. Target: opposite side liquidity / 2R
```

## 5. Trader Dale ka 4-step CISD model (n362 — is pack ka cleanest rule-set)

1. **Sweep** easily visible highs/lows (multiple levels = better)
2. **CISD** mark (jahan se manipulation leg shuru hui)
3. **Displacement FVG** us direction me
4. **FVG ko inverse + CISD ke paar close** → entry CISD retest par
   - SL: CISD leg ke **50% ke paar**
   - Target: **2R minimum, 2.7R** agar aage liquidity
   - TF: **15m**, timing **open ke 60–90 min**, din me **1** setup
   - **4 me se ek bhi missing = no trade**

## 6. Invalidation

- Sweep **internal** swing ka tha → grab, skip.
- Neeche FVG bacha hua hai (sweep ke saath) → **dono hit hone do** (skill 02).
- Sweep ke baad price **sideways drift** → koi displacement nahi → skip.
- Sweep + turant opposite session-level break = breakout, fade mat karo.

## 7. Limitations

- "External vs internal" interpretation-based hai — mechanical nahi. Isliye rule likho: *PDH/PDL, session H/L, week H/L hi external*.
- Forex me "liquidity" ka koi direct data nahi (decentralized) — ye **price behaviour** ka proxy hai.

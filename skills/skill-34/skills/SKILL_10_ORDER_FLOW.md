# SKILL 10 — Order Flow Skill (Absorption / Delta / Failed Auction)

**Category:** Execution confirmation (bid/ask data)
**Kis kaam ka:** Reversal ko **confirm** karna, guess karna nahi. Par forex par limitation samajhna zaroori hai.
**Source:** Trader Dale n406 (cumulative delta), n417 (limit orders), n418 (absorption), n419 (failed auction), n427 (platforms), n431, n435, n409, n396
**Evidence level:** MEDIUM-HIGH (mechanism quantified: imbalance 3x, absorption definition)

---

## 1. 6 concrete signals

| Signal | Definition | Kya batata hai |
|---|---|---|
| **Absorption** | Bid aur ask dono par unusually heavy volume, par price **nahi chalta** | Reversal sabse reliable |
| **Imbalance (diagonal 3x)** | Ek side ka volume doosri side se 3x (16 vs 50, 33 vs 141) | Aggression |
| **Stacked imbalances** | 2–3 lagataar same side | Trapped traders (price fail hone par) |
| **Cumulative delta divergence** | Price naya high, delta nahi | Trap |
| **Failed auction** | Ek side ka auction **poora na ho** (unfinished business) | Price wapas aa kar complete karta hai |
| **Big print / limit orders** | S/R par single large order (100–600 contracts) | Institutional level |

## 2. Golden rule

> Order flow signal **sirf** strong S/R / VP zone ke andar matter karta hai. Chart par kahin bhi dikhe = **noise**.

## 3. Trade recipe (absorption reversal)

```
1. Price strong level (PDH/PDL, VP HVN, daily POC) par aaye
2. Bid+ask dono par heavy volume, price hold
3. Delta opposite side aa jaye (absorption confirm)
4. Entry: level se thoda andar (limit)
5. SL: level ke paar (barrier ke far edge)
6. TP: opposite HVN / value area ka doosra side
```

## 4. Filters

- **Minimum trade size filter: 30–35 lots (EURUSD)** — noise khatam.
- Session: London/NY only (Asia me order flow patla).
- News ke 15 min pehle/baad skip.

## 5. Platforms (n427)

| Platform | Note |
|---|---|
| NinjaTrader | Best for futures footprint |
| Sierra Chart | Sabse detailed, steep learning |
| ATAS | Order flow-focused, forex/CFD data |
| Quantower | Good balance |

## 6. Forex ka honest limitation (sabse important)

- **Futures centralized** hain → same data sabko.
- **Forex decentralized** → footprint **bharosemand nahi** (kisi ek broker ka data poora market nahi).
- **Workaround:** forex par order flow ki jagah **HVN/LVN + volume cluster** (VP) use karo, ya **currency futures (6E, 6B)** trade karo.

## 7. Invalidation

- Range/consolidation me order flow signals = noise.
- Ek hi level par baar baar absorption dikhe par price na chale → level toot jayega (absorption fail).
- Bina **size filter** ke footprint padhna = random.

## 8. Limitations

- Retail platforms ka delta **broker-specific** hai.
- Claim "top 6% prop traders sirf ek market trade karte hain" (n396) — interesting par unverified.

# SKILL 11 — Session & Time Models (London Breakout · NY 9:30)

**Category:** Time-based setup
**Kis kaam ka:** Din me sirf 1–2 windows par focus — baaki time **wait**. Ye overtrading ka sabse simple fix hai.
**Source:** Jooviers Gems n438 (London breakout, 147K) · Casper n447 (9:30 1-min, 273K) · Trader Dale n362 (open ke 60–90 min) · Smart Risk (session sweeps)
**Evidence level:** MEDIUM (rules concrete; samples chhote)

---

## 1. London Breakout (n438) — 30 min/day

| Parameter | Value |
|---|---|
| **Range window** | 04:00 – 09:00 EST (London build-up) |
| **Entry window** | 09:30 – 11:00 EST |
| **TF** | 5-minute |
| **RR** | **2:1** |
| **Trades/din** | **1** |
| **Setup** | 04:00–09:00 ka high/low range mark → 09:30 ke baad break + close outside → entry |

**Rules:**
- Range ke **andar** trade nahi.
- Break hua par close wapas andar → **skip** (fakeout).
- Din me ek hi trade — SL hit = din khatam. Target hit = din khatam.
- News day (NFP/CPI) → skip.

## 2. NY 9:30 — 1-minute scalping (n447)

| Parameter | Value |
|---|---|
| **Range** | 09:30 EST ke pehle 5-min candle ka high/low |
| **Entry** | 1-minute FVG + bounce rule |
| **WR (claimed)** | **66% (10/15 trades, 1 mahina)** |
| **DD (claimed)** | $2,100 |
| **Bounce rule** | 3:1 (move ke against wala bounce chhota hona chahiye) |

**Rules:**
- Sirf **pehle 60–90 min** me.
- 5-min range ke bahar close = direction.
- 1m FVG par entry, SL range ke doosri side, TP 2R ya range ka opposite end.

## 3. Session sweep windows (Smart Risk)

- **London open:** Asia high/low sweep → London high/low target.
- **NY open:** London high/low sweep → opposite side.
- Sequence yaad rakho: **Asia range → London sweep → NY move**.

## 4. Ready-to-use time table (IST)

| Event | EST | IST |
|---|---|---|
| London build-up range shuru | 04:00 | **14:30** |
| London open entry window | 09:30–11:00 | **20:00–21:30** |
| NY open (9:30) | 09:30 | **20:00** |
| NY first hour khatam | 10:30 | **21:00** |
| Session close | 17:00 | **03:30** |

> Dhyan: ye **US daylight saving** ke hisaab se hai — Nov–Mar me 1 ghanta adjust karo.

## 5. Invalidation

- Bank holiday / half-day → range meaningless.
- News release window → model fail.
- **Summer/low volatility** me breakout fakeouts badh jate hain.
- Agar 09:30 ke baad range hi na bane (price pehle hi nikal gaya) → skip.

## 6. Limitations

- n447 ka sample **15 trades** — statistically kuch prove nahi karta.
- London breakout ka **koi backtest** nahi diya gaya.
- Broker server time vs EST ka farq — chart ko EST par set karo.

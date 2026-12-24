# SKILL 12 — VWAP & Anchored VWAP

**Category:** Trend/pullback level engine
**Kis kaam ka:** Intraday ka "fair price" aur institutional average. Slope + acceptance se trend filter ban jata hai.
**Source:** Trader Drysdale n442 (VWAP masterclass, 7.6K) · Trader Dale n407, n413, n423 · n400-series (VWAP slope filter 60%)
**Evidence level:** MEDIUM-HIGH (round 3 ka verified: VWAP slope filter 60%)

---

## 1. VWAP ka matlab (short)

- VWAP = volume-weighted average price (session reset ke saath).
- Price VWAP ke **upar** = buyers ka control; **neeche** = sellers.
- **Role flip** follow karo: support toota → resistance ban jata hai.

## 2. Kitna develop hone dena chahiye (n413)

| VWAP type | Bharosa kab |
|---|---|
| **Daily** | **5 ghante** baad |
| **Weekly** | **2 din** baad |
| **Monthly** | **10 din** baad |
| **Yearly** | **2 mahine** baad |

> Reset hote hi levels **unreliable** hote hain — isliye subah 9:35 par daily VWAP trade nahi.

## 3. Anchor recipes (3)

1. **Sabse prominent swing point** ki candle (highest high/lowest low).
2. **Rotation ki last candle = trend ki pehli candle**.
3. **Week ka start**.

## 4. Teen setups (n413, n407)

| Setup | Entry | Confirmation |
|---|---|---|
| **Trend pullback** | VWAP retest, trend direction me | Candle close + VWAP **slope** same direction |
| **Slope filter** | VWAP slope + 20 EMA slope align | **60% WR** (round-3 verified best combo) |
| **VWAP + VP combo** (n423) | VWAP aur HVN same price par | Sabse clean S/R |

## 5. Execution template

```yaml
setup: vwap_pullback
filter_1: vwap_slope matches direction  (entry se kam se kam 3 candles pehle)
filter_2: session_vwap developed > 5h
entry: first retest of VWAP after expansion
stop: beyond VWAP + 3-5 pips buffer (ya structure swing)
target: 2R | previous HVN
skip_if: rotation / range day
```

## 6. Invalidation

- **Rotation day** me VWAP setups skip (price VWAP ko cross karta rehta hai).
- VWAP par 3+ touches → level weak ho jata hai.
- News spike se VWAP distort.

## 7. Limitations

- VWAP **tick volume** based hai forex par — quality broker-dependent.
- Anchored VWAP me anchor chunna **subjective** hai → rule likho, feeling nahi.
- Verified 60% ka number **ek study** ka hai, guarantee nahi.

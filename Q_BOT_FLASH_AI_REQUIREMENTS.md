# Q Bot me kya chahiye — Flash Signal aur AI Signal

> Ye file aapke bataye hue points se banegi. Abhi maine Qpoxy.buzz ka current structure dekh ke ek draft banaya hai taaki aapko sirf tick/edit karna pade. Aap point-wise bata doge to main isi file ko final kar dunga.

_Last updated: 2026-12-15 | Branch: arena/00fc4f5d-vector-trading_

---

## 1. Q Bot — Overall Vision (aap confirm karo)

- Q Bot = Forex terminal jo **Live OTC market** dikhaye + **AI se signal de** + **user ko samjhaye kyun signal diya**.
- No auto-trade, sirf signal + expiry check. Paper-only.
- 12 pairs active chahiye: `EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, EUR/GBP, GBP/JPY, CHF/JPY, EUR/CAD, GBP/CHF, GBP/NZD, NZD/USD`
- Languages: Hindi + English mix UI theek hai?

---

## 2. Flash Signal — Aap kya chahte ho?

### Current Qpoxy.buzz me Flash Signal aise hai:
- Trend + Momentum + 19/20 pattern match = Flash trigger
- 95% agreement, 1-30 min duration auto-select
- Top-right `Flash Signal` box, `Scanning → Up/Down`, expiry timer

### Aap batao — Flash Signal me kya chahiye? (Example points)

- [ ] **Trigger condition:** Kya 19/20 hi rakhu ya 20/20 kar du? 95% se upar/neeche?
- [ ] **Duration:** 1-5 min hi chahiye ya 1-30 min theek hai?
- [ ] **Pairs:** Kya Flash sirf EUR/USD, GBP/USD, USD/JPY pe chale ya 12 pairs pe?
- [ ] **Frequency:** Kitne Flash per hour max? Abhi no fixed schedule hai — kya limit lagau (e.g. max 6/hour)?
- [ ] **UI:** Flash aate hi popup + sound + vibration chahiye?
- [ ] **Expiry result:** Win/Loss/Flat ke baad kya dikhau — next Flash auto ya user manually start kare?
- [ ] **History:** Flash ke last 10 predictions alag section me chahiye ya History me mix?
- [ ] **Accuracy logic:** 95% pattern agreement ko win probability mat dikhau — sirf match% dikhau, theek?

> **Aap yahan apne points likh do — Example:**
> - Flash sirf trend strong ho tabhi aaye
> - 40sec-5min wala logic Flash me lagana hai (aapka 40s-5m research)
> - ...

---

## 3. AI Signal — Aap kya chahte ho?

### Current Qpoxy.buzz me AI Signal aise hai:
- Phase 1+2: SMC (Smart Money Concept) + Intraday Risk Gate
- Bias: BULL/BEAR/NEUTRAL, Confluence score 0-100, Setup Quality A/B/C, R:R
- API: `GET /api/ai/predict?symbol=EUR/USD` → `{ai_action: TRADE/WAIT/NO_TRADE, gate: {verdict: PASS/BLOCK}}`
- Fallback: 12 fails ke baad Local Pattern AI (320 candles, 60/65/70% auto)

### Aap batao — AI Signal me kya chahiye?

- [ ] **Model:** SMC hi rakhu ya aapka `40s-5m same candle` wala logic AI Signal me add karu?
- [ ] **Bias strength:** Sirf BULL/BEAR ya confidence % bhi chahiye (e.g. 78% BULL)?
- [ ] **Action types:** TRADE / WAIT / NO_TRADE theek hai ya sirf BUY/SELL dikhau?
- [ ] **Gate details:** User ko PASS/BLOCK ke reasons dikhau ya sirf simple green/red?
- [ ] **Timeframe:** AI kis timeframe pe soche — 1m, 5m, 15m ya multi-timeframe?
- [ ] **Candle count:** 500 candles kaafi hai ya 2-3 din (3000 candles) ka buffer chahiye?
- [ ] **Scan button:** `Scan 7-Day Patterns` wala exact formation scan AI Signal me rahe ya hata du?
- [ ] **Auto vs Manual:** AI auto har 30 sec check kare ya user `Get Signal` dabaye tabhi?
- [ ] **Explainability:** `Why this signal?` me HTF bias, Daily POI, 4H inducement stages dikhau?

> **Aap yahan apne points likh do — Example:**
> - AI sirf 100% wali candles pe signal de (2025 wala 2145 types)
> - Har signal ke saath `Why?` me body/wick logic dikhe
> - ...

---

## 4. Dono me Common — Aap kya chahte ho?

- [ ] Live market ke saath sync: Signal entry price = live candle close?
- [ ] Expiry check kaise ho — close vs entry close? Spread/slippage add karu?
- [ ] Notifications: Browser push + Telegram?
- [ ] Sound/vibration pattern alag ho Flash vs AI ke liye?
- [ ] History me dono alag-alag filter ho (Flash / AI)?

---

## 5. Aapke liye Khali Jagah — Yahan direct likh do

### Flash Signal me mujhe ye chahiye:
```
1.
2.
3.
```

### AI Signal me mujhe ye chahiye:
```
1.
2.
3.
```

### Extra note Q Bot ke liye:
```
...
```

---

### Next Step
Aap is file me upar ke `[ ]` ko `[x]` karke aur khali jagah bhar ke wapas bhej do. Main turant isi branch me code update kar dunga — bina kisi aur cheez ko pause kiye.

_File path in workspace: `Q_BOT_FLASH_AI_REQUIREMENTS.md`_

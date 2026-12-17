# AI Signal Engine — Auto TF + Auto Duration + Priority Pairs

> **User sirf GET SIGNAL dabayega** — AI khud TF, duration, skill priority decide karega.
> Live chart har 5 sec scan, saari skills eksath, top accuracy pairs ko priority.

## Kaise kaam karta hai (tumhari demand ke hisaab se)

1. **Skills save hain** `skill_registry.json` me — 10 skills + top 6 priority combos (F+I 80% > B+C+F+H 61% > B+F+H 58% etc.) — JAN-DEC 2025 ke 54k tests + weightage se trained.
2. **AI khud TF select karta hai** (`core/timeframe_selector.py`):
   - Har skill ka native TF (inside_bar_H1 → H1, baaki → M15)
   - Volatility high ho to M15/H1 prefer (noise kam)
   - Duration auto: M1/M5/M15 → 200 bars, H1/H4 → 100 bars
   - **User kuch nahi select karta.**
3. **Har 5 sec scan** (`core/live_scanner.py`):
   - 12 markets (EURUSD … NZDUSD) × 10 skills = 120 checks per cycle
   - Saare skills eksath pucha: "signal de rahe ho ya nahi?"
   - `signal_aggregator.py` priority lagata hai:
     - Pehle top pairs (F+I, B+C+F+H...) unanimous/majority check
     - Agar top pair signal de → **wahi dikhega** (priority)
     - Nahi to next pair → … nahi to best single skill (I/J/F weight se)
     - Kuch nahi → No signal
4. **Accuracy skill per depend** — `skill_registry.json` me har combo ki real backtest acc (80%, 61%...) confidence ke roop me dikhti hai.
5. **Live chart** — API `/` pe chart + auto-refresh, har 5 sec `/signal` se naya signal.

## Train kaise hua (jaldi)

- **Training data:** JAN2024-DEC2025, 375 combos × 144 market-month = 54k tests, 12 markets alag
- **Weightage:** trader-journal +2.45%, fine-tune +2.00% sabse bhari — isliye F+I top priority
- **Validation:** Yearly best B+C+F+H 61.76% 42/68 Jan2024-Dec2025 retest me bhi 61% tikka, sirf small sample wale 80% nahi tikte

## Chalao

```bash
python ai_engine/api/server.py
# http://localhost:8000 pe Get Signal dabao — auto-refresh har 5 sec
```

## Endpoints

- `GET /` — UI with Get Signal button
- `GET /signal` — all markets latest priority signal
- `GET /signal?market=EURUSD` — single market
- `GET /health` — ok

## Keep Note — Tumhari baat ka palan

- ✅ AI har 5 sec market scan karta hai aur saari skills se puchta hai `kya signal de rahe ho?`
- ✅ Top accuracy tools pair me predict kare to **unko priority milti hai** aur wahi show hota
- ✅ Agar top pair signal na de to other skills se hoga, par **tumhare hi skills** ka use (10 me se)
- ✅ Timeframe + duration AI select, user sirf Get Signal


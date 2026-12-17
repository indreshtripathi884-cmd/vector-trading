# Improvements Jo Abhi Option Me Nahi Hai — TODO List

> Bug audit ke baad ye rahi **asli kami** jo user ko chahiye par abhi button hi nahi hai

## 🔴 Must Have (Paisa bachayega)

| # | Option nahi hai | Kyu zaroori | Kya banta |
|---|---|---|---|
| 1 | **Risk / Lot Size / SL-TP setting** | Abhi signal UP/DOWN deta, par kitna lot? User ko pata hi nahi risk | Settings panel: Balance → Auto lot (1% risk), SL = HTF level, TP = 2R, manual override |
| 2 | **Confidence Threshold Slider** | Abhi 45% wala bhi dikhega, user ko spam lage | Slider: Only show ≥60% → kam signal par quality zyada |
| 3 | **Market Multi-Select** | Sirf All ya 1 market, 3-4 fav nahi | Checkbox: EURUSD+GBPUSD+Gold only, baaki ignore → scan fast |
| 4 | **Signal Expiry Timer** | Purana signal pe trade kar lega | Card pe countdown: Valid 14:02 tak → 2 min baad grey "Expired — ignore" |
| 5 | **News Filter ON/OFF** | Red folder pe signal aaya to crash jaisa loss | Auto pause 15 min before NFP/CPI + badge "News — signal blocked" |
| 6 | **Backtest Replay** | User trust nahi karega bina dekhe | Button: "Replay Jan 2025" → har 5 sec purana signal kaise aata, accuracy live dekhe |

## 🟡 UX Jo Abhi Nahi Hai

| # | Option nahi hai | Fix |
|---|---|---|
| 7 | **Auto-trade vs Manual toggle** | Switch: Manual (sirf show) / Auto (MT5 API se order) — abhi manual hi hai |
| 8 | **Notification** | Telegram / Email / Browser Push — abhi sirf sound, phone band pe miss |
| 9 | **Why this signal? Explain** | User soche black box | Card expand: "F+I unanimous UP kyunki fine-tune RSI 45 + journal BOS break, TF M15, HTF H1 up" |
| 10 | **Chart overlay** | Signal bina chart ke adha | TradingView widget + entry/SL/TP line draw |
| 11 | **Dark/Light + Hindi/English** | Abhi dark hi | Toggle |
| 12 | **Onboarding Tour** | Pehli baar user confuse | 3-step tour: GET SIGNAL → 5 sec → priority explain |

## 🔵 Analytics / AI Jo Nahi Hai

| # | Option nahi hai | Fix |
|---|---|---|
| 13 | **Skill Leaderboard** | Kaunsi skill kis market me top? Abhi pata nahi | Dashboard: EURUSD pe B+C+F+H 61%, GBPUSD pe I 51% — table |
| 14 | **Equity / PnL Track** | Signal sahi ya galat ka hisaab nahi | Auto PnL: signal ke baad 2R hit hua ya SL? Daily +5R / -3R graph |
| 15 | **Feedback Loop — User bole galat tha** | AI sikh nahi payega | Thumbs Down → weight kam, next time priority gire |
| 16 | **Drawdown Pause** | Lagatar 5 loss pe bhi signal deta rahega | Auto pause after -6% day + "Cool down 1 hour" |
| 17 | **Spread/Commission include** | Backtest me spread nahi to fake 80% | Settings: Spread 0.6 pip, commission $7 → confidence -2% adjust |
| 18 | **Multi-TF confirm badge** | Sirf 1 TF dikhe | Badge: M15 UP + H1 UP ✅ / H1 DOWN ⚠️ conflict |

## 🟣 System Options Nahi Hai

| # | Option nahi hai | Fix |
|---|---|---|
| 19 | **Login / API Key** | Koi bhi link khol ke signal dekh le | Supabase Auth + row-level |
| 20 | **Position Size Calculator** | Lot kaise nikle? | Input: $100 risk, 20 pip SL → 0.05 lot auto |
| 21 | **Trade Journal Export** | History sirf screen pe | CSV/PDF export + Drive sync |
| 22 | **Mobile PWA Install** | Phone pe app jaisa nahi | Add to Home Screen + offline cache |
| 23 | **Demo vs Live Mode** | Real money dar | Toggle: Demo (paper) / Live (MT5) badge alag |
| 24 | **API Rate Limit setting** | Abhi 5 sec fixed | User choose: 5s / 15s / 1 min (battery bachao) |
| 25 | **Two-factor / Broker connect** | MT5 connect ka option hi nahi | Settings → MT5 ID + Master password + Test Connection |

## 📋 Next Sprint (Top 5 banao pehle)

1. Risk + Lot + Confidence slider + Expiry timer
2. Market multi-select + News filter
3. Why this signal + Chart overlay
4. Skill Leaderboard + PnL graph
5. Telegram Push + Feedback thumbs

Har ek ka UI mock + API + DB column ready karna hai. Bol kaunsa pehle banau?

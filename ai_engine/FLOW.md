# Fixed Flow — User Click ke baad kya hota hai (Har 5 sec)

## 1. User Action — Sirf ek click
- User aata hai `http://0.0.0.0:8000/` pe
- **Market select optional** (All ya EURUSD etc.)
- **GET SIGNAL** dabata hai — bas, aur kuch select nahi karna (TF, duration AI khud)

## 2. Click ke baad — Fixed 5-sec Loop Start
```
[GET SIGNAL] → Scanning ON → Har 5 sec naya scan
  ↓
Countdown bar: "Next scan in 5...4...3...2...1"
  ↓
AI har market pe saare 10 skills se puchta: "signal hai?"
  → Top pairs (F+I 80% > B+C+F+H 61% > B+F+H 58% ...) pehle check
  → Agar top pair UP/DOWN unanimous/majority de → wahi FINAL SIGNAL
  → Nahi to next pair → ... → nahi to best single skill (I/F weight se)
```

## 3. Agar Signal Mila — Kya hota hai?
- **Card dikhta hai:** `EURUSD UP @ 14:31:05 — Source: fine-tune + trader-journal (unanimous) — Confidence 80.0%`
- **Details:** timeframe (AI ne M15/H1 jo choose kiya), mode, priority, expiry (TF ke hisaab se 15-60 min valid)
- **Sound + badge:** UP = green pulse, DOWN = red pulse, history me save
- **Action buttons:** `Copy Signal` | `View Chart` | `Dismiss`
- **History:** neeche stack hota hai, har signal timestamp ke saath

## 4. Agar Signal NA Mila — Kya hota hai?
- Card: `Scanning... No signal — Next scan in 4 sec`
- AI chup nahi — wo continue scan karta hai, user ko pata chalta hai system alive hai
- No spam — sirf jab signal mile tabhi naya card

## 5. Kaise Kaam Karta hai Signal (andar)
1. **TF auto:** skill-34 → M15, inside_bar_H1 → H1, volatility high → H1 prefer
2. **Duration auto:** M15 → 200 bars, H1 → 100 bars (signal_aggregator me)
3. **Priority:** `skill_registry.json` me trained priority (F+I pehle, E/A last) — 54k tests + weightage se
4. **Accuracy = Confidence:** 61% → 61% confidence dikhega, user ko pata skill pe depend

## 6. UI — Achchi banayi
- **Top bar:** Status dot (green: Scanning / grey: Idle / yellow: Signal found)
- **Controls:** [GET SIGNAL] = Start, [CANCEL / STOP] = band karo
- **Market filter:** All ya single
- **Countdown:** 5-sec circular progress
- **Signal cards:** UP/DOWN color, confidence bar, source, timeframe badge
- **History & Sound:** toggle, clear history
- **Mobile friendly:** dark theme, bade button

## 7. Can User Cancel? — Haan
- **CANCEL button** har time dikhta hai jab scanning ON ho
- Click → `Scanning OFF` → interval stop, timer stop, status grey
- Dobara GET SIGNAL → fir se start
- **Keyboard:** ESC = Cancel
- **API:** `GET /stop` bhi kaam karta

## 8. Edge Cases
- No data / market closed → `Market closed` badge
- Multiple markets signal → sab cards dikhenge, top priority upar
- Network fail → retry 3 times, fir `Offline` status


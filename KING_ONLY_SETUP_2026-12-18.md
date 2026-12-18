# KING ONLY Setup — Bina New Deployment Ke (2026-12-18)

User: "meri Ai worst signal ni use kregi, voh king signal use kregi bss to tu setup kr usey, bina new deployment ke,, aur ai ko jabtak signal ni Milega tb tk search krti regi"

## ✅ Kya kiya

**1. AI_SKILL_PAIR_MAP.json → KING ONLY**
- Version: `2026-12-18T15:30Z-king-only`
- `mode: king_only`, `worst_enabled: false`, `routing.strategy: king_only`
- 12 pairs ke king combos lock (EUR/USD F+I 80%, GBP/USD B+C+F+H, USD/JPY B+F+H, AUD/USD F+G+H+J, USD/CAD D+F+H+J, EUR/GBP A+F+H, GBP/JPY A+D+J, CHF/JPY A+G+J, EUR/CAD A+B+D, GBP/CHF A+D, GBP/NZD A+E+F+G 72%, NZD/USD A+F+I)
- worst abhi bhi JSON me audit ke liye hai par `disabled: true` — AI kabhi use nahi karega

**2. Backend — worst kabhi call nahi hoga**
- `backend/prediction_engine.py`: naya `predict_with_king_only()` — sirf king skills evaluate, worst ignore
- `predict_with_king_worst()` legacy wrapper ab worst ko skip karta hai agar `disabled:true` ho
- `backend/api/market.py`: `/predict` ab sirf `cfg.get("king")` check karta hai, `predict_with_king_only()` call karta hai. Agar king signal nahi bana → 404 "No valid KING signal — AI keeps searching (worst disabled)" — worst fallback hata diya
- `backend/app.py`: `/ai-signal-config` GET/POST same, docstring update — KING ONLY mode

**3. Frontend — jab tak signal na mile tab tak search**
- `index.html` + `web/index.html` `generate()`:
  - `scanMs` timeout hata diya (pehle 120s pe `missed=true` hota tha, ab nahi)
  - `worstMin` logic hata diya, sirf `kingMin` use
  - `if(result.conf < job.required){ setTimeout(check,900); return; }` → infinite loop, kabhi `missed` nahi
  - Ticket creation me `combo: pairKing.combo` only, `skills: pairKing.skills`
  - Phases: `Cross-checking Worst skill…` → `Confirming King consensus…` / `Finalizing King signal…`
  - Progress: `t/2:00` → `t · KING ONLY — searching` (no 120s cap)
  - Heading `there's no accurate signal right now` → `Searching King signal — continuous (worst disabled)`
  - LOCK comment update: `KING ONLY 2026-12-18 — worst DISABLED, continuous search until king signal found`

## 🔄 Bina New Deployment Ke Kaise Badle (Vercel deploy NOT needed)

Frontend har load pe `fetch('/api/backend?path=ai-signal-config', {cache:'no-store'})` karta hai → Railway `DATA_DIR/AI_SKILL_PAIR_MAP.json` se live read. `.vercelignore` me `data/*` exclude hai, sirf `AI_SKILL_PAIR_MAP.json` whitelist hai, isliye Vercel deploy chota (~200KB).

**Option A — Railway volume pe direct edit (recommended):**
Railway dashboard → `vektor-prediction-api-production` → Volumes → `DATA_DIR` → `AI_SKILL_PAIR_MAP.json` → is repo ke `data/AI_SKILL_PAIR_MAP.json` ka content paste → Save. Next page reload pe qpoxy.buzz naya king config use karega.

**Option B — POST API (bina dashboard):**
```bash
# ADMIN_TOKEN Railway env me set hona chahiye
curl -X POST https://vektor-prediction-api-production.up.railway.app/admin/ai-signal-config \
  -H "Content-Type: application/json" \
  -H "x-admin-token: $ADMIN_TOKEN" \
  -d @data/AI_SKILL_PAIR_MAP.json

# Verify
curl -s https://qpoxy.buzz/api/backend?path=ai-signal-config | grep -o '"version":"[^"]*"'
# → "version":"2026-12-18T15:30Z-king-only"
# Verify Vercel proxy
curl -s https://q-trading-bot.vercel.app/api/ai-signal-config | grep -o '"mode":"[^"]*"'
```

Skill change karna ho (e.g. EUR/USD ko unanimous karna):
```json
"EUR/USD": { "king": { "combo":"F+I", "skills":["fine-tune","trader-journal"], "method":"unanimous", "min_conf":70 } }
```
bas yahi field change karke same POST karo — no `vercel deploy`.

**Option C — Local test:**
```bash
python3 -m json.tool data/AI_SKILL_PAIR_MAP.json
python3 -c "import sys; sys.path.insert(0,'backend'); import prediction_engine; print('king_only ready')"
```

## ♾️ Continuous Search Logic

- User ne kaha: "AI ko jabtak signal ni Milega tb tk search krti regi"
- Pehle: 120s baad `missed=true` + `there's no accurate signal` + stop
- Ab: `elapsed >= scanMs` block delete, `result.conf < kingMin` pe `setTimeout(check,900)` loop forever, `missed` kabhi set nahi hota
- UI me `Scanning` + `Finding King signal… (worst disabled — continuous)` dikhega jab tak king consensus na mile
- Backend bhi 404 dega par frontend retry karta rahega (backendRes poll har 1200ms)

## 📦 Files Changed (is branch arena/00fc4f5d-vector-trading)

- `data/AI_SKILL_PAIR_MAP.json` (king_only, worst disabled)
- `backend/prediction_engine.py` (king_only func, worst ignore)
- `backend/api/market.py` (king only route)
- `backend/app.py` (docstring)
- `index.html` + `web/index.html` (infinite search, no worst)

## 🚀 Deploy Notes

- Railway: auto-deploy on `main` push → ye backend change Railway redeploy karega (1-2 min). Vercel NOT needed for config-only changes.
- Vercel: `.vercelignore` se deploy ~200KB hi rahega. Is branch ko merge karne pe naya Vercel deploy banega par `AI_SKILL_PAIR_MAP.json` ke future edits me Vercel deploy ki zarurat nahi — sirf Railway POST kaafi.

## ✅ Verify Checklist

- [ ] `curl .../api/backend?path=ai-signal-config` → version `2026-12-18T15:30Z-king-only`, `worst_enabled:false`
- [ ] Browser console: `[ai] pair map 2026-12-18T15:30Z-king-only 12 pairs` (no worst log)
- [ ] Signal generate dabao → 10s skill delay → phir `Finding King signal…` infinite, kabhi `there's no accurate signal` nahi
- [ ] Backend log: `No valid KING signal — AI keeps searching` (worst disabled)

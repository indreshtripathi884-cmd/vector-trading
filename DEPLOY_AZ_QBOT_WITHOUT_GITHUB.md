# Q BOT — A to Z Setup (Bina Github Ke) — Supabase + Railway + Vercel

> **Aapka request:** `Ab tum mere Q bot ko ache se bnao, Bina Github ke use ka,, A to Z,, supabase and Railway, and Vercel for deploy`
> Yeh guide 100% bina Github ke kaam karta hai — sirf zip upload aur dashboard clicks.

---

## 0) Current Status Check (18 Dec 2025)

| Layer | Platform | Status | Details |
|-------|----------|--------|---------|
| **Database** | Supabase `atnkvecpnljolefuvfsw` (ap-south-1) | ✅ ACTIVE_HEALTHY | 7797 tick bars, last: 2026-12-18 05:31 UTC, 4 ACTIVE models (EUR/USD 3/5/15/30m) |
| **Tick Collector** | Railway `siftingio-tick-collector` | ✅ Chal raha | SiftingIO WS → `vektor_private_tick_bars` (live) |
| **Prediction API** | Railway `vektor-prediction-api-production` | ✅ Configured | `backend/supabase_app.py` (68 endpoints), proxy via `api/backend.js` |
| **Frontend** | Vercel `vector-trading-qbot` | 🔴 BLOCKED (fix niche) | `requireVerifiedCommits=true` se 3 builds blocked — 1 click me fix |

> **Turant Fix (1 min):** Vercel Dashboard → Project `vector-trading-qbot` → **Settings → Git → Require Verified Commits** → **OFF** → **Save** → **Deployments → Latest → Redeploy**. Bas, site live ho jayega. Yeh Github bypass ka pehla step hai.

---

## 1) Architecture — A to Z Kya Hai?

```
[ SiftingIO Live Ticks (EURUSD) ]
            ↓ WebSocket
[ Railway Worker: ingestion_worker.py ]  ← Dockerfile.ingestion
            ↓ RPC vektor_merge_private_tick_bar
[ Supabase: vektor_private_tick_bars + fx_dukascopy_candles + fx_model_artifacts ]
            ↓ PostgREST
[ Railway API: backend/supabase_app.py ] ← Dockerfile.prediction (port 8080)
            ↓ /health, /market/*/candles, /predictions, /analytics
[ Vercel Frontend: index.html + web/index.html ]  ← api/backend.js proxy
            ↓ Browser
[ User: Q Bot Aurora Wallet UI ] — 12 pairs, 5 timeframes, live candles, 43 skills
```

**Bina Github ke matlab:** Aapko `git clone` ya `git push` karne ki zarurat nahi. Har layer ka ready ZIP hai — seedha Vercel/Railway/Supabase dashboard me upload karo.

---

## 2) Supabase — A to Z (Bina Github)

Supabase project **already ACTIVE_HEALTHY** hai (`atnkvecpnljolefuvfsw`). Migrations already lage hue hain (29 tables). Agar naya Supabase banana ho toh:

### Option A — Existing Use Karo (Recommended, 0 min)
- URL: `https://atnkvecpnljolefuvfsw.supabase.co`
- Tables: `fx_candles`, `fx_dukascopy_candles`, `vektor_private_tick_bars`, `fx_model_artifacts` etc. (29 total)
- Health: sab `ACTIVE_HEALTHY`, 7797 live ticks already

### Option B — Naya Supabase (5 min, bina Github)
1. https://supabase.com → New Project → region `ap-south-1` → DB password set
2. SQL Editor → `supabase/migrations/*.sql` ka content copy-paste karke Run:
   ```sql
   -- Har file ko order me chalao:
   -- 202612110001_fx_model_artifacts.sql
   -- 202612110002_align_prediction_guard...
   -- ...
   -- 20261211_dukascopy_backfill_recovery.sql
   ```
   Ya ZIP me diya `supabase-migrations-bundle.sql` ek baar me chalao.
3. Table Editor me check: `vektor_private_tick_bars` dikhna chahiye

> **Supabase ZIP:** `supabase/` folder + `supabase-migrations-bundle.sql` — is repo me hai. Direct dashboard se import.

---

## 3) Railway — A to Z (Bina Github)

Railway par 2 services chahiye (dono bina Github ke deploy ho sakte hain):

### 3.1) Prediction API (Main Backend)
**Service:** `vektor-prediction-api-production`
- **Source:** `backend/supabase_app.py` + `backend/` + `skills/` (Dockerfile.prediction)
- **Bina Github Deploy — 2 tareeke:**

**Tareeka 1 — Railway Dashboard Direct (No Git):**
1. https://railway.app → New Project → **Deploy from Dockerfile** → ZIP upload `Q-BOT-Railway-Backend.zip`
2. Variables set karo (Settings → Variables):
   ```
   SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
   SUPABASE_SERVICE_ROLE_KEY=eyJ... (Supabase Dashboard → Project Settings → API keys → service_role)
   PREDICTION_ADMIN_TOKEN=<python -c "import secrets;print(secrets.token_urlsafe(40))">
   PREDICTION_API_TOKEN=<same as above ya alag>
   CORS_ORIGINS=https://your-vercel-domain.vercel.app,https://vector-trading-qbot.vercel.app
   SIFTINGIO_API_KEY=your_key (agar SiftingIO use nahi to chhod sakte)
   ```
3. Deploy → Health check: `https://your-railway-url/health` → `{"status":"ok"}` aana chahiye

**Tareeka 2 — Railway CLI (No Git):**
```bash
npm i -g @railway/cli
railway login
railway init  # ya existing project link
railway up    # Dockerfile.prediction se deploy
railway variables set SUPABASE_URL=https://...
```

### 3.2) Tick Collector Worker (Live Data)
**Service:** `siftingio-tick-collector`
- Dockerfile: `Dockerfile.ingestion` → `ingestion_worker.py`
- Variables: `SIFTINGIO_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`
- Deploy same as above, bas Dockerfile path `Dockerfile.ingestion` select karo

**Check:** Supabase → `vektor_private_tick_bars` me har minute naya row aana chahiye. Abhi last `2026-12-18 05:31` — worker live hai.

---

## 4) Vercel — A to Z (Bina Github) — SABSE IMPORTANT

### Problem: Abhi BLOCKED Kyun Hai?
Aapke Vercel project `vector-trading-qbot` me **Require Verified Commits = ON** hai. Arena bot ke commits unverified hote hain, isliye 3 deployments BLOCKED ho gaye.

### Fix — 1 Click (30 sec):
1. https://vercel.com/dashboard → Project `vector-trading-qbot` → **Settings**
2. **Git** → **Require Verified Commits** → **OFF** → Save
3. **Deployments** → Latest (2824f14) → **⋯ → Redeploy** → `Use existing Build Cache` OFF
4. 1-2 min me `Ready` ho jayega → URL: `https://vector-trading-qbot-qpoxywebsite-6140.vercel.app`

### Bina Github Deploy — 2 Tareeke:

**Tareeka 1 — Drag & Drop (Sabse Aasaan, No Git, No CLI):**
1. Is repo se `Q-BOT-Vercel-Frontend.zip` download karo (neeche banaya hai)
2. https://vercel.com/new → **Browse** → ZIP drag-drop → Project name `vector-trading-qbot` → Deploy
3. Env vars (agar chahiye): Settings → Environment Variables:
   ```
   VITE_SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
   VITE_SUPABASE_ANON_KEY=eyJ... (anon key)
   ```
4. Redeploy — Done! Aapka Q Bot live.

**Tareeka 2 — Vercel CLI (No Git):**
```bash
npm i -g vercel
vercel login
vercel --prod  # root me chalao, zip nahi chahiye
# Puchhega: Set up and deploy? → Y, Project name → vector-trading-qbot
```

**Vercel Config:** `vercel.json` already sahi hai:
- Headers, CSP me `atnkvecpnljolefuvfsw.supabase.co` + `vektor-prediction-api-production.up.railway.app` allowed
- `api/backend.js` → Railway proxy (8s timeout, 3 retries, CORS *)
- `api/ai/[...path].js` → Railway AI proxy
- Clean URLs ON

---

## 5) Q BOT Features — A to Z Kya Milega?

### Frontend (index.html — 189KB Aurora Wallet):
- **12 Pairs:** EUR/USD, GBP/USD, USD/JPY etc. (ACTIVE_PAIRS all 12)
- **6 Timeframes:** 1m→5m/15m/30m/1h/4h via `aggregateCandles()` (mathematically correct)
- **Live Candles:** Supabase `vektor_private_tick_bars` → Railway `/market/{sym}/candles` → Vercel proxy → Canvas draw (green/red, EMA9/21, volume)
- **43 Skills:** `skills/` folder (43 dirs) — backtest-auditor, fx-risk, etc. + `ai_engine/skill_registry.json` (F+I 80% top)
- **AI Engine:** `ai_engine/api/server.py` — signal viewer, leaderboard, PnL, replay (12 markets × 10 skills)

### Backend (supabase_app.py — 85KB, 68 endpoints):
- `GET /health`, `GET /market/EUR/USD/candles?limit=500`, `GET /market/EUR/USD/analysis`
- `POST /predictions/auto/{pair}`, `GET /analytics`, `GET /models/monitoring`
- Source-separated: `TwelveData` vs `SiftingIO tick mid`, fresh data check (<120s), ACTIVE model required
- Training: 4 horizons (3,5,15,30), chronological split, walk-forward, Brier/accuracy

### Skills & AI:
- Top combo: **F+I (fine-tune + trader-journal) = 80% yearly best** (12/15 signals) — `HIGH_ACCURACY_F+I_80pct_...zip` me proof
- All 1-39 skills: `backend/skills.def.json` + `skills/` 43 dirs + `ai_engine/skill_registry.json`

---

## 6) Bina Github Ke ZIPs — Ready to Deploy

Yeh branch me already hain + ab naye bana rahe hain:

| ZIP | Size | Kya Hai | Kahan Deploy |
|-----|------|---------|--------------|
| `VECTOR-TRADING_A-to-Z_SOURCE-CODE-ALL-SKILLS_*.zip` | 10.4 MB | Full source + 43 skills | Manual backup |
| `VECTOR-TRADING_A-to-Z_DATA-BACKTEST-PROOF_*.zip` | 21.5 MB | data/ backtest proof | Manual backup |
| `Q-BOT-Vercel-Frontend.zip` | ~0.4 MB | index.html + web/ + api/ + vercel.json | **Vercel Drag-Drop** |
| `Q-BOT-Railway-Backend.zip` | ~12 MB | backend/ + ingestion_worker.py + scripts/ + Dockerfile.* | **Railway Upload** |
| `supabase-migrations-bundle.sql` | ~50 KB | All migrations combined | **Supabase SQL Editor** |

**Download:** Is branch ke Files tab me milenge, ya Drive pe: [4 files already on Drive](https://drive.google.com/drive/folders/1zQMEgbRx9OurJ0Wrm093hyNLbdswZzBY)

---

## 7) ENV Variables — Complete List (Copy-Paste)

**Railway (Prediction API + Worker) — Required:**
```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<from Supabase Dashboard → Settings → API → service_role>
PREDICTION_ADMIN_TOKEN=change_me_40_char_random
PREDICTION_API_TOKEN=change_me_40_char_random
CORS_ORIGINS=https://vector-trading-qbot-qpoxywebsite-6140.vercel.app,https://your-custom-domain.com
```

**Railway (Worker) — Extra:**
```
SIFTINGIO_API_KEY=your_siftingio_key_here
SIFTINGIO_PRODUCT=fx
SIFTINGIO_SYMBOLS=EURUSD
```

**Vercel (Frontend) — Optional but recommended:**
```
VITE_SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
VITE_SUPABASE_ANON_KEY=<from Supabase Dashboard → API → anon>
```

**Local (.env.example se copy):**
```bash
cp .env.example .env
# phir .env me real keys bharo
```

---

## 8) Health Check — Sab Sahi Hai Ya Nahi?

**Supabase:**
```sql
select count(*) from vektor_private_tick_bars; -- 7797 hona chahiye, roz badhna chahiye
select symbol, status, count(*) from fx_model_artifacts group by symbol, status; -- ACTIVE 4 rows
```

**Railway:**
```bash
curl https://your-railway-url/health
# {"status":"ok","version":"1.0.0"}
curl https://your-railway-url/market/EUR/USD/candles?limit=5
# [{"candle_time":"...","open":1.08,...}]
```

**Vercel:**
```
https://vector-trading-qbot-qpoxywebsite-6140.vercel.app → Aurora Wallet dikhna chahiye
F12 Console → Network → /api/backend?path=market/EUR/USD/candles → 200 OK
```

---

## 9) Troubleshooting

| Problem | Solution |
|---------|----------|
| Vercel BLOCKED | Settings → Git → Require Verified Commits OFF → Redeploy |
| Vercel 502 Backend unavailable | Railway URL check karo, CORS_ORIGINS me Vercel domain add karo |
| Supabase 0 ticks | Railway worker logs check: SIFTINGIO_API_KEY sahi hai? |
| Frontend blank | F12 Console → CSP error? vercel.json me connect-src check |
| Railway build fail | Dockerfile path sahi hai? `Dockerfile` for API, `Dockerfile.ingestion` for worker |

---

## 10) Agla Step

1. **Abhi turant:** Vercel Verified Commits OFF karo → Redeploy → Site live
2. **ZIPs download:** `Q-BOT-Vercel-Frontend.zip` + `Q-BOT-Railway-Backend.zip` backup ke liye rakho — kabhi bhi bina Github ke deploy kar sakte ho
3. **Bolo:** Konsa pair/skill pe focus karna hai? Main live trading logic ya paper trading add kar du?

---
*Generated: 2026-12-18, Branch: arena/00fc4f5d-vector-trading, Commit: 2824f14, Supabase: atnkvecpnljolefuvfsw (ACTIVE_HEALTHY)*

# Q BOT — Complete A-Z System (Vector Trading)

**Live:** https://vector-trading-qbot-qpoxywebsite-6140.vercel.app  
**Branch:** `arena/00fc4f5d-vector-trading`  
**Stack:** Supabase (DB) + Railway (API + Worker) + Vercel (Frontend)

## Quick Start (Bina Github)

1. **Supabase:** Already live at `atnkvecpnljolefuvfsw` — 7797 ticks, 4 models. Naya chahiye to `supabase-migrations-bundle.sql` ko SQL Editor me run karo.
2. **Railway:** `Q-BOT-Railway-Backend.zip` upload → Variables set → Deploy (Dockerfile.prediction + Dockerfile.ingestion)
3. **Vercel:** `Q-BOT-Vercel-Frontend.zip` drag-drop → Env `VITE_SUPABASE_*` → Deploy

Full steps: `DEPLOY_AZ_QBOT_WITHOUT_GITHUB.md`

## Project Structure

```
index.html              # Main frontend (Aurora Wallet, 12 pairs, 43 skills)
web/index.html          # Same for Vercel routing
api/backend.js          # Proxy to Railway: https://vektor-prediction-api-production.up.railway.app
api/config.js           # Expose Supabase anon key to frontend
api/ai/[...path].js     # AI proxy to Railway
backend/supabase_app.py # Railway API (FastAPI, 68 endpoints)
ingestion_worker.py     # Railway Worker (SiftingIO → Supabase ticks)
supabase/migrations/    # DB schema (29 tables)
skills/                 # 43 skill dirs
ai_engine/              # Signal viewer + 10 skills + aggregator
vercel.json             # Headers, CSP, routing
```

## ENV (.env.example se copy)

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=...
PREDICTION_ADMIN_TOKEN=...
CORS_ORIGINS=https://vector-trading-qbot-qpoxywebsite-6140.vercel.app
```

## Health

- Supabase: `ACTIVE_HEALTHY`, last tick 2026-12-18 05:31
- Railway: `/health` → ok
- Vercel: Fix blocked → Settings → Git → Require Verified Commits OFF


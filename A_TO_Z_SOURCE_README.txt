Q-BOT VECTOR-TRADING — A to Z SOURCE CODE
Branch: arena/00fc4f5d-vector-trading | Built: 2026-12-14
Includes: Frontend + Backend + Live Ingestion + Skills + Data + Docs

STRUCTURE:
- index.html (387KB) — main Q bot frontend (self-contained, 1-39 Skills, 585 Repeats, Live OTC)
- web/index.html — mirror for /web route
- backend/ — FastAPI (app.py, market/*, skills/*, db/*, prediction_engine.py, phase2_risk_gate.py, pattern_memory.py, live_ingestion_worker.py)
- api/ — Vercel serverless proxies (backend.js, config.js)
- ingestion_worker.py, live_server.py, live_ingestion.py — Railway SiftingIO tick collector
- skills/ — 42 skill folders (1-39 + research) with SKILL.md each
- data/ — PER_SKILL_21DAYS, REPEATED_PATTERN 645, 85PCT, A_TO_Z stats (generated, see data/*.json)
- supabase/ — migrations (fx_dukascopy_candles, vektor_private_tick_bars, etc.)
- scripts/ — dukascopy_downloader, train_from_dukascopy, etc.
- tests/ — ingestion/reliability tests
- supabase + Vercel + Railway configs (vercel.json, _redirects, netlify.toml, Dockerfile, compose.yaml)

SETUP:
1. pip install -r requirements.txt -r backend/requirements.txt
2. cp .env.example .env → fill SUPABASE_URL, SERVICE_ROLE_KEY, SIFTINGIO_API_KEY
3. Frontend: open index.html or npx serve . (Netlify: drag Q-BOT-Netlify-FIXED.zip)
4. Backend: uvicorn backend.app:app --reload (or Railway Docker)
5. Ingestion: python ingestion_worker.py (needs SiftingIO WS)

LIVE FLOW: SiftingIO WS → BarAggregator → vektor_private_tick_bars (Supabase) → /api/backend candles → frontend hist3hForAI(180) → AI (1-33+39 50%+ vote) + Flash (Repeated 100% 585 patterns + live capture)

DOCS: README.md, PIPELINE_REPORT.md, TICK_COLLECTOR_README.md, AI_FLASH_SIGNALS_NOTE.md

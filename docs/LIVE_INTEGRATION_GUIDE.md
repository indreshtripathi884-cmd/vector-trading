# Live Market Integration Guide

## Architecture (Genuine Data Only)

```
Frontend (web/index.html) --fetch--> Backend FastAPI (/api/market/:pair/candles)
Backend --> Twelve Data (api.twelvedata.com/time_series) via server-side proxy
Backend --> Supabase Postgres (candles table, 7-day rolling)
Frontend NEVER holds API keys
```

## Credentials

Set in environment (never frontend):

```bash
export TWELVEDATA_API_KEY="your_key"
export DATABASE_URL="postgresql://..." # Supabase, or sqlite fallback
export SUPABASE_URL / SUPABASE_KEY for direct rest
```

Configure via /admin/config/market UI (writes to Vault, not localStorage).

## Endpoints

- `GET /api/market/:pair/candles?interval=1m&limit=800` -> 13 supported pairs, 6 intervals
- `GET /api/market/:pair/quote`
- `GET /api/market/health`
- `POST /api/market/predict` -> skills 1-33 + 39, fail-closed
- `POST /admin/candles/import` (CSV, admin token)
- `GET /predictions`, `GET /analytics`, `POST /predictions/evaluate`

## Frontend Fail-Closed Labels

If market data unavailable (401, 429, 503, gaps):
- Header shows "Connecting..." / "Reconnecting..."
- Chart shows "Data unavailable" or "Insufficient data" (never fake)
- Get Signal shows "No valid signal" after 2m timeout
- Flash shows "Standby"

## 7-Day Storage

- Table `candles(symbol, interval, candle_time, open, high, low, close, volume, source)` PK (symbol,interval,candle_time)
- Ingestion worker `live_ingestion_worker.py` polls every 10s for 1m
- Cron `cleanup_old_candles()` DELETE WHERE candle_time < NOW() - 7 days
- Predictions retained separately, never auto-deleted

## Skills 1-33 + 39

- Each skill in `backend/skills/*.py` implements execute(candles, context)
- Skill 20 (Repeated Candle) isolated for Flash only
- Skill 39: `backend/skill39.py` Rules 1-8, weight 0.92 after 2 fails, 72% min after 3, persistent in `skill_performance` + `skill_learning_log`

## Production Deploy

1. Acquire licensed FX feed (Twelve Data recommended, verified endpoint)
2. Create Supabase project, apply `backend/db/schema.sql`
3. Set env vars, deploy FastAPI (Railway/Fly/Render)
4. Deploy `web/index.html` to Vercel/Netlify with `API_BASE` pointing to backend
5. Start ingestion worker as separate service

## Testing

- Chronological backtest: `tests/test_backtest.py` (no look-ahead)
- Verify settlement uses exact expiry candle (no future leak)
- Verify flash isolation (19/20, purple marker)
- Verify status labels when feed down

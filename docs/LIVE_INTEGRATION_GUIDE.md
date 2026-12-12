# Vektor Live Integration — A to Z

## 1. Current State vs Live
- **Live app now:** `web/index.html` static singlefile (mock OTC, `Market paused`, 86-bar `closes.json`)
- **Live real:** Backend `app.py` + `fx_candles` + `fx_model_artifacts` → real `BUY/SELL/NO SIGNAL`

## 2. Enable Live Mode (Frontend)
```bash
cd web/qbot-source
cp .env.example.live .env
# edit:
VITE_LIVE_MODE=true
VITE_API_BASE=https://vektor-backend.up.railway.app  # your Railway
npm run build  # creates dist/ → copy to web/index.html via export.mjs
```

## 3. Backend Live Requirements
- `DATABASE_URL` must be Supabase Postgres (not sqlite). Set in Railway:
  `DATABASE_URL=postgresql://postgres.[ref]:[password]@aws-0-ap-south-1.pooler.supabase.com:6543/postgres`
- Ensure `fx_candles` has <90s fresh candles for EUR/USD, otherwise `/predictions` returns 409.
- Train models once:
  ```bash
  curl -X POST https://your-backend/admin/train/EUR%2FUSD/1 -H "x-admin-token: $ADMIN_TOKEN"
  # repeat for 3,5,15,30
  ```

## 4. Live Features Mapping
| UI Feature | Live Source | Endpoint |
|---|---|---|
| **AI Prediction** | `backend/app.py /predictions/auto/{symbol}` | `useLiveSignal` — single slot, `renewalDelay 3s` kept |
| **Chart 12 OTC 80%** | `supabase.fx_candles` via `/market/{symbol}` | `useLiveMarkets` 15s poll |
| **History** | `GET /predictions?limit=50` | Replace `history.json` |
| **Analytics WinRate** | `GET /analytics` | `Reports.tsx` tally → backend accuracy |
| **Watchlist** | Supabase `watchlist` table (new) | `Ws("watchlist")` → Supabase sync |
| **AccountSummary** | `live_ingestion.py` equity (if broker) | Optional |

## 5. Vercel Proxy (so browser avoids CORS)
Add `vercel.json` at root:
```json
{
  "rewrites": [{ "source": "/api/:path*", "destination": "https://your-backend.up.railway.app/:path*" }]
}
```
Then `VITE_API_BASE=/api`

## 6. Ingestion “Real” Checklist
- `ingestion_worker.py` cron every 60s → TwelveData + Dukascopy → Supabase
- Verify: `select max(candle_time) from fx_candles where symbol='EUR/USD'` is <2min old
- CircuitBreaker `tls_handshake_failed` already handled

## 7. Go-Live Order
1. Deploy backend to Railway with Supabase URL + ADMIN_TOKEN
2. Backfill 2000 candles, train 1m model
3. Flip frontend `VITE_LIVE_MODE=true`, rebuild, push to `arena/00fc4f5d-vector-trading`
4. Vercel auto-builds `dpl_*` → Promote to Production (1 click)

Live test: `/health` should return `market_connected: true` and `/predictions/auto/EUR/USD` returns `UP`/`DOWN`/`NO SIGNAL`.

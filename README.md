# Forex Prediction Intelligence — honest working foundation

Read-only Android Expo client + FastAPI research backend. **This is not a completed production system.** It does not trade, connect to brokers, fabricate quotes, promise returns or claim unverified accuracy. No live intraday feed, notifications, provider configuration center, six-month ingestion, multi-model ensemble, production auth, or deployment is included yet. These need licensed data, credentials, validation, and engineering work.

## Verified API findings
- Xingchi's public landing page advertises an AI model gateway, not FX OHLC: https://api.xingchiapi.com/home . No documented FX contract verified.
- Dahi supplied `/v1/chatt`: no public official documentation or validated chat endpoint found. Disabled pending credentials/docs.
- APInex documents `https://api.apinex.bond/v1/chat/completions`, authenticated `GET /v1/models`, Bearer keys, 15–100 RPM tiers: https://apinex.bond/developers and https://apinex.bond/developers/models . This is AI inference, **not** intraday FX market data. Supplied root `apinex.bond` is not its documented API host. No authenticated call was possible without a key.
- All three require separate authenticated integration testing. No external provider is configured here. Daily central-bank reference services are unsuitable for 1–10 minute predictions.

## Start locally
```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt python-multipart
export ADMIN_TOKEN="$(python -c 'import secrets;print(secrets.token_urlsafe(40))')"
uvicorn app:app --host 0.0.0.0 --port 8000
```
In another terminal: `cd mobile && npm install && cp .env.example .env && npm start`. Set `EXPO_PUBLIC_API_URL` to the reachable backend origin; emulator can use `http://10.0.2.2:8000`, physical Android requires reachable HTTPS. Admin token stays backend-only. Never embed it in the app.

## Import actual licensed one-minute candles
CSV header: `timestamp,open,high,low,close,volume`; UTC timezone required. Data must be consecutive 1-minute candles within each import. For training, current implementation requires an uninterrupted 2,000-candle window, so real market weekends/closures need segmentation before training. Example:
```bash
curl -H "X-Admin-Token: $ADMIN_TOKEN" -F 'file=@licensed_eurusd.csv' 'http://localhost:8000/admin/candles/import?symbol=EUR%2FUSD&source=licensed-feed'
curl -X POST -H "X-Admin-Token: $ADMIN_TOKEN" 'http://localhost:8000/admin/train/EUR/USD/5'
curl -H 'Content-Type: application/json' -d '{"symbol":"EUR/USD","duration":5,"chart_frame":1}' http://localhost:8000/predictions
curl -X POST -H "X-Admin-Token: $ADMIN_TOKEN" http://localhost:8000/admin/evaluate
```
Evaluation must be scheduled externally at least once per minute; imported exit candles must be from the same source. Expired predictions remain unresolved until appropriate quotes arrive.

## Important limitations before real use
- Training is a chronological 60/20/20 split with held-out test and validation-only calibration, **not** complete walk-forward validation; purge overlapping label horizons near split boundaries. Logistic regression baseline only, not LSTM/GRU/XGBoost/Transformer. A six-month rolling cutoff is applied but six months are not guaranteed present.
- Expiry comparison uses close vs entry close, without bid/ask, spread/slippage or economic significance threshold. A zero change is DRAW. NO SIGNAL is abstention; UP/DOWN probabilities are conditional on nonzero direction, not a 3-class distribution.
- SQLite is local development only; no user identity, RBAC, encrypted secrets, production-grade ingestion, source certification, WebSockets, push, job queue, model registry, dashboards by segment or backups. Do not expose admin endpoints to the public internet. Model files are trusted server artifacts; never load user-supplied joblib files.
- Prediction snapshots are immutable; evaluation is in separate results table. Admin import and retraining can still affect reproducibility: production needs append-only source data, immutable artifact registry, audited corrections and robust provider-specific expiry matching.
- Android release builds are not generated in this environment. The Expo project is source code for an Android app, not a compiled APK.

## Dynamic API Configuration Center (incremental implementation)
The Android Settings screen now has **API & AI Configuration**. Admins enter a server-issued admin token for the current session, save encrypted keys, test a connection, change provider priorities, enable/disable providers, and fetch the APInex model catalog. Keys are never returned; the UI displays a mask. Admin token and entered credentials are held in React component memory only, not local storage. Do not use an untrusted device; use TLS, strong admin auth and managed secrets in production.

Bootstrap infrastructure **once**, not whenever changing a provider key:
```bash
export ADMIN_TOKEN="$(python -c 'import secrets;print(secrets.token_urlsafe(40))')"
export CREDENTIAL_ENCRYPTION_KEY="$(python -c 'from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())')"
```
Keep these two values stable in your deployment's managed secret store. Losing/changing the Fernet key makes saved API keys unreadable. Backup and rotate with a managed migration. An app-entered key cannot deploy a backend, initialize its database, or replace its vault master key.

**Verified adapters:** APInex authenticates `GET /v1/models` and verifies the selected model is listed for this key. Twelve Data tests historical EUR/USD one-minute OHLC via `/time_series`. HTTP 200 with the expected payload is required for CONNECTED; provider-specific 429/auth/5xx errors are reported. A connected model catalog does **not** verify an inference call, and a five-candle sample does **not** establish six-month availability or live freshness. No client-supplied arbitrary URL is fetched: server allows only the documented exact HTTPS origins and paths. The original Dahi URL and Xingchi lack a verified public auth/endpoint contract; saving those keys shows UNVERIFIED CONTRACT instead of manufacturing a connection.

**Not yet delivered:** saving keys cannot activate the engine because there is no six-month sync worker, provider-side live monitoring, or production model pipeline. The setup phase explicitly remains DATA SYNC REQUIRED even after both supported services respond. The trained local baseline does not call APInex, so APInex priority does not change existing predictions; failover is not implemented. No status claims ENGINE ACTIVE. This is intentional fail-closed behavior, not the requested final automation. Current database is SQLite for local development; production requires encrypted backups, RBAC, audit trail and a dedicated secrets manager.

## HTML dashboard
The same FastAPI server serves the mobile-friendly HTML application at `/` (for example `http://localhost:8000/`). It has Overview, Market, Predictions, History, Analytics, and API & AI Configuration screens, all backed by real API responses. The candlestick canvas draws stored OHLC only. It intentionally displays unavailable/empty states where no verified market feed, trained model or resolved predictions exist. Serve over HTTPS behind an authenticated reverse proxy for any nonlocal deployment; the initial admin token and vault key must still be bootstrapped once in backend infrastructure. The HTML file alone does not contain market data or run the server.

---

## Tick Collector (Railway) — preserved

The SiftingIO live collector lives in `ingestion_worker.py` + `Dockerfile.ingestion` and is documented in [`TICK_COLLECTOR_README.md`](./TICK_COLLECTOR_README.md). It was not overwritten by this ZIP import (verified 2026-12-10). Railway still uses `Dockerfile.ingestion`; Vercel website (`vektor-neon-live`) is unchanged.

- Image: `ghcr.io/indreshtripathi884-cmd/vector-trading:latest`
- RPC: `vektor_merge_private_tick_bar` → `vektor_private_tick_bars`


## Production market scope

Vektor's production prediction API is intentionally restricted to EUR/USD (`EUR/USD`) only. Other pairs are rejected by the API. Historical gaps for GBPUSD and USDJPY are retained in the audit tables as `OUT_OF_SCOPE`; they are not marked as recovered. Directional predictions remain disabled until a source-verified model artifact passes chronological holdout and walk-forward validation.

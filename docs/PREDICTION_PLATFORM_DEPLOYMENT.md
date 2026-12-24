# Vektor Prediction Platform — deployment runbook

## API service

Create a new Railway service from `indreshtripathi884-cmd/vector-trading`, branch `feat/production-prediction-platform` (after PR #31 is reviewed/merged), and set its Dockerfile path to `Dockerfile.prediction`. The service must run one replica because the initial expiry loop is process-local.

Required Railway variables:
- `SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co`
- `SUPABASE_SERVICE_ROLE_KEY`: reference the existing `siftingio-tick-collector.SUPABASE_SERVICE_ROLE_KEY` Railway variable. Never copy it into the mobile app.
- `PREDICTION_ADMIN_TOKEN`: generate a new high-entropy secret in Railway.
- `MAX_CANDLE_AGE_SECONDS=120`
- `NEWS_MAX_AGE_HOURS=6`
- `NEWS_BLACKOUT_MINUTES=30`
- `CORS_ORIGINS`: comma-separated exact trusted browser origins; leave empty for native-only clients.
- Optional `NOTIFICATION_WEBHOOK_URL`: HTTPS endpoint for the notification outbox dispatcher.

Set healthcheck path to `/health`, restart policy to `ON_FAILURE`, and generate a Railway HTTPS domain. Test `/health`, `/market/EUR%2FUSD/analysis`, and `/market/EUR%2FUSD/candles?limit=60` before connecting the mobile app.

## Mobile build variables

- `EXPO_PUBLIC_API_URL`: the new API Railway HTTPS origin.
- `EXPO_PUBLIC_SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co`
- `EXPO_PUBLIC_SUPABASE_ANON_KEY`: Supabase publishable/anon key only.

The mobile client signs in through Supabase Auth and sends the short-lived user access token to prediction endpoints. Never use the service-role key or admin token in an Expo `EXPO_PUBLIC_*` variable.

## Production release gates

1. Verify the API image builds and health checks pass.
2. Verify EUR/USD candle chart freshness and all other pair data coverage.
3. Ingest a trusted economic calendar feed into `fx_economic_events`; the prediction engine abstains while the feed is absent or stale.
4. Implement and store model artifacts in durable private storage; the current service intentionally returns NO SIGNAL until an independently validated artifact is loaded.
5. Run chronological walk-forward and shadow validation before setting any model registry row to ACTIVE.
6. Verify expiry results against same-source candles and monitor accuracy/Brier/drift.
7. Configure and test notification webhook delivery.
8. Only then enable directional signals. This service never places trades.

## Current data coverage

The inspected production `fx_candles` table currently contains EUR/USD only. The live tick collector currently writes EURUSD minute bars to `vektor_private_tick_bars`; it is not yet merged into the Twelve Data OHLC table. Do not represent other pairs as live until their source and freshness are independently verified.

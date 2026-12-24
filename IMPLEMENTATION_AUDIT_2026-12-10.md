# Vektor EUR/USD implementation audit — 10 Dec 2026

## Production audit (verified)

- Supabase `public.fx_candles`: 43,393 Twelve Data EUR/USD minute records, 2026-11-10 08:45–2026-12-10 11:57 UTC at last query. Last 240 stored candles contiguous, but that does **not** imply current freshness.
- Supabase `public.vektor_private_tick_bars`: 9 observed SiftingIO minute bars at last check; last observed tick 2026-12-10 12:41:02 UTC. Existing SiftingIO Edge stream only writes while an authorized browser stream remains connected, so it is not a persistent collector.
- Supabase `public.fx_model_versions`: 0 model rows. No production model, calibrated probabilities, or eligible live directional signal.
- Existing private quote Edge function obtains historical provider candles and merges observed tick bars without filling missing minutes. Its limited cache is not a continuous 30-day ingest job.
- 36 source-linked educational database notes, not trained weights or evidence of model accuracy. Video transcript review was partial.
- Existing Vercel password-protected chart was previously verified serving authorized quotes and streaming, but no new deployment or production AI signal has been verified in this audit.

## Code changes made in this audit

1. Added `backend/live_ingestion.py`: standalone SiftingIO EURUSD WebSocket collector. Authenticates/subscribes, checks timestamp/order/bid/ask, writes each accepted tick via existing atomic Supabase merge RPC with backend-only service role, reconnects on errors with bounded exponential backoff and heartbeat. Does not fill absent minutes. It is **not deployed or running continuously** yet.
2. Added an `ingestion` service to `compose.yaml`, with a restart policy and shared production environment. Added `websockets` dependency and worker to Docker image. Requires a real durable host and configured secrets; existing Vercel/Supabase serverless request handlers do not provide an always-running process.
3. Changed local Python API supported prediction horizons to 1/3/5/15/30 minutes. This does not validate or publish models for those horizons.
4. Fixed local expiry settlement to use the exact minute containing the expiry instant instead of accepting the next available candle up to a minute late. Missing matching-source expiry bar stays unresolved, not a fabricated WIN.
5. Added admin-gated `/analytics/dashboard` with actual resolved-only overall/today/last-7-days/last-30-days counts, nullable accuracy, last stored candle and a freshness flag. No confidence is invented if no predictions exist.
6. Added tick validation and dashboard tests. `python -m pytest -q backend/test_app.py backend/test_live_ingestion.py backend/test_forecast_research.py backend/test_pattern_memory.py`: 15 passed, 1 Starlette deprecation warning. No external WebSocket/secret-backed integration test was run.
7. Earlier this session, Supabase stored retrospective six-horizon majority-baseline results on 2026 Twelve Data candles. Test-period percentages: 1m 50.41%, 2m 44.28%, 3m 48.59%, 4m 47.44%, 5m 46.92%, 10m 48.88%. These are not calibrated ML accuracy or production performance; 2/4/10m are not the newly requested 1/3/5/15/30 horizon set. The source price is not the SiftingIO live tick-mid basis.

## Not completed / release blockers

- No durable ingestion host has been provisioned or deployed; no live WebSocket session was tested for the new worker. No automatic Twelve Data catch-up was deployed. A restarted worker alone cannot reconstruct provider downtime; missing minutes remain gaps.
- No Supabase schema for a separately sourced durable closed-candle feed from this worker, and no multi-source-consistent training dataset for the live SiftingIO basis. Tick bars exist only for observed stream minutes. Historical Twelve Data and observed SiftingIO mids must not be silently joined as one price series.
- No leakage-safe walk-forward training, cost/spread-aware out-of-sample score, 70%-threshold calibrated model, eligibility approval, model artifact registry, or production inference endpoint has passed release gates. The local training endpoint currently sets `eligible=False` deliberately. BUY/SELL, target, stop-loss and duration selection are therefore not live.
- No automatic scheduler for settlement; local `/admin/evaluate` requires invocation. Supabase production settlement has not been verified in this audit. No audited immutable forecast journal has been wired end-to-end for new horizons.
- No UI markers or click-through histories implemented in the active production chart in this audit. Local baseline percentage UI edit is not deployed. No production URL or deployment verification performed here.
- Configuration, secrets and actual external provider entitlements were not inspected or changed. Do not put service-role credentials in browser/client or repository. Existing backend's older unauthenticated market/history endpoints require separate privacy hardening before deployment.

## Release criteria

Keep directional predictions unavailable until a continuous authorized data stream is observed, candle source/spread/expiry basis is consistent and fresh, all five requested horizons have independently calibrated walk-forward results and a held-out evaluation, the production model and version are deployed, and predictions/settlements/UI are tested end-to-end on the private URL. A 70% **probability gate** is not a 70% measured win rate.

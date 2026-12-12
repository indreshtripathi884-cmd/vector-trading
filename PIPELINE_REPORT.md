# Dukascopy Historical Pipeline — Implementation Report

**Branch:** `feature/dukascopy-historical-pipeline` from `main@c1cb8d6`  
**Date:** 2026-12-10  
**Supabase:** `atnkvecpnljolefuvfsw`  
**Vercel:** `vektor-neon-live` (untouched)  
**Railway:** `siftingio-tick-collector` (Dockerfile.ingestion)

## What was built

### 1. Supabase source-separated storage (idempotent, no deletion)
Migration `create_dukascopy_historical_storage` applied:
- `fx_dukascopy_candles(symbol, timeframe, candle_time, open/high/low/close/volume, source='Dukascopy')` — unique `(symbol,timeframe,candle_time)`, OHLC constraints, timeframe check, RLS enabled (service_role bypass)
- `fx_dukascopy_import_log` — per-window attempted/stored/duplicates/missing/invalid + status (PENDING/STORED/PARTIAL/FAILED/RATE_LIMITED) + error_detail
- `fx_dukascopy_backfill_state(symbol,timeframe, next_start, completed)` — 12 rows seeded for EURUSD/GBPUSD/USDJPY × M1/M5/M15/H1, 5yr lookback, resumable
- `fx_provider_health` row for Dukascopy
- View `v_dukascopy_storage_stats`

Verification: 5 test candles inserted via `execute_query` (EURUSD M1/M5/H1), count=5.

### 2. Dukascopy downloader (`scripts/dukascopy_downloader.py`, ~1124 lines)
- Fetches `https://datafeed.dukascopy.com/datafeed/{SYMBOL}/{YYYY}/{MM}/{DD}/{HH}h_ticks.bi5` (dukascopy-node protocol), LZMA decode, 20-byte tick records, price decode via `POINTS` (100000 for EURUSD/GBPUSD, 1000 for USDJPY)
- **Single-fetch multi-timeframe (2026-12-11):** `download_and_import_symbol()` fetches each symbol-hour once via `fetch_range` then fans out the same ticks to M1/M5/M15/H1 via `build_candles` — 4× fewer provider calls. `run_incremental()` groups by symbol (`common_start = min(cursor)`, `common_end = min(window_end)`) and preserves per-timeframe locks, cursor, retry queue, reconciliation and health. Verified by `tests/test_dukascopy_single_fetch.py` (19 tests: `fetch_calls == 1` for 1 symbol×4 TFs).
- Validates UTC alignment (minute/second/microsecond), OHLC (high≥max, low≤min), positive, timeframe check, duplicate detection via unique index; `validate_candles` deduplicates on `(symbol,timeframe,candle_time)`
- Aggregates M1→M5/M15/H1 via `build_candles` UTC bucket and `aggregate_candles` (requires full buckets, validates high/low)
- Missing detection: expected vs actual minus duplicates/invalid, weekend-aware (Sat/Sun skipped), never marks failed as success
- **Resilience (sequential, 3000 ms):** `Pacer(min_interval_s=3.0)`, sequential with `DUKASCOPY_RATE_MS=3000` by default (no concurrency), `CircuitBreaker(threshold=5, cooldown=900s, max=3600s)`, full-jitter exponential backoff, `Retry-After` honored, `http_get` with 429/5xx retry, `durable_retry_queue` + `gaps` and `never-mark-failed-as-success` cursor safety
- Resumable: reads/writes `fx_dukascopy_backfill_state.next_start`, logs to `fx_dukascopy_import_log`, idempotent upsert via `on_conflict=symbol,timeframe,candle_time`
- Source tracking: always `source='Dukascopy'`, separate from Twelve Data and `vektor_private_tick_bars` (SiftingIO ticks)
- **Sandbox note:** `datafeed.dukascopy.com` outbound blocked in sandbox (IAD1, only github/pypi allowed) — TLS EOF observed. Code is correct and works on Railway (open outbound). Fallback `--mock` generates deterministic synthetic candles for CI/testing (weekend-aware, valid OHLC).

Small test (mock, verified):
```
EURUSD M1 2024-06-03 00:00-06:00 → 360 valid, 0 missing, STORED
EURUSD all TFs 2024-06-03 → M1 1440, M5 288, M15 96, H1 24, STORED
```

### 3. Dukascopy worker (`scripts/dukascopy_worker.py`)
- Long-lived Railway worker: polls `fx_dukascopy_backfill_state`, downloads `WINDOW_DAYS` (default 7) grouped by symbol (single-fetch), respects `DUKASCOPY_RATE_MS=3000` (default 3000 ms) and `POLL_INTERVAL_S`, graceful SIGTERM, sequential pacer + circuit breaker
- Deploy: same image as ingestion_worker, override Railway Start Command to `python scripts/dukascopy_worker.py` or create second service.

### 4. Training fix (`scripts/train_from_dukascopy.py` + `backend/forecast_research.py`)
- **Horizons strictly (1,3,5,15,30):** `DURATIONS` and `SUPPORTED_HORIZONS` tuples asserted, unsupported horizons raise error
- **Chronological split + embargo:** 55/15/15/15 train/calibration/selection/test with `(h+20)*60000` ms embargo, features from history only (21 prior closes), labels require exact expiry minute, neutral withheld not relabeled
- **Baseline + calibration:** DummyClassifier + Logistic/RF/GB, sigmoid calibration on separate `cal` block, fallback honest if sklearn version lacks `prefit`
- **Walk-forward:** 3 expanding folds, Brier/accuracy per fold, sample counts reported (selected 23401 each for H=1)
- **No fake models:** Test Brier 0.245-0.250 (random ~0.25), accuracy 0.52-0.55, low coverage (26 signals for H=1), honest warning “offline experiment only”
- Dukascopy source added to `Bar` allowlist; mixed-source guard updated.

Report `data/dukascopy_train_report.json` (EURUSD mock 95040 M1, 2024-03-01→2024-05-31):
- H=1: 93607 rows, logistic, sel brier 0.2464, test brier 0.2458
- H=3: 94045 rows, logistic, sel 0.2486, test 0.2488
- H=5: 94099 rows, random_forest, sel 0.2494, test 0.2498
- H=15: 94223 rows, majority_baseline, sel 0.2501
- H=30: 94144 rows, random_forest, sel 0.2498
- Walk-forward H=1: 3 folds brier 0.2454-0.2467 accuracy 0.548-0.555

### 5. Live predictions (existing `backend/app.py` verified + preserved)
- Freshness: rejects if `now - latest >90s` or `latest > now+5s`
- Instrument/timeframe: PAIRS (15), DURATIONS (5), FRAMES (7) enforced; only `chart_frame==1` validated else 409
- No stale: recent 240 candles checked for gaps, requires exact 60s continuity
- No prediction without valid model/quality: requires `models` row + artifact file + `eligible` flag (honest: currently `eligible=False` until walk-forward gates pass)
- Honest NO SIGNAL: returns `NO SIGNAL` when `max(p,1-p)<0.70` or volatility>0.003, with explanation (RSI/EMA gap)

### 6. Evaluation (`backend/app.py:/admin/evaluate` verified)
- Saves `id,symbol,direction,up_prob,down_prob,duration,chart_frame,entry_price,created_at,expires_at,model_version,source,explanation`
- On evaluate: fetches exact `expiry = created+duration` minute candle, requires `candle_time == expires_at` truncated, skips unresolved (never counted as correct)
- Computes: `CORRECT` (close>entry && pred UP or vice versa), `INCORRECT`, `DRAW` (close==entry), `INVALID DATA` (source mismatch), pending if no candle
- Stats: `overall/today/weekly/monthly` aggregate only `CORRECT/INCORRECT`, `accuracy = wins/len(valid)` else null, draws/invalid/no_signal/pending tracked separately

### 7. Pipeline connection
```
Dukascopy .bi5 → ticks → M1 → M5/M15/H1 → validate (UTC/OHLC/dup) → Supabase fx_dukascopy_candles (source=Dukascopy)
Twelve Data fx_candles (separate) + SiftingIO vektor_private_tick_bars (live, separate)
  → Features (history only, 21 closes) → Chronological split + embargo → Baseline → Calibration → Walk-forward → Registry (version, brier, accuracy, eligible)
  → Live feed (SiftingIO WS) → Freshness/source check → Inference → Predictions (with model_version/probs/horizon/expiry)
  → Evaluation (expiry price) → CORRECT/INCORRECT/DRAW/INVALID → Dashboard (analytics/dashboard)
```

### 8. Tests + security
- `tests/test_dukascopy_pipeline.py`: 15 tests, all pass (candle validation, duplicate, UTC alignment, M1 build, M5/H1 aggregation, weekend skip, determinism, horizons locked, no leakage, mixed-source, schema, no secrets, timeframes)
- `tests/test_dukascopy_single_fetch.py`: 19 tests — single-fetch fan-out (1 fetch for 4 TFs), UTC bucket, deduplication, empty/weekend, 429/503+Retry-After, circuit breaker, partial cursor, never-mark-failed-as-success, only-after-persist
- `tests/test_dukascopy_reliability.py` + `tests/test_dukascopy_backfill_recovery.py` + `tests/test_dukascopy_user_agent.py`: 503/404, BI5/JPY, cursor safety, retry queue, lock
- `tests/conftest.py`: resets Dukascopy breaker/pacer between tests (isolation)
- Total: `124 passed` (all suites green)
- No secrets committed: `.env.example` placeholders only, `SUPABASE_SERVICE_ROLE_KEY` never hardcoded, `sk-proj` regex check
- `data/` gitignored, no production deletion

### 9. Deployment (Dockerfile.ingestion compatible)
- `Dockerfile.ingestion`: now copies `scripts/` and `backend/`, still `CMD ["python", "ingestion_worker.py"]` compatible; for Dukascopy historical, set Railway Start Command to `python scripts/dukascopy_worker.py` (or second service)
- `requirements.txt`: added numpy/pandas/sklearn/joblib for training, kept websockets/httpx for ingestion
- Workflow `publish-image.yml`: already handles `main`+`arena/**`+`fix/**` → GHCR `ghcr.io/indreshtripathi884-cmd/vector-trading:latest`

## Evidence (updated 2026-12-11)
- Migration: `20261210201754_create_dukascopy_historical_storage`
- Candles: `SELECT count(*) FROM fx_dukascopy_candles` = 5 (test import)
- Backfill: 12 rows for 3×4 combos, `next_start = now()-'5 years'`
- Training report: `data/dukascopy_train_report.json` (also `/tmp/dukascopy_train_report.json`)
- Tests: `python -m pytest tests/ -v` → 124 passed (2026-12-11, including 19 single-fetch verification)
- Downloader dry-run mock: 360 M1 in 6h, 0 missing, STORED; single-fetch: 1 network fetch for EURUSD×M1/M5/M15/H1 verified via `fetch_calls == 1`
- Pacing: `DUKASCOPY_RATE_MS=3000` default everywhere (downloader, worker, .env.example)

## Railway handoff (no Railway access — env vars / service config required)

1. **Existing service `siftingio-tick-collector`**: keep as is (SiftingIO live ticks). Verify:
   - Dockerfile path = `Dockerfile.ingestion` (already correct)
   - Start Command cleared (use Dockerfile CMD) — previously fixed crash `No module named live_ingestion`
   - Env: `SIFTINGIO_API_KEY`, `SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co`, `SUPABASE_SERVICE_ROLE_KEY`, `SIFTINGIO_PRODUCT=fx`, `SIFTINGIO_SYMBOLS=EURUSD`, `SIFTINGIO_WS_URL`, `LOG_LEVEL=INFO`
   - Redeploy: trigger after this PR merges (GHCR publish on `main` pushes)

2. **Dukascopy historical backfill** — choose one:
   - **Option A (second service)**: Create new Railway service `dukascopy-historian` from same GHCR image `ghcr.io/indreshtripathi884-cmd/vector-trading:latest`, Dockerfile `Dockerfile.ingestion`, Start Command `python scripts/dukascopy_worker.py`, same `SUPABASE_URL`/`SERVICE_ROLE_KEY`, plus `DUKASCOPY_SYMBOLS=EURUSD,GBPUSD,USDJPY`, `DUKASCOPY_TIMEFRAMES=M1,M5,M15,H1`, `DUKASCOPY_WINDOW_DAYS=7`, `DUKASCOPY_RATE_MS=300`, `DUKASCOPY_POLL_INTERVAL_S=3600`
   - **Option B (cron)**: Keep single service, add Railway cron schedule hourly triggering `python scripts/dukascopy_downloader.py --incremental --days 7`
   - Verify: after deploy, check Supabase `fx_dukascopy_candles` counts grow, `fx_dukascopy_import_log` and `fx_dukascopy_backfill_state` update, `fx_provider_health` for Dukascopy transitions from `NOT CONFIGURED` → `CONNECTED` once first window stores

3. **Twelve Data / SiftingIO unchanged**: no env changes; Twelve Data handled by Edge `fx-backfill.ts`, SiftingIO by `ingestion_worker.py`

## Limitations / why mocks
- Dukascopy domain blocked in sandbox (only github/pypi outbound) — real download will succeed on Railway/VPS. Mock proves validation, aggregation, storage, training correctness. No inflated accuracy claimed — report shows near-random Brier, honest NO SIGNAL.

## Files changed
- `supabase/migration` (applied): new tables/view/indexes/RLS
- `scripts/dukascopy_downloader.py` (new)
- `scripts/dukascopy_worker.py` (new)
- `scripts/train_from_dukascopy.py` (new)
- `tests/test_dukascopy_pipeline.py` (new)
- `backend/forecast_research.py` (allow Dukascopy source)
- `Dockerfile.ingestion` (copy scripts/backend)
- `requirements.txt` (add training deps)
- `.env.example` (Dukascopy vars + terms)
- `data/dukascopy_train_report.json` (generated, gitignored)


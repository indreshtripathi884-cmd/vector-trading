# Vektor Forex AI

Live Forex data pipeline for **EURUSD** — collects real-time market ticks from SiftingIO and stores 1-minute OHLC bars in Supabase. The collector is designed to run continuously as a background worker on Railway.

> **Architecture — do not change**
>
> | Layer | Platform | Purpose |
> |-------|----------|---------|
> | **Website** | **Vercel** (existing) | Vektor frontend — **untouched by this repo's worker** |
> | **Tick collector** | **Railway** — service `siftingio-tick-collector` | Background worker in this repo |
> | **Database** | **Supabase** — project `atnkvecpnljolefuvfsw` | Tables `vektor_private_tick_bars`, etc. |

This repository contains **only** the Railway tick collector. It does not host the Vercel website and does not contain a trained AI prediction model.

---

## 1. What the worker does

1. Opens a WebSocket to `wss://stream.sifting.io/ws/v1`.
2. Authenticates with `SIFTINGIO_API_KEY` (query-param `?key=` by default).
3. Subscribes to `EURUSD` ticks: `{"op":"subscribe","product":"fx","symbols":["EURUSD"]}`.
4. Validates each tick (price present and `> 0`, timestamp present and not stale/future, subscribed symbol, price may arrive as string — coerced to float).
5. Drops ticks older than `SIFTINGIO_MAX_TICK_AGE_MS` (default 120 s) — this also discards the stale cached snapshot the server replays on subscribe.
6. Aggregates ticks into **1-minute OHLC bars** in memory.
7. Persists each completed minute to Supabase via the existing RPC `vektor_merge_private_tick_bar` (one flush per minute; late ticks are sent as single-tick delta rows; the RPC upserts on `(symbol, minute_ms)`).
8. Sends `{"op":"ping"}` every 30 s (server requires at least every 60 s, closes after 90 s idle).
9. Reconnects forever with exponential backoff `1 s → 60 s` + jitter; flushes buffered bars on `SIGTERM`/`SIGINT`.

**Supabase RPC contract** (`vektor_merge_private_tick_bar`):

```
p_minute bigint   -- minute bucket start, epoch ms, divisible by 60000
                   -- must be within [now-180000, now+5000]
p_first  bigint   -- first tick time in the minute  (>= p_minute, < p_minute+60000)
p_last   bigint   -- last tick  time in the minute  (>= p_first,   < p_minute+60000)
p_o,p_h,p_l,p_c numeric -- OHLC (> 0, h >= max(o,c,l), l <= min(o,c,h))
p_count  integer  -- tick count (>= 1)
```

Returns `void`. On conflict `(symbol='EURUSD', minute_ms)` the row is merged (earliest `first/o`, latest `last/c`, `max(h)`, `min(l)`, summed `tick_count`).

> **Scope**: this worker **collects market data only**. It does not generate AI predictions and ships no trained model.

---

## 2. Repository layout

```
.
├── ingestion_worker.py       # SiftingIO → Supabase collector (async, runs forever)
├── requirements.txt          # websockets + httpx (Python 3.11+)
├── Dockerfile.ingestion      # Railway image — must stay named exactly this
├── .env.example              # required env var names (no real secrets)
├── .gitignore
├── tests/
│   └── test_ingestion_worker.py  # 24 unit tests (no network)
└── README.md
```

---

## 3. Environment variables

### Required (Railway service variables — never commit real values)

| Name | Value |
|------|-------|
| `SIFTINGIO_API_KEY` | SiftingIO API key |
| `SUPABASE_URL` | `https://atnkvecpnljolefuvfsw.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service-role key (server-only, never the anon key) |

> Do not put these in code or in `README.md`. Use Railway's **Variables** tab or a local `.env` (gitignored) — see `.env.example`.

### Optional

| Name | Default | Notes |
|------|---------|-------|
| `SIFTINGIO_WS_URL` | `wss://stream.sifting.io/ws/v1` | WebSocket endpoint |
| `SIFTINGIO_PRODUCT` | `fx` | SiftingIO product code (`fx`, not `forex`) |
| `SIFTINGIO_SYMBOLS` | `EURUSD` | Comma-separated |
| `SIFTINGIO_AUTH_MODE` | `query` | `query` = `?key=` on URL; `frame` = `{"op":"auth"}` after connect |
| `SIFTINGIO_MAX_TICK_AGE_MS` | `120000` | Drop ticks older than this (ms) |
| `LOG_LEVEL` | `INFO` | `DEBUG` for verbose tick logging |

---

## 4. Run locally

```bash
# Python 3.11+ recommended
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# copy env template and fill in real keys
cp .env.example .env
# edit .env, then:
set -a; source .env; set +a

python ingestion_worker.py
# logs: "Connecting to SiftingIO...", "Subscribed to EURUSD", then per-minute flushes
# Ctrl-C flushes buffered bars and exits
```

### Run tests (no network, no secrets)

```bash
python -m unittest discover -s tests -v
# 24 tests: tick parsing, bar aggregation, RPC payload shape,
#           Supabase sink (mocked), config, reconnect backoff
```

---

## 5. Railway deployment

Railway is **only** for the background collector. Do not create a second service.

**Pre-configured in Railway:**

- **Project**: `Vektor Forex AI`
- **Service**: `siftingio-tick-collector` (`afb13f03-8409-47cb-831f-b407a040e3d1`)
- **Dockerfile path**: `Dockerfile.ingestion` ← must match the file in this repo

**Deploy / redeploy:**

1. In Railway, open project **Vektor Forex AI** → service **siftingio-tick-collector**.
2. **Settings → Source**: connected to `indreshtripathi884-cmd/vector-trading` on branch `main` (or your deploy branch), Dockerfile path `Dockerfile.ingestion`.
3. **Variables**: set the three required env vars above. No `PORT` needed (worker makes outbound connections only).
4. **Deployments → Deploy** (or push to the connected branch to auto-deploy).
5. Watch **Logs**: you should see `Connecting to SiftingIO` → `Subscribed` → periodic `Flushed minute ...` entries. A steady `ticks=...` count per minute confirms live data is flowing.

**Troubleshooting Railway logs:**

- `Missing required environment variable(s)` — set the three required variables.
- `RPC rejected bar minute ... (400): invalid batch` — the RPC validates `p_minute` is within `[now-180s, now+5s]` and OHLC invariants; if the worker was paused for minutes, old bars are correctly rejected and the collector continues with fresh minutes.
- `RPC rejected ... (401/403)` — wrong `SUPABASE_SERVICE_ROLE_KEY` or `SUPABASE_URL`; check you pasted the **service_role** key, not the anon key.
- Frequent reconnects with `... backoff Xs ...` — normal on SiftingIO hiccups; the worker retries forever. Persistent failures: verify `SIFTINGIO_API_KEY` and `SIFTINGIO_WS_URL`.

---

## 6. Supabase

- **Project ID**: `atnkvecpnljolefuvfsw`
- **URL**: `https://atnkvecpnljolefuvfsw.supabase.co`
- **Target RPC**: `public.vektor_merge_private_tick_bar(p_minute, p_first, p_last, p_o, p_h, p_l, p_c, p_count)`
- **Table**: `vektor_private_tick_bars(symbol, minute_ms, first_tick_ms, last_tick_ms, o, h, l, c, tick_count, source)`

No new Supabase project is needed. Do not create a new project.

---

## 7. Security notes

- Never commit `.env` or real API keys. `.env` is gitignored; `.env.example` contains only names.
- `SUPABASE_SERVICE_ROLE_KEY` is server-only — never expose it in the Vercel frontend.
- All secrets are injected at runtime via Railway variables or a local `.env`.

---

## 8. License

Private — Vektor Forex AI.

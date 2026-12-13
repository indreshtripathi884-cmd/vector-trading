# Q bOt — live working version

Built from `Q-BOT-UI-Handoff.zip` (Drive `1b5Jucvf0zJpJ-O4iuiKYEUPXWYD80VRx`).
The original HTML ran on synthetic random-walk prices and a local pattern
matcher. This version feeds it **real candles** (live when reachable,
historical otherwise) and a **skills-based prediction engine**.

## Run

```bash
# replay only (works anywhere, no key)
python3 qbot/server.py 8787

# live — needs an open outbound HTTPS path and a Twelve Data key
export TWELVE_DATA_API_KEY=your_key_here
python3 qbot/server.py 8787

# then open http://localhost:8787/
```

Server prewarms 12 pairs in ~4.5s at boot, then every request is ~1.5 ms.

## Live vs replay

The server probes its feeds at boot and on every status call, then picks:

| | Live | Replay |
|---|---|---|
| Trigger | any feed reachable | no feed reachable |
| Prices | Twelve Data / Dukascopy | `qbot/data/` historical bars |
| `mode` | `live` | `replay` |
| `data` | `live:twelvedata` | `real_replay` |
| Badge | `● LIVE · twelvedata` | `HISTORICAL REPLAY` |

**The two are never mixed silently.** Every API response carries `mode` and
`data`, the badge states which is active, and if a feed drops mid-session the
server falls back to replay and says so.

### Providers

| Provider | Auth | Used for |
|---|---|---|
| Twelve Data | `TWELVE_DATA_API_KEY` (free tier: 8 credits/min) | intraday bars + quotes |
| Dukascopy | none | recent bars |

Server-side caching (quotes 20 s, bars 60 s) keeps provider usage inside the
free-tier limit no matter how often the browser polls.

### Why this host is on replay

The sandbox this was built in only egresses to `github.com`,
`codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`
and `files.pythonhosted.org`. Verified: TCP connects to
`api.twelvedata.com:443` in 0.02 s, the TLS ClientHello is sent, and the
connection is then reset (`SSL_ERROR_SYSCALL`) — `www.google.com` fails the
same way, while `github.com` returns 200. That is a network filter, not a
code path.

Run the same code on a host with open outbound HTTPS and it goes live
without modification.

## What is real, and what is not

| | |
|---|---|
| Prices | **Real** — live feed when reachable, real historical bars otherwise |
| Prediction | **Produced by installed skills** (`.claude/skills/`) |
| Market feed | **Stated, never implied.** Badge says LIVE or HISTORICAL REPLAY |
| Broker | **None.** No connection, no fills, no execution, in either mode |
| Performance | Not claimed. Abstentions and losses are reported as-is |

Being on a live price feed is not the same as having a broker connection.
Nothing here places an order, receives a fill, or reports a P&amp;L.

## Data sources

| Source | Pairs | Resolution | Range |
|---|---|---|---|
| `Gianniskas/mt5-m1-bars-us500-eurusd-xauusd` | EUR/USD | M1–D1 | 2025-01-02 → 2026-05-15 |
| `ddm-j/NNFX-Backtrader` | all 12 Q-BOT pairs | **D1 only** | 2014-09-10 → 2019-09-20 |

Both live in `qbot/data/` and are gitignored. Re-clone:

```bash
git clone --depth 1 https://github.com/Gianniskas/mt5-m1-bars-us500-eurusd-xauusd qbot/data/mt5
git clone --depth 1 https://github.com/ddm-j/NNFX-Backtrader qbot/data/nnfx
```

## Which skills predict

| Layer | Skill | What it does |
|---|---|---|
| Structure | `smc-analyst` | fractal swing points, HTF bias, POI status |
| Trigger | `smc-analyst` | liquidity sweep, displacement, CHoCH |
| Confirmation | pattern memory | nearest-20 historical neighbours, 3 horizons |
| Risk | `forex-intraday-risk` | 1% risk, 2R target, spread vs ATR, session filter |

All thresholds are read from
`.claude/skills/smc-analyst/config.default.json`. **Nothing is tuned** to
produce better-looking output.

## Refusals are not bugs

The engine returns `no_data`, `no_bias`, `waiting`, `no_setup`, or `ready`.
Only `ready` / `in_poi` with a direction becomes a signal. Everything else is
an abstention and renders as **NO SIGNAL**.

Two refusals are deliberate and must not be "fixed":

1. **Unsupported timeframe.** NNFX pairs are daily-only. Asking for `tf=5`
   returns `no_data` with `DATA REQUIRED` rather than passing a daily bar off
   as a 5-minute bar.
2. **Bias conflict.** When the structure and the sweep disagree, the engine
   returns `waiting` instead of picking a side.

## API

```
GET /                              standalone HTML (app.js + bridge.js)
GET /api/status                    mode, feed probe, provenance, thresholds
GET /api/quote?pair=EUR/USD        latest price (live if a feed is up)
GET /api/candles?pair=EUR/USD&tf=15&n=320
GET /api/predict?pair=EUR/USD&tf=15&min_conf=60
GET /source/site/*                 app.js, bridge.js, style.css, icons
```

Every data response carries `mode` (`live`|`replay`) and `data`
(`live:<provider>`|`real_replay`).

## Files

- `engine.py` — prediction engine (stdlib only, no pandas)
- `live.py` — Twelve Data + Dukascopy adapters, reachability probe
- `server.py` — HTTP server, live-first with replay fallback
- `source/site/bridge.js` — injects real data into the standalone HTML
- `source/site/app.js` — upstream UI, unmodified
- `Q-bot.html` — standalone build with bridge injected
- `Q-BOT-Handoff.md`, `FUNCTION-INDEX.md` — upstream A–Z notes

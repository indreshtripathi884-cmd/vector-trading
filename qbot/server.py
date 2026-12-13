#!/usr/bin/env python3
"""
Q bOt · server — UI + candles + skills predictions, live when possible.

  GET /                                     -> Q-bot.html
  GET /api/status                           -> mode, feed probe, provenance
  GET /api/candles?pair=EUR/USD&tf=1&n=320  -> live bars, else historical replay
  GET /api/predict?pair=EUR/USD&tf=1        -> skills prediction on those bars
  GET /api/quote?pair=EUR/USD               -> latest price from a live feed
  GET /source/site/*                        -> static assets

Data policy, in order:
  1. live feed (Twelve Data if TWELVE_DATA_API_KEY is set, else Dukascopy)
  2. historical replay from qbot/data/

Every response says which one it used — `data` is "live:<provider>" or
"real_replay", and `mode` is "live" or "replay". The two are never mixed
silently, and no price, fill or result is ever invented.

Stdlib only. Binds 0.0.0.0 for the preview proxy.
"""
import json
import os
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E   # noqa: E402
import live as L      # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("QBOT_PORT", "8787"))

TF = {"10s": 0, "1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240}

# ---------------------------------------------------------------------------
# live cache — one entry per (pair, tf), refreshed in the background so a
# browser request never waits on an external API call.
# ---------------------------------------------------------------------------

# Twelve Data's free tier allows 8 credits/minute. Server-side caching means
# the browser can poll often while the provider is only hit every QUOTE_TTL
# seconds for quotes and LIVE_TTL seconds per (pair, tf) for bars.
LIVE_TTL = 60            # seconds before a live bar entry is refetched
QUOTE_TTL = 20           # seconds before a live quote is refetched
_live_cache = {}         # (pair, tf) -> {"bars": [...], "src": str, "at": epoch}
_live_lock = threading.Lock()
_probe_cache = {"at": 0.0, "data": None}
_quote_cache = {}


def probe_fresh():
    """Cached reachability probe (probing opens sockets; don't do it per request)."""
    now = time.time()
    with _live_lock:
        if _probe_cache["data"] and now - _probe_cache["at"] < 30:
            return _probe_cache["data"]
    try:
        d = L.probe(timeout=3)
    except Exception as e:
        d = {"error": str(e), "any_live": False}
    with _live_lock:
        _probe_cache.update(at=now, data=d)
    return d


def get_live_bars(pair, tf, n=5000):
    """Live bars from cache, fetching if missing/stale. None if no live feed."""
    key = (pair, float(tf))
    now = time.time()
    with _live_lock:
        hit = _live_cache.get(key)
    if hit and now - hit["at"] < LIVE_TTL:
        return hit
    p = probe_fresh()
    if not p.get("any_live"):
        return None
    try:
        bars, src = L.live_bars(pair, tf, limit=n)
    except Exception:
        return None          # feed down -> caller falls back to replay
    entry = {"bars": bars, "src": src, "at": now}
    with _live_lock:
        _live_cache[key] = entry
    return entry


def get_live_quote(pair):
    now = time.time()
    with _live_lock:
        hit = _quote_cache.get(pair)
    if hit and now - hit["at"] < QUOTE_TTL:
        return hit
    p = probe_fresh()
    if not p.get("any_live"):
        return None
    try:
        price, src = L.live_quote(pair)
    except Exception:
        return None
    entry = {"price": price, "src": src, "at": now}
    with _live_lock:
        _quote_cache[pair] = entry
    return entry


def current_mode():
    p = probe_fresh()
    return "live" if p.get("any_live") else "replay"


# ---------------------------------------------------------------------------
# provenance
# ---------------------------------------------------------------------------

def provenance():
    p = probe_fresh()
    mode = "live" if p.get("any_live") else "real_historical_replay"
    out = {
        "engine": "skills-based (smc-analyst + pattern-match + fx-risk-gate)",
        "mode": mode,
        "live_feed": bool(p.get("any_live")),
        "feeds": p,
        "live_cache_entries": len(_live_cache),
        "sources": {},
    }
    q = os.path.join(ROOT, "data", "mt5", "EURUSD_m1.csv")
    if os.path.exists(q):
        out["sources"]["EUR/USD M1"] = {
            "repo": "Gianniskas/mt5-m1-bars-us500-eurusd-xauusd",
            "rows": sum(1 for _ in open(q)) - 1,
            "range": "2025-01-02 -> 2026-05-15",
        }
    d = os.path.join(ROOT, "data", "nnfx", "Data")
    if os.path.isdir(d):
        out["sources"]["12 pairs D1"] = {
            "repo": "ddm-j/NNFX-Backtrader",
            "files": len([f for f in os.listdir(d) if f.endswith(".csv")]),
            "range": "2014-09-10 -> 2019-09-20",
        }
    out["thresholds"] = {
        "sweep_atr": E.SWEEP_TOL, "displacement_atr": E.DISPLACEMENT,
        "sl_buffer_atr": E.SL_BUFFER, "min_rr": E.MIN_RR,
        "risk_pct": E.RISK_PCT, "atr_period": E.ATR_PERIOD,
        "source": ".claude/skills/smc-analyst/config.default.json",
    }
    if not p.get("any_live"):
        out["note"] = ("No live feed reachable from this host. Serving "
                       "historical replay. Set TWELVE_DATA_API_KEY and run "
                       "where outbound HTTPS is open to go live.")
    return out


# ---------------------------------------------------------------------------
# http
# ---------------------------------------------------------------------------

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, default=str))

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))

        if u.path in ("/", "/index.html"):
            p = os.path.join(ROOT, "Q-bot.html")
            if not os.path.exists(p):
                p = os.path.join(ROOT, "source", "site", "index.html")
            with open(p, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
            return

        if u.path.startswith("/source/site/"):
            p = os.path.join(ROOT, u.path.lstrip("/"))
            if os.path.isfile(p) and os.path.abspath(p).startswith(ROOT):
                ctype = ("text/css" if p.endswith(".css") else
                         "application/javascript" if p.endswith(".js") else
                         "image/png" if p.endswith(".png") else
                         "font/woff2" if p.endswith(".woff2") else
                         "text/html; charset=utf-8")
                with open(p, "rb") as f:
                    self._send(200, f.read(), ctype)
                return

        if u.path == "/api/status":
            self._json(provenance())
            return

        if u.path == "/api/quote":
            pair = q.get("pair", "EUR/USD")
            lv = get_live_quote(pair)
            if lv:
                self._json({"pair": pair, "price": lv["price"],
                            "data": "live:" + lv["src"], "mode": "live"})
                return
            # fall back to the newest historical close
            try:
                rows = E.candles_for(pair, 1, limit=1)
                self._json({"pair": pair, "price": rows[-1]["c"],
                            "data": "real_replay", "mode": "replay"})
            except Exception as e:
                self._json({"error": str(e)}, 503)
            return

        if u.path == "/api/candles":
            pair = q.get("pair", "EUR/USD")
            tf = float(q.get("tf", 1) or 1)
            n = min(int(q.get("n", 320)), 2000)

            lv = get_live_bars(pair, tf)
            if lv and lv["bars"]:
                rows = lv["bars"][-n:]
                self._json({
                    "pair": pair, "tf": tf, "n": len(rows),
                    "candles": rows, "data": "live:" + lv["src"],
                    "mode": "live", "tf_real": tf, "tf_is_real": True,
                    "note": None, "fetched_at": lv["at"],
                })
                return

            rows = E.candles_for(pair, tf, limit=n)
            real = E.tf_is_real(pair, tf)
            served = tf if real else E.supported_tfs(pair)[-1]
            self._json({
                "pair": pair, "tf": tf, "n": len(rows),
                "candles": rows, "data": "real_replay", "mode": "replay",
                "tf_real": served, "tf_is_real": real,
                "note": None if real else
                        f"{pair} source is daily-only — these are D1 bars",
            })
            return

        if u.path == "/api/predict":
            pair = q.get("pair", "EUR/USD")
            tf = float(q.get("tf", 1) or 1)
            min_conf = int(q.get("min_conf", 60))
            try:
                lv = get_live_bars(pair, tf)
                if lv and lv["bars"]:
                    r = E.predict(pair, tf, min_conf=min_conf,
                                  candles=lv["bars"],
                                  source="live:" + lv["src"])
                else:
                    r = E.predict(pair, tf, min_conf=min_conf)
            except Exception as e:  # never crash the UI
                self._json({"ok": False, "status": "no_setup", "dir": None,
                            "error": str(e), "reasons": ["engine_error"]}, 200)
                return
            r["live_feed"] = bool(r.get("data", "").startswith("live:"))
            r["mode"] = "live" if r["live_feed"] else "replay"
            self._json(r)
            return

        self._json({"error": "not found", "path": u.path}, 404)


# ---------------------------------------------------------------------------
# background refresher — keeps live bars warm without browser requests
# ---------------------------------------------------------------------------

def refresher():
    while True:
        try:
            p = probe_fresh()
            if p.get("any_live"):
                # warm the pair/timeframe the UI opens by default
                get_live_bars("EUR/USD", 1)
                get_live_quote("EUR/USD")
        except Exception:
            pass
        time.sleep(LIVE_TTL)


def prewarm():
    t0 = time.time()
    for pair in E.PAIR_MAP:
        for tf in (1, 5, 15, 30, 60, 240, 1440):
            try:
                E.candles_for(pair, tf, limit=320)
            except Exception:
                pass
    print(f"  prewarmed {len(E.PAIR_MAP)} historical pairs in "
          f"{time.time()-t0:.1f}s", flush=True)


def main():
    port = PORT
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    prewarm()
    p = probe_fresh()
    threading.Thread(target=refresher, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", port), H)
    print(f"Q bOt server on http://0.0.0.0:{port}", flush=True)
    print("  /api/status /api/candles /api/predict /api/quote", flush=True)
    if p.get("any_live"):
        on = [k for k in ("twelvedata", "dukascopy") if p.get(k, {}).get("usable")]
        print(f"  MODE: LIVE via {', '.join(on)}", flush=True)
    else:
        why = []
        td, dk = p.get("twelvedata", {}), p.get("dukascopy", {})
        if not td.get("reachable"):
            why.append("api.twelvedata.com unreachable")
        elif not td.get("has_key"):
            why.append("TWELVE_DATA_API_KEY not set")
        if not dk.get("reachable"):
            why.append("datafeed.dukascopy.com unreachable")
        print("  MODE: HISTORICAL REPLAY (no live feed)", flush=True)
        print(f"  why: {'; '.join(why) or 'unknown'}", flush=True)
        print("  To go live: set TWELVE_DATA_API_KEY and run this host with "
              "open outbound HTTPS.", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

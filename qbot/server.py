#!/usr/bin/env python3
"""
Q bOt · live server — serves the UI plus real-data candles and skills predictions.

  GET /                                  -> Q-bot.html
  GET /api/status                        -> engine + data provenance
  GET /api/candles?pair=EUR/USD&tf=1&n=320 -> real OHLC
  GET /api/predict?pair=EUR/USD&tf=1    -> skills-based prediction

Stdlib only (no pip install). Binds 0.0.0.0 for the preview proxy.

HONESTY: this replays REAL HISTORICAL data through a skills-based engine.
It is NOT a live market feed and NOT a broker connection. Every response
carries data="real_replay" and the source date range.
"""
import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("QBOT_PORT", "8787"))

# timeframes Q-BOT exposes, in minutes
TF = {"10s": 0, "1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240}


def provenance():
    out = {"engine": "skills-based (smc-analyst + pattern-match + fx-risk-gate)",
           "mode": "real_historical_replay",
           "live_feed": False,
           "sources": {}}
    # EURUSD M1
    p = os.path.join(ROOT, "data", "mt5", "EURUSD_m1.csv")
    if os.path.exists(p):
        out["sources"]["EUR/USD M1"] = {
            "repo": "Gianniskas/mt5-m1-bars-us500-eurusd-xauusd",
            "rows": sum(1 for _ in open(p)) - 1,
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
    return out


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True   # client navigated away — not an error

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

        if u.path == "/api/candles":
            pair = q.get("pair", "EUR/USD")
            tf = float(q.get("tf", 1) or 1)
            n = min(int(q.get("n", 320)), 2000)
            rows = E.candles_for(pair, tf, limit=n)
            real = E.tf_is_real(pair, tf)
            served = tf if real else E.supported_tfs(pair)[-1]
            self._json({"pair": pair, "tf": tf, "n": len(rows),
                        "candles": rows, "data": "real_replay",
                        # Say what the bars actually are instead of letting a
                        # daily bar masquerade as a 5-minute bar.
                        "tf_real": served, "tf_is_real": real,
                        "note": None if real else
                                f"{pair} source is daily-only — these are D1 bars"})
            return

        if u.path == "/api/predict":
            pair = q.get("pair", "EUR/USD")
            tf = float(q.get("tf", 1) or 1)
            min_conf = int(q.get("min_conf", 60))
            try:
                r = E.predict(pair, tf, min_conf=min_conf)
            except Exception as e:  # never crash the UI
                self._json({"ok": False, "status": "no_setup", "dir": None,
                            "error": str(e), "reasons": ["engine_error"]}, 200)
                return
            r["data"] = "real_replay"
            r["live_feed"] = False
            self._json(r)
            return

        self._json({"error": "not found", "path": u.path}, 404)


def prewarm():
    """Parse the 506k-row M1 file and build every aggregate once, up front.

    Without this, 84 parallel client requests race to parse the same file and
    first paint takes ~9s. With it, every request after boot is ~1.5ms.
    """
    import time
    t0 = time.time()
    for pair in E.PAIR_MAP:
        for tf in (1, 5, 15, 30, 60, 240, 1440):
            try:
                E.candles_for(pair, tf, limit=320)
            except Exception:
                pass
    print(f"  prewarmed {len(E.PAIR_MAP)} pairs in {time.time()-t0:.1f}s", flush=True)


def main():
    port = PORT
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    prewarm()
    srv = ThreadingHTTPServer(("0.0.0.0", port), H)
    print(f"Q bOt server on http://0.0.0.0:{port}", flush=True)
    print("  /api/status  /api/candles  /api/predict", flush=True)
    print("  MODE: real historical replay — NOT a live market feed", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

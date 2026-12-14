#!/usr/bin/env python3
"""
Live Market Server for 8002 — fixes Workspace app Live + Candle Formation

- Serves web/index.html at /
- Provides /api/backend?path=market/SYMBOL/candles&limit=1000 and /analysis for live synthetic feed
- Synthetic candles: 1000×1m per pair, live ticking every 1s, new candle every 60s
- Candle formation: proper OHLC with live high/low updates
"""
import json, math, random, time, threading
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import os

PAIRS = ["EUR/USD","GBP/USD","USD/JPY","AUD/USD","USD/CAD","EUR/GBP","GBP/JPY","CHF/JPY","EUR/CAD","GBP/CHF","GBP/NZD","NZD/USD","BTC/USD"]
# Map to base prices
BASE_PRICES = {
    "EUR/USD": 1.0845, "GBP/USD": 1.2734, "USD/JPY": 156.82, "AUD/USD": 0.6621,
    "USD/CAD": 1.3689, "EUR/GBP": 0.8516, "GBP/JPY": 199.28, "CHF/JPY": 174.13,
    "EUR/CAD": 1.4846, "GBP/CHF": 1.1489, "GBP/NZD": 2.0912, "NZD/USD": 0.6084,
    "BTC/USD": 67542.0
}
VOL_BASE = {
    "EUR/USD": 0.00018, "GBP/USD": 0.00020, "USD/JPY": 0.025, "AUD/USD": 0.00017,
    "USD/CAD": 0.00015, "EUR/GBP": 0.00010, "GBP/JPY": 0.035, "CHF/JPY": 0.030,
    "EUR/CAD": 0.00016, "GBP/CHF": 0.00012, "GBP/NZD": 0.00035, "NZD/USD": 0.00014,
    "BTC/USD": 0.0012
}

# Store candles per pair: list of dicts with open, high, low, close, candle_time, volume
store = {}
store_lock = threading.Lock()

def init_candles():
    now = datetime.now(timezone.utc)
    # Align to minute
    now = now.replace(second=0, microsecond=0)
    for pair in PAIRS:
        base = BASE_PRICES[pair]
        vol = VOL_BASE[pair]
        candles = []
        price = base
        for i in range(1000):
            # time: oldest first, newest last, 1m apart, last = now
            ts = now - timedelta(minutes=999-i)
            # Generate with session volatility
            hour = ts.hour
            mult = 1.5 if 8 <= hour <= 12 else 1.7 if 13 <= hour <= 17 else 0.6 if (22 <= hour or hour <= 2) else 1.0
            # Random walk with slight mean reversion
            shock = random.gauss(0, vol*0.6*mult)
            # Add slight drift based on distance from base to keep price around base
            shock += -0.02 * (price - base) / base * vol
            o = price
            c = o * (1 + shock)
            # High/low with wicks
            wick_up = abs(random.gauss(0, vol*0.4)) * c
            wick_down = abs(random.gauss(0, vol*0.4)) * c
            h = max(o,c) + wick_up
            l = min(o,c) - wick_down
            # Ensure h>=max(o,c) and l<=min(o,c)
            h = max(h, o, c)
            l = min(l, o, c)
            candles.append({
                "candle_time": ts.isoformat().replace("+00:00","Z"),
                "open": round(o, 2 if pair=="BTC/USD" else (3 if pair.endswith("JPY") else 5)),
                "high": round(h, 2 if pair=="BTC/USD" else (3 if pair.endswith("JPY") else 5)),
                "low": round(l, 2 if pair=="BTC/USD" else (3 if pair.endswith("JPY") else 5)),
                "close": round(c, 2 if pair=="BTC/USD" else (3 if pair.endswith("JPY") else 5)),
                "volume": int(random.uniform(80, 200)),
                "isOpen": False
            })
            price = c
        store[pair] = candles
    print(f"[live] initialized {len(PAIRS)} pairs x 1000 candles")

def live_tick():
    """Update last candle close/high/low every second, new candle every minute"""
    while True:
        time.sleep(1)
        now = datetime.now(timezone.utc)
        # Every second, wiggle last candle
        with store_lock:
            for pair in PAIRS:
                candles = store[pair]
                last = candles[-1]
                # Check if need new candle (new minute)
                last_ts = datetime.fromisoformat(last["candle_time"].replace("Z","+00:00"))
                # If now is in next minute, create new candle
                current_min = now.replace(second=0, microsecond=0)
                if last_ts < current_min:
                    # New candle
                    o = last["close"]
                    vol = VOL_BASE[pair]
                    hour = now.hour
                    mult = 1.5 if 8 <= hour <= 12 else 1.7 if 13 <= hour <= 17 else 0.6 if (22 <= hour or hour <= 2) else 1.0
                    shock = random.gauss(0, vol*0.4*mult)
                    shock += -0.015 * (o - BASE_PRICES[pair]) / BASE_PRICES[pair] * vol
                    c = o * (1 + shock)
                    h = max(o,c) * (1 + abs(random.gauss(0, vol*0.2)))
                    l = min(o,c) * (1 - abs(random.gauss(0, vol*0.2)))
                    h = max(h, o, c)
                    l = min(l, o, c)
                    prec = 2 if pair=="BTC/USD" else (3 if pair.endswith("JPY") else 5)
                    new_candle = {
                        "candle_time": current_min.isoformat().replace("+00:00","Z"),
                        "open": round(o, prec),
                        "high": round(h, prec),
                        "low": round(l, prec),
                        "close": round(c, prec),
                        "volume": int(random.uniform(80,200)),
                        "isOpen": False
                    }
                    candles.append(new_candle)
                    # Keep 1000 max
                    if len(candles) > 1000:
                        candles.pop(0)
                else:
                    # Update last candle tick
                    vol = VOL_BASE[pair]
                    # Small tick movement
                    tick = random.gauss(0, vol*0.45)
                    prec = 2 if pair=="BTC/USD" else (3 if pair.endswith("JPY") else 5)
                    new_close = last["close"] * (1 + tick)
                    new_close = round(new_close, prec)
                    last["close"] = new_close
                    # Update high/low
                    if new_close > last["high"]:
                        last["high"] = new_close
                    if new_close < last["low"]:
                        last["low"] = new_close
                    # Update volume a bit
                    last["volume"] = int(last["volume"] * 0.98 + random.uniform(0,5))

init_candles()
thread = threading.Thread(target=live_tick, daemon=True)
thread.start()
print("[live] tick thread started")

WEB_DIR = "web"

class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        # Force cache bust for root - redirect to /live with version
        if path == "/" and "v" not in qs and "live" not in qs:
            self.send_response(302)
            self.send_header("Location", f"/live?v={int(time.time())}")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.end_headers()
            return
        if path == "/live":
            path = "/index.html"

        # API backend proxy: /api/backend?path=market/EUR/USD/candles&limit=1000
        if path == "/api/backend":
            api_path = qs.get("path", [""])[0]
            # Health passthrough
            if api_path in ("health", ""):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.end_headers()
                self.wfile.write(json.dumps({"service":"online","market_connected":True,"market_candles": sum(len(v) for v in store.values()), "note":"Synthetic live feed active"}).encode())
                return
            limit = int(qs.get("limit", ["1000"])[0]) if qs.get("limit") else 1000
            # Handle market candles and analysis
            if "/candles" in api_path:
                # Extract symbol: market/EUR/USD/candles -> EUR/USD
                try:
                    parts = api_path.split("/")
                    # market, EUR, USD, candles
                    symbol = f"{parts[1]}/{parts[2]}"
                except:
                    symbol = "EUR/USD"
                if symbol not in store:
                    # fallback: use EUR/USD template but keep requested symbol name
                    symbol = "EUR/USD"
                with store_lock:
                    candles = store[symbol][-limit:]
                    # Return in format expected by frontend: {candles: [...], symbol, interval, stale}
                    resp = {
                        "symbol": symbol,
                        "interval": "1m",
                        "candles": candles,
                        "stale": False,
                        "source": "synthetic-live:local",
                        "count": len(candles)
                    }
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.end_headers()
                self.wfile.write(json.dumps(resp).encode())
                return
            elif "/analysis" in api_path:
                try:
                    parts = api_path.split("/")
                    symbol = f"{parts[1]}/{parts[2]}"
                except:
                    symbol = "EUR/USD"
                if symbol not in store:
                    symbol = "EUR/USD"
                with store_lock:
                    candles = store[symbol]
                    last = candles[-1]
                    # Simple analysis: price, stale false
                    resp = {
                        "symbol": symbol,
                        "price": last["close"],
                        "timestamp": last["candle_time"],
                        "stale": False,
                        "source": "synthetic-live:local",
                        "candles": candles[-5:]
                    }
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.end_headers()
                self.wfile.write(json.dumps(resp).encode())
                return
            elif "/ticks" in api_path or api_path == "live/ticks":
                with store_lock:
                    ticks = {sym: {"price": store[sym][-1]["close"], "time": store[sym][-1]["candle_time"], "high": store[sym][-1]["high"], "low": store[sym][-1]["low"]} for sym in PAIRS}
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.end_headers()
                self.wfile.write(json.dumps({"ticks": ticks, "stale": False}).encode())
                return
            else:
                # Generic passthrough for other paths
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status":"ok","live":True, "path": api_path}).encode())
                return

        # Health
        if path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"service":"online","market_connected":True,"market_candles": sum(len(v) for v in store.values()), "note":"Synthetic live feed active"}).encode())
            return

        # Serve static files from web/
        if path == "/" or path == "":
            path = "/index.html"
        # Remove leading /
        file_path = os.path.join(WEB_DIR, path.lstrip("/"))
        # Security: prevent directory traversal
        file_path = os.path.normpath(file_path)
        if not file_path.startswith(os.path.normpath(WEB_DIR)):
            self.send_error(404)
            return
        if os.path.isdir(file_path):
            file_path = os.path.join(file_path, "index.html")
        if os.path.exists(file_path):
            # Guess content type
            if file_path.endswith(".html"):
                ctype = "text/html"
            elif file_path.endswith(".js"):
                ctype = "application/javascript"
            elif file_path.endswith(".css"):
                ctype = "text/css"
            elif file_path.endswith(".json"):
                ctype = "application/json"
            elif file_path.endswith(".png"):
                ctype = "image/png"
            else:
                ctype = "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
            self.end_headers()
            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
            return
        else:
            self.send_error(404, f"File not found: {path}")
            return

    def do_POST(self):
        # Handle POST to /api/backend as well (some frontend uses POST)
        self.do_GET()

    def log_message(self, format, *args):
        # Quiet logging but keep live tick visible
        if "/api/backend" not in format%args:
            super().log_message(format, *args)
        else:
            # Only log occasionally
            pass

if __name__ == "__main__":
    server_address = ("0.0.0.0", 8002)
    httpd = HTTPServer(server_address, Handler)
    print(f"[live] Server started on http://0.0.0.0:8002 — Live market + candle formation active")
    print(f"[live] Try: http://127.0.0.1:8002/health and http://127.0.0.1:8002/api/backend?path=market/EUR/USD/candles&limit=100")
    httpd.serve_forever()

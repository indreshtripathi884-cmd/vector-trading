"""
Live market-data adapters for Q bOt.

Two providers, tried in order:

  1. Twelve Data  — REST JSON, needs an API key (free tier: 8 req/min).
                    Best for streaming-ish intraday bars.
  2. Dukascopy    — public historical/tick feed, no key.
                    Best for deep M1 history.

Both are optional. `probe()` reports reachability, and every consumer
falls back to the historical replay in engine.py when a feed is down, so
the app never shows a blank chart and never invents a price.

IMPORTANT: this module is written to be run where the internet is open.
In a sandbox that only egresses to github.com / pypi.org / npmjs.org the
TLS handshake to these hosts is reset (verified: TCP connects, then
SSL_ERROR_SYSCALL), so probe() returns False and the app stays on replay.
That is a network fact, not a design choice.
"""

from __future__ import annotations

import json
import os
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------

TWELVE_KEY = os.environ.get("TWELVE_DATA_API_KEY", "").strip()
TWELVE_BASE = "https://api.twelvedata.com"
DUKAS_BASE = "https://datafeed.dukascopy.com"

# Q-BOT's 12 pairs -> provider symbols
TD_SYMBOL = {
    "EUR/USD": "EUR/USD", "GBP/USD": "GBP/USD", "USD/JPY": "USD/JPY",
    "AUD/USD": "AUD/USD", "USD/CAD": "USD/CAD", "EUR/GBP": "EUR/GBP",
    "GBP/JPY": "GBP/JPY", "CHF/JPY": "CHF/JPY", "EUR/CAD": "EUR/CAD",
    "GBP/CHF": "GBP/CHF", "GBP/NZD": "GBP/NZD", "NZD/USD": "NZD/USD",
}
# Dukascopy uses concatenated symbols
DK_SYMBOL = {k: v.replace("/", "") for k, v in TD_SYMBOL.items()}

# Q-BOT timeframe (minutes) -> Twelve Data interval label
TD_INTERVAL = {
    1: "1min", 5: "5min", 15: "15min", 30: "30min",
    60: "1h", 240: "4h", 1440: "1day",
}

TIMEOUT = 8
UA = "Mozilla/5.0 (compatible; QbOt/1.0; +https://github.com/indreshtripathi884-cmd/vector-trading)"


# ---------------------------------------------------------------------------
# low-level http
# ---------------------------------------------------------------------------

def _get(url, timeout=TIMEOUT):
    """GET url -> bytes. Raises on any network/HTTP failure."""
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json,*/*"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.read()


def _get_json(url, timeout=TIMEOUT):
    return json.loads(_get(url, timeout).decode("utf-8", "replace"))


# ---------------------------------------------------------------------------
# reachability
# ---------------------------------------------------------------------------

_PROBE_CACHE = {}


def host_reachable(host, port=443, timeout=4):
    """True only if a real TLS handshake completes.

    A bare TCP connect is NOT enough — in a filtered sandbox the SYN is
    accepted and the connection is then reset during the ClientHello, which
    is exactly how the market-data hosts fail here. So we require the
    handshake itself to succeed.
    """
    cached = _PROBE_CACHE.get(host)
    if cached and time.time() - cached[0] < 60:
        return cached[1]
    ok = False
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as s:
                ok = s.version() is not None
    except Exception:
        ok = False
    _PROBE_CACHE[host] = (time.time(), ok)
    return ok


def probe(timeout=4):
    """Report which live feeds are reachable right now."""
    out = {
        "twelvedata": {
            "reachable": host_reachable("api.twelvedata.com", timeout=timeout),
            "has_key": bool(TWELVE_KEY),
            "key_source": "TWELVE_DATA_API_KEY" if TWELVE_KEY else None,
        },
        "dukascopy": {
            "reachable": host_reachable("datafeed.dukascopy.com", timeout=timeout),
            "has_key": False,
            "key_source": None,
        },
    }
    for name in ("twelvedata", "dukascopy"):
        r = out[name]
        # a feed is only usable if reachable AND (keyless or keyed)
        r["usable"] = r["reachable"] and (r["has_key"] or name == "dukascopy")
    out["any_live"] = any(v["usable"] for v in out.values()
                          if isinstance(v, dict) and "usable" in v)
    return out


# ---------------------------------------------------------------------------
# Twelve Data
# ---------------------------------------------------------------------------

def twelvedata_bars(pair, tf_minutes, limit=5000):
    """Return [{t,o,h,l,c,v}] (t = epoch ms) from Twelve Data, or raise."""
    if not TWELVE_KEY:
        raise RuntimeError("TWELVE_DATA_API_KEY not set")
    sym = TD_SYMBOL.get(pair)
    if not sym:
        raise ValueError(f"unknown pair {pair}")
    iv = TD_INTERVAL.get(int(tf_minutes))
    if not iv:
        raise ValueError(f"unsupported timeframe {tf_minutes}")
    q = urllib.parse.urlencode({
        "symbol": sym, "interval": iv, "outputsize": min(limit, 5000),
        "apikey": TWELVE_KEY, "format": "json", "timezone": "UTC",
    })
    j = _get_json(f"{TWELVE_BASE}/time_series?{q}")
    if j.get("status") == "error" or "values" not in j:
        raise RuntimeError(f"twelvedata: {j.get('message') or j.get('code') or 'error'}")
    out = []
    for row in j["values"]:
        # Twelve Data returns newest-first
        dt = row.get("datetime", "")
        try:
            ts = datetime.strptime(dt, "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=timezone.utc)
        except ValueError:
            try:
                ts = datetime.strptime(dt[:10], "%Y-%m-%d").replace(
                    tzinfo=timezone.utc)
            except ValueError:
                continue
        out.append({
            "t": int(ts.timestamp() * 1000),
            "o": float(row["open"]), "h": float(row["high"]),
            "l": float(row["low"]), "c": float(row["close"]),
            "v": float(row.get("volume") or 0),
        })
    out.reverse()  # oldest-first, matching engine.py convention
    if not out:
        raise RuntimeError("twelvedata: empty series")
    return out


def twelvedata_quote(pair):
    """Latest price only — one credit, cheap enough to poll."""
    if not TWELVE_KEY:
        raise RuntimeError("TWELVE_DATA_API_KEY not set")
    sym = TD_SYMBOL.get(pair)
    q = urllib.parse.urlencode({"symbol": sym, "apikey": TWELVE_KEY,
                                "format": "json"})
    j = _get_json(f"{TWELVE_BASE}/price?{q}")
    if j.get("status") == "error" or "price" not in j:
        raise RuntimeError(f"twelvedata: {j.get('message') or 'error'}")
    return float(j["price"])


# ---------------------------------------------------------------------------
# Dukascopy
# ---------------------------------------------------------------------------

def dukascopy_bars(pair, year, month, day, hour=0):
    """One hour of tick-agggregated bars from Dukascopy's public feed.

    Format observed historically:
      https://datafeed.dukascopy.com/datafeed/EURUSD/2024/01/15/00H.html
    Body is a JS array literal: [{t:..,o:..,h:..,l:..,c:..,v:..},...]
    We parse it defensively — if the shape changes, raise rather than guess.
    """
    sym = DK_SYMBOL.get(pair)
    if not sym:
        raise ValueError(f"unknown pair {pair}")
    url = (f"{DUKAS_BASE}/datafeed/{sym}/{year:04d}/{month:02d}/"
           f"{day:02d}/{hour:02d}H.html")
    body = _get(url).decode("utf-8", "replace").strip()
    start, end = body.find("["), body.rfind("]")
    if start < 0 or end <= start:
        raise RuntimeError("dukascopy: unexpected body shape")
    arr = json.loads(body[start:end + 1])
    out = []
    for r in arr:
        if not isinstance(r, dict) or "c" not in r:
            continue
        t = r.get("t", 0)
        # Dukascopy timestamps are epoch ms (sometimes s) — normalise to ms
        if t < 10 ** 11:
            t *= 1000
        out.append({"t": int(t), "o": float(r.get("o", r["c"])),
                    "h": float(r.get("h", r["c"])), "l": float(r.get("l", r["c"])),
                    "c": float(r["c"]), "v": float(r.get("v", 0) or 0)})
    if not out:
        raise RuntimeError("dukascopy: no rows")
    out.sort(key=lambda r: r["t"])
    return out


def dukascopy_recent(pair, hours=6):
    """Most recent `hours` hours of bars, walking back from now (UTC)."""
    now = datetime.now(timezone.utc)
    rows = []
    for back in range(hours):
        ts = datetime(now.year, now.month, now.day, now.hour,
                      tzinfo=timezone.utc)
        from datetime import timedelta
        ts = ts - timedelta(hours=back)
        try:
            rows = dukascopy_bars(pair, ts.year, ts.month, ts.day, ts.hour) + rows
        except Exception:
            continue
    if not rows:
        raise RuntimeError("dukascopy: no recent data")
    # de-duplicate on timestamp
    seen, out = set(), []
    for r in rows:
        if r["t"] in seen:
            continue
        seen.add(r["t"])
        out.append(r)
    return out


# ---------------------------------------------------------------------------
# unified accessor
# ---------------------------------------------------------------------------

def live_bars(pair, tf_minutes, limit=5000):
    """Best available live bars. Raises if no live feed works.

    Order: Twelve Data (if keyed+reachable) -> Dukascopy (if reachable).
    The caller decides whether to fall back to historical replay.
    """
    p = probe()
    errors = []
    if p["twelvedata"]["usable"]:
        try:
            return twelvedata_bars(pair, tf_minutes, limit), "twelvedata"
        except Exception as e:
            errors.append(f"twelvedata: {e}")
    if p["dukascopy"]["usable"]:
        try:
            return dukascopy_recent(pair, hours=max(2, int(tf_minutes / 30) + 2)), \
                   "dukascopy"
        except Exception as e:
            errors.append(f"dukascopy: {e}")
    raise RuntimeError("; ".join(errors) or "no live feed reachable")


def live_quote(pair):
    """Latest mid price from any usable feed. Raises if none."""
    p = probe()
    errors = []
    if p["twelvedata"]["usable"]:
        try:
            return twelvedata_quote(pair), "twelvedata"
        except Exception as e:
            errors.append(f"twelvedata: {e}")
    if p["dukascopy"]["usable"]:
        try:
            rows = dukascopy_recent(pair, hours=1)
            return rows[-1]["c"], "dukascopy"
        except Exception as e:
            errors.append(f"dukascopy: {e}")
    raise RuntimeError("; ".join(errors) or "no live quote reachable")


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
    for pair in ("EUR/USD", "GBP/USD"):
        try:
            q, src = live_quote(pair)
            print(f"  {pair} live quote = {q}  (via {src})")
        except Exception as e:
            print(f"  {pair} live quote FAILED: {e}")

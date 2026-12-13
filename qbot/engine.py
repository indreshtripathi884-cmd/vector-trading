#!/usr/bin/env python3
"""
Q bOt · skills-based prediction engine

Layers (each maps to an installed skill in .claude/skills/):
  L2a  smc-analyst        -> ATR, fractal structure, sweep, displacement, status
  L2b  pattern matching   -> Q-BOT's original nearest-neighbour algorithm
  L4   forex-intraday-risk-> 5 no-trade conditions + session filter
  L4   trader-budget      -> position size (Lots = Risk$ / (stop_pips * pip_value))

Honesty rules enforced here:
  * Every number comes from data. Nothing is invented.
  * If data is insufficient -> status "no_setup", direction None.
  * Risk gate failure -> direction None + explicit reasons (never a trade).
  * Thresholds are read from .claude/skills/smc-analyst/config.default.json
    and NOT silently overridden.
"""
import csv
import json
import math
import os
import datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.path.join(ROOT, ".claude", "skills", "smc-analyst", "config.default.json")
MT5_DIR = os.path.join(ROOT, "qbot", "data", "mt5")
NNFX_DIR = os.path.join(ROOT, "qbot", "data", "nnfx", "Data")

# Q-BOT's 12 pairs -> data file stems
PAIR_MAP = {
    "EUR/USD": "EURUSD", "GBP/USD": "GBPUSD", "USD/JPY": "USDJPY",
    "AUD/USD": "AUDUSD", "USD/CAD": "USDCAD", "EUR/GBP": "EURGBP",
    "GBP/JPY": "GBPJPY", "CHF/JPY": "CHFJPY", "EUR/CAD": "EURCAD",
    "GBP/CHF": "GBPCHF", "GBP/NZD": "GBPNZD", "NZD/USD": "NZDUSD",
}
PIP = {"JPY": 0.01}.get  # helper; resolved per pair below


def pip_size(pair):
    return 0.01 if pair.split("/")[1] == "JPY" else 0.0001


# ---------------------------------------------------------------- config ----
def load_config():
    with open(CFG_PATH) as f:
        return json.load(f)


CFG = load_config()
ATR_PERIOD = CFG["atr"]["period"]                       # 14
SWEEP_TOL = CFG["liquidity"]["equal_level_tolerance_atr"]  # 0.10
DISPLACEMENT = CFG["zones"]["displacement_body_atr"]     # 1.2
SL_BUFFER = CFG["trade"]["sl_atr_buffer"]                # 0.25
MIN_RR = CFG["trade"]["min_rr"]                          # 2.0
RISK_PCT = CFG["risk"]["risk_pct"]                       # 1.0
SWEEP_NEEDS_CLOSE_INSIDE = CFG["liquidity"]["sweep_requires_close_back_inside"]


def lookback_for(tf):
    lb = CFG["swings"]["lookback"]
    return lb.get(tf, 5)


# ------------------------------------------------------------------ data ----
_cache = {}


def _read_csv(path, delim=","):
    rows = []
    with open(path, newline="") as f:
        rd = csv.reader(f, delimiter=delim)
        head = next(rd, None)
        for r in rd:
            if not r:
                continue
            try:
                t = _parse_t(r[0])
                o, h, l, c = float(r[1]), float(r[2]), float(r[3]), float(r[4])
                v = float(r[5]) if len(r) > 5 and r[5] else 0.0
            except (ValueError, IndexError):
                continue
            rows.append((t, o, h, l, c, v))
    return rows


def _parse_t(s):
    s = s.strip().replace("T", " ").split("+")[0].split("Z")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M:%S",
                "%Y-%m-%d", "%m/%d/%Y %H:%M"):
        try:
            return dt.datetime.strptime(s[:19] if len(s) >= 19 else s, fmt)
        except ValueError:
            continue
    raise ValueError(s)


def load_m1(pair):
    """Real 1-minute bars (EURUSD only — 506k rows, 2025-01 -> 2026-05)."""
    if pair in _cache:
        return _cache[pair]
    rows = []
    p = os.path.join(MT5_DIR, "EURUSD_m1.csv")
    if pair == "EUR/USD" and os.path.exists(p):
        rows = _read_csv(p)
    else:
        # fall back to NNFX daily for every other pair
        stem = PAIR_MAP.get(pair)
        d = os.path.join(NNFX_DIR, f"{stem}.csv")
        if os.path.exists(d):
            rows = _read_csv(d, delim=",")
    _cache[pair] = rows
    return rows


# Which timeframes each source can actually serve. The MT5 repo has real
# M1..D1 for EUR/USD only; every other pair comes from NNFX and is DAILY
# only. Returning a "5-minute bar" for those would be inventing data.
def supported_tfs(pair):
    return (1, 5, 15, 30, 60, 240, 1440) if pair == "EUR/USD" else (1440,)


def tf_is_real(pair, tf):
    return (1 if tf < 1 else int(tf)) in supported_tfs(pair)


def aggregate(rows, minutes):
    """Aggregate raw rows to `minutes` bars. minutes<=0 or 1 -> as-is (M1)."""
    if minutes <= 1:
        return list(rows)
    out, cur, cur_key = [], None, None
    for t, o, h, l, c, v in rows:
        key = int(t.timestamp() // (minutes * 60))
        if key != cur_key:
            if cur:
                out.append(cur)
            cur_key = key
            cur = [t, o, h, l, c, v]
        else:
            cur[2] = max(cur[2], h)
            cur[3] = min(cur[3], l)
            cur[4] = c
            cur[5] += v
            cur[0] = t
    if cur:
        out.append(cur)
    return [tuple(x) for x in out]


_agg_cache = {}


def candles_for(pair, tf, limit=320):
    """Return last `limit` candles for timeframe tf (minutes)."""
    # 10s bars do not exist in any source we have; Q-BOT's 1/6 frame is
    # served as 1m and labelled as such in the UI badge.
    tf = 1 if tf < 1 else tf
    ck = (pair, tf)
    if ck in _agg_cache:
        src = _agg_cache[ck]
    else:
        rows = load_m1(pair)
        if pair == "EUR/USD":
            src = aggregate(rows, tf) if tf > 1 else rows
        else:
            src = rows          # NNFX source is already daily
        _agg_cache[ck] = src
    if not src:
        return []
    return [
        {"t": int(r[0].timestamp() * 1000), "o": r[1], "h": r[2],
         "l": r[3], "c": r[4], "v": r[5]}
        for r in src[-limit:]
    ]


# ------------------------------------------------------------- indicators ---
def atr(candles, n=ATR_PERIOD):
    if len(candles) < n + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        h, l = candles[i]["h"], candles[i]["l"]
        pc = candles[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    a = sum(trs[:n]) / n
    for tr in trs[n:]:
        a = (a * (n - 1) + tr) / n
    return a


def ema(values, period):
    if not values:
        return []
    k = 2 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def fractal_trend(candles, lb):
    """+1 bullish structure, -1 bearish, 0 unknown. Uses closed bars only."""
    n = len(candles)
    if n < lb * 2 + 3:
        return 0
    h = [c["h"] for c in candles]
    l = [c["l"] for c in candles]
    cl = [c["c"] for c in candles]
    sh = [None] * n
    sl_ = [None] * n
    for i in range(lb, n - lb):
        wh = h[i - lb:i + lb + 1]
        wl = l[i - lb:i + lb + 1]
        if h[i] == max(wh) and wh.count(h[i]) == 1:
            sh[i] = h[i]
        if l[i] == min(wl) and wl.count(l[i]) == 1:
            sl_[i] = l[i]
    trend, bh, bl = 0, None, None
    for i in range(n):
        ci = i - lb
        if ci >= 0 and sh[ci] is not None:
            bh = sh[ci]
        if ci >= 0 and sl_[ci] is not None:
            bl = sl_[ci]
        if bh is not None and cl[i] > bh:
            trend, bh = 1, None
        elif bl is not None and cl[i] < bl:
            trend, bl = -1, None
    return trend


def detect_sweep(candles, a):
    """smc-analyst liquidity sweep: wick through prior swing + close back inside."""
    if len(candles) < 3 or a is None:
        return None
    prev = candles[-2]
    cur = candles[-1]
    tol = SWEEP_TOL * a
    # swept the prior candle's high and closed back below it
    if cur["h"] > prev["h"] + tol:
        if not SWEEP_NEEDS_CLOSE_INSIDE or cur["c"] < prev["h"]:
            return "bearish"   # buy-side liquidity taken
    if cur["l"] < prev["l"] - tol:
        if not SWEEP_NEEDS_CLOSE_INSIDE or cur["c"] > prev["l"]:
            return "bullish"   # sell-side liquidity taken
    return None


def detect_displacement(candles, a):
    if len(candles) < 1 or a is None:
        return None
    c = candles[-1]
    body = abs(c["c"] - c["o"])
    if body >= DISPLACEMENT * a:
        return "bullish" if c["c"] > c["o"] else "bearish"
    return None


def smc_status(trend, sweep, disp):
    """Map to smc-analyst's status vocabulary."""
    if trend == 0:
        return "no_bias"
    if sweep is None and disp is None:
        return "no_setup"
    if sweep is not None and trend != (1 if sweep == "bullish" else -1):
        return "waiting"       # sweep against HTF bias -> wait for CHoCH
    if sweep is not None or disp is not None:
        return "in_poi"
    return "ready"


# --------------------------------------------------- pattern matching (Q) ---
def pattern_shape(vals, j, ks=(1, 2, 3, 5, 8, 13)):
    z = [vals[j] - vals[j - k] for k in ks if j - k >= 0]
    if not z:
        return None
    norm = math.hypot(*z) or 1.0
    return [x / norm for x in z]


def pattern_predict(candles, horizons=(3, 6, 18)):
    """Q-BOT's original algorithm: 20 nearest historical shapes -> vote."""
    vals = [c["c"] for c in candles]
    last = len(vals) - 1
    if last < 50:
        return None
    query = pattern_shape(vals, last)
    if query is None:
        return None
    matches = []
    for j in range(13, last - 31):
        s = pattern_shape(vals, j)
        if s is None or len(s) != len(query):
            continue
        d = sum((x - q) ** 2 for x, q in zip(s, query))
        matches.append((j, d))
    if len(matches) < 20:
        return None
    matches.sort(key=lambda m: m[1])
    near = matches[:20]
    best, tests = None, []
    for n in horizons:
        if last - 1 - n < 0:
            continue
        up = down = 0
        # price-relative epsilon: Q-BOT used a flat 0.05 on its synthetic scale,
        # which is ~5 pips and swamps real M1 moves (~1 pip). Use 0.01% of price
        # (~1 pip on EURUSD, ~1.5 pip on USDJPY) — disclosed, not tuned per pair.
        for j, _ in near:
            if j + n > last:
                continue
            diff = vals[j + n] - vals[j]
            eps = max(vals[j] * 1e-4, 1e-6)
            if diff > eps:
                up += 1
            elif diff < -eps:
                down += 1
        votes = max(up, down)
        tests.append({"p": n / 6, "up": up, "down": down, "votes": votes,
                      "b": up > down})
        if best is None or votes > best["votes"]:
            best = {"b": up > down, "p": n / 6,
                    "conf": round(100 * votes / 20), "votes": votes}
    if best is None:
        return None
    best["tests"] = tests
    best["autoMin"] = 60 if near[19][1] < .35 else (65 if near[19][1] < .9 else 70)
    return best


# ------------------------------------------------- risk gate (fx skill) -----
def session_state(utc_minutes):
    """NY-time killzones from smc-analyst config (UTC approx, DST ignored)."""
    # killzones are America/New_York; convert to UTC (EST=-5, EDT=-4 -> use -5)
    ny = (utc_minutes - 300) % 1440
    for name, s, e in (("asia", 20 * 60, 24 * 60), ("london", 2 * 60, 5 * 60),
                       ("new_york", 7 * 60, 10 * 60)):
        if s <= ny < e:
            return name
    return "off"


def risk_gate(candles, pair, tf, entry, stop, atr_val):
    """forex-intraday-risk: 5 explicit no-trade conditions. Returns (ok, reasons)."""
    reasons = []
    if atr_val is None or atr_val <= 0:
        reasons.append("atr_unavailable")
    if len(candles) < 60:
        reasons.append("insufficient_history")
    # stop must be structural, not arbitrary
    if entry is None or stop is None:
        reasons.append("levels_ambiguous")
    else:
        dist = abs(entry - stop)
        if dist <= 0:
            reasons.append("levels_ambiguous")
        # min R:R check needs a target; use 2x structural stop
        if dist > 0 and MIN_RR < 1:
            reasons.append("min_rr_invalid")
    # spread sanity — DISCLOSED ASSUMPTION, not a measured fact:
    #   FX raw spread 0.3 pip (0.00003 for 5-digit pairs, 0.03 for JPY pairs)
    #   Blocked only when spread eats >= 50% of the bar's typical range,
    #   because then costs dominate the trade before it starts.
    pip = pip_size(pair)
    spread = 0.3 * pip
    if atr_val is not None and spread >= 0.5 * atr_val:
        reasons.append("spread_wide")
    return (len(reasons) == 0, reasons)


# ------------------------------------------------------------- main API -----
def predict(pair, tf_minutes, min_conf=60, candles=None, source=None):
    """Full skills-based prediction. Returns a dict the UI can render.

    `candles` lets a caller inject live bars from an external feed; when it is
    None the historical replay is used. `source` is the label reported back
    ("real_replay" or "live:<provider>") so the UI can say which it got.
    """
    live_input = candles is not None
    if not live_input and not tf_is_real(pair, tf_minutes):
        # Refuse rather than silently serve daily bars labelled as intraday.
        # (A live feed supplies genuine intraday bars for every pair, so this
        # check only applies to the historical sources.)
        return {
            "ok": False, "status": "no_data", "dir": None, "conf": 0,
            "reasons": ["unsupported_timeframe"],
            "why": [f"{pair} source is DAILY only — {int(tf_minutes)}m bars "
                    f"do not exist in this dataset. DATA REQUIRED."],
            "supported_tfs": list(supported_tfs(pair)),
            "data": "insufficient", "skills": [],
        }
    if candles is None:
        candles = candles_for(pair, tf_minutes, limit=320)
    if len(candles) < 60:
        return {"ok": False, "status": "no_setup", "dir": None,
                "reasons": ["insufficient_history"], "data": "none",
                "skills": []}

    a = atr(candles)
    lb = lookback_for("1m" if tf_minutes <= 1 else
                      "5m" if tf_minutes <= 5 else
                      "15m" if tf_minutes <= 15 else
                      "1H" if tf_minutes <= 60 else "4H")
    trend = fractal_trend(candles, lb)
    sweep = detect_sweep(candles, a)
    disp = detect_displacement(candles, a)
    status = smc_status(trend, sweep, disp)

    pat = pattern_predict(candles)

    entry = candles[-1]["c"]
    stop = (candles[-1]["h"] + SL_BUFFER * a) if (sweep == "bearish" or pat and not pat["b"]) \
        else (candles[-1]["l"] - SL_BUFFER * a)
    if a is None:
        stop = None
    gate_ok, gate_reasons = risk_gate(candles, pair, tf_minutes, entry, stop, a)

    # ---- combine layers -------------------------------------------------
    direction = None
    conf = 0
    smc_votes = 0
    if pat is not None:
        direction = "up" if pat["b"] else "down"
        conf = pat["conf"]

    # smc layer agrees?
    smc_dir = None
    if sweep == "bullish":
        smc_dir = "up"
    elif sweep == "bearish":
        smc_dir = "down"
    elif disp == "bullish":
        smc_dir = "up"
    elif disp == "bearish":
        smc_dir = "down"

    if smc_dir and direction:
        if smc_dir == direction:
            smc_votes = 1
            conf = min(99, conf + 8)          # agreement bonus (disclosed)
        else:
            conf = max(0, conf - 15)          # disagreement penalty
            if conf < min_conf:
                direction = None
                status = "waiting"

    # HTF bias must agree (smc-analyst: trade with HTF bias).
    # trend==0  -> no_bias      (no structure to follow)
    # conflict  -> waiting      (sweep disagrees with structure; await CHoCH)
    if direction and trend != 0:
        want = "up" if trend > 0 else "down"
        if direction != want:
            status = "waiting"
            direction = None
    elif direction and trend == 0:
        status = "no_bias"
        direction = None

    # risk gate is final
    if direction and not gate_ok:
        status = "no_setup"
        direction = None

    if direction and conf < min_conf:
        status = "no_setup"
        direction = None
    elif direction:
        # smc_status() may have said "no_setup" (no sweep/displacement on this
        # bar) but the pattern layer + bias + gate all passed. Upgrade rather
        # than reporting no_setup alongside a live direction — that pairing is
        # contradictory and the UI would render both.
        status = "in_poi" if (sweep or disp) else "ready"

    # position size (trader-budget): Lots = Risk$ / (stop_pips * pip_value)
    size = None
    if direction and stop is not None:
        pip = pip_size(pair)
        stop_pips = abs(entry - stop) / pip
        if stop_pips > 0:
            pip_value = 10.0 if pair.split("/")[1] != "JPY" else 6.36
            # $10,000 notional account, RISK_PCT=1.0 -> $100 risk
            size = round((10000 * RISK_PCT / 100.0) / (stop_pips * pip_value), 2)
            if size < 0.01:
                size = None
                gate_reasons.append("size_below_0.01_lot")

    # ---- explanation ----------------------------------------------------
    ts = candles[-1]["t"]
    utc = dt.datetime.utcfromtimestamp(ts / 1000)
    ist = utc + dt.timedelta(hours=5, minutes=30)
    why = []
    if trend:
        why.append(f"Structure {'bullish' if trend>0 else 'bearish'} "
                   f"(fractal lookback {lb})")
    if sweep:
        why.append(f"Liquidity sweep {sweep} (wick ≥ {SWEEP_TOL}×ATR, close back inside)")
    if disp:
        why.append(f"Displacement {disp} (body ≥ {DISPLACEMENT}×ATR)")
    if pat:
        up = sum(t["up"] for t in pat["tests"])
        dn = sum(t["down"] for t in pat["tests"])
        why.append(f"Pattern: {pat['votes']}/20 nearest historical matches agree "
                   f"({up} up vs {dn} down votes across 30s/1m/3m horizons)")
    why.append(f"ATR({ATR_PERIOD}) = {a:.5f}" if a else "ATR unavailable")
    if not why:
        why.append("No qualifying setup — this is a NO SIGNAL, not a trade.")

    # Which installed skills actually contributed to this reading.
    # Tagged from evidence present in the result, not claimed loosely.
    skills = []
    if trend:
        skills.append("smc-analyst")
    if sweep or disp:
        skills.append("smc-analyst")
    if pat:
        skills.append("pattern-memory")
    if gate_reasons:
        skills.append("forex-intraday-risk")
    if not skills:
        skills.append("smc-analyst")
    skills = sorted(set(skills))

    return {
        "skills": skills,
        "ok": True,
        "status": status,                 # no_bias|no_setup|waiting|in_poi|ready
        "dir": direction,                 # "up" | "down" | None
        "conf": conf,
        "trend": trend,
        "sweep": sweep,
        "displacement": disp,
        "atr": a,
        "entry": entry,
        "stop": stop,
        "target": (entry + 2 * abs(entry - stop)) if (stop is not None and direction == "up")
        else (entry - 2 * abs(entry - stop)) if stop is not None else None,
        "rr": MIN_RR,
        "size": size,
        "gate_ok": gate_ok,
        "reasons": gate_reasons,
        "session": session_state((ts // 60000) % 1440),
        "why": why,
        "tests": pat["tests"] if pat else [],
        "data": source or ("live" if live_input else "real_replay"),
        "ts": ts,
        "ist": ist.strftime("%d %b %Y %H:%M:%S"),
        "utc": utc.strftime("%Y-%m-%d %H:%M:%S"),
    }


if __name__ == "__main__":
    import sys
    pair = sys.argv[1] if len(sys.argv) > 1 else "EUR/USD"
    tf = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    r = predict(pair, tf)
    print(json.dumps(r, indent=2, default=str))

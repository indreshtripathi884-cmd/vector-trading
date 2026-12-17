
"""Repeated Candle 4+ Predictor Skill — Auto-generated from Jan-Nov 2026 100% patterns"""
import json, pathlib
DATA_PATH = pathlib.Path(__file__).parent.parent / "data" / "SKILL_REPEATED_CANDLE_4PLUS_100PCT.json"
_lookup = None

def load_patterns():
    global _lookup
    if _lookup is None:
        data=json.loads(DATA_PATH.read_text())
        _lookup={}
        for pat in data["patterns"]:
            key=f"{pat['pair']}:{pat['candle_str']}"
            _lookup[key] = pat
    return _lookup

def predict(pair, ohlc_tuple):
    """
    pair: EURUSD/GBPUSD/USDJPY
    ohlc_tuple: (o,h,l,c) rounded to 5 decimals (JPY 3)
    Returns: {"predicted_direction": "UP"/"DOWN", "confidence":100, "formed_count":N, "note": "..."} or None if not found
    """
    dec=5 if "JPY" not in pair else 3
    key_ohlc=",".join(f"{round(x,dec):.{dec}f}".rstrip('0').rstrip('.') if '.' in f"{round(x,dec)}" else str(round(x,dec)) for x in ohlc_tuple)
    # Actually use exact string as in CSV (already rounded)
    # Try to match by rounding exactly as stored
    import csv
    # Simpler: round as stored: 5 decimals for EUR/GBP
    if "JPY" in pair:
        key_str=f"{ohlc_tuple[0]:.3f},{ohlc_tuple[1]:.3f},{ohlc_tuple[2]:.3f},{ohlc_tuple[3]:.3f}"
        # Remove trailing zeros for match? In JSON we kept as float, so reconstruct
        key_str=",".join(str(round(x,3)) for x in ohlc_tuple)
    else:
        key_str=",".join(str(round(x,5)) for x in ohlc_tuple)
    lookup=load_patterns()
    # Try both exact and normalized
    for k in [f"{pair}:{key_str}", f"{pair}:{ohlc_tuple[0]},{ohlc_tuple[1]},{ohlc_tuple[2]},{ohlc_tuple[3]}"]:
        if k in lookup:
            pat=lookup[k]
            return {"predicted_direction": pat["predicted_direction"], "confidence": pat["confidence"], "formed_count": pat["formed_count"], "next_up": pat["next_up"], "next_down": pat["next_down"], "note": pat["prediction_note"], "avg_streak_min": pat["avg_streak_min"]}
    return None

def predict_next(pair, ohlc):
    return predict(pair, ohlc)

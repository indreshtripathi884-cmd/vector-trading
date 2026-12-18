"""
Historical candle storage with 7-day rolling retention - genuine data only, no fabrication.
"""
import os
from datetime import datetime, timedelta, timezone
from sqlalchemy import text, create_engine
from market import Candle

engine = None
def get_engine():
    global engine
    if engine is None:
        from app import engine as app_engine
        engine = app_engine
    return engine

def store_candles(candles: list[Candle]):
    """Store candles, prevent duplicates, never fabricate missing."""
    if not candles:
        return 0
    with get_engine().begin() as db:
        count=0
        for c in candles:
            res = db.execute(text("""
                INSERT INTO candles (symbol, interval, open, high, low, close, volume, candle_time, source)
                VALUES (:s, :i, :o, :h, :l, :c, :v, :t, :src)
                ON CONFLICT (symbol, interval, candle_time) DO NOTHING
            """), {"s":c.symbol,"i":c.interval,"o":c.open,"h":c.high,"l":c.low,"c":c.close,"v":c.volume,"t":c.candle_time,"src":c.source})
            count += res.rowcount
        return count

def get_candles(symbol: str, interval: str, limit: int = 800, days: int = 7) -> list[dict]:
    """Retrieve up to 7 days, no fake filling."""
    with get_engine().connect() as db:
        rows = db.execute(text("""
            SELECT open, high, low, close, volume, candle_time, source
            FROM candles WHERE symbol=:s AND interval=:i AND candle_time > NOW() - INTERVAL '7 days'
            ORDER BY candle_time DESC LIMIT :l
        """), {"s":symbol,"i":interval,"l":limit}).mappings().all()
        return list(reversed(rows))

def get_180_candles(symbol: str) -> list[dict]:
    return get_candles(symbol, "1m", 180, 1)

def get_24h_analysis(symbol: str) -> dict:
    with get_engine().connect() as db:
        rows = db.execute(text("""
            SELECT open, high, low, close, candle_time FROM candles
            WHERE symbol=:s AND interval='1m' AND candle_time > NOW() - INTERVAL '24 hours'
            ORDER BY candle_time
        """), {"s":symbol}).mappings().all()
        if not rows:
            return {"status": "insufficient_data", "candles":0}
        highs = [r["high"] for r in rows]; lows = [r["low"] for r in rows]
        return {
            "candles": len(rows),
            "high": max(highs), "low": min(lows),
            "range": max(highs)-min(lows),
            "avg_close": sum(r["close"] for r in rows)/len(rows),
            "status": "ok"
        }

def cleanup_old_candles():
    """7-day retention - called daily via cron."""
    with get_engine().begin() as db:
        res = db.execute(text("DELETE FROM candles WHERE candle_time < NOW() - INTERVAL '7 days'"))
        return res.rowcount

def get_7day_status() -> dict:
    with get_engine().connect() as db:
        counts = db.execute(text("""
            SELECT symbol, COUNT(*) as cnt, MIN(candle_time) as oldest, MAX(candle_time) as newest
            FROM candles WHERE candle_time > NOW() - INTERVAL '7 days'
            GROUP BY symbol
        """)).mappings().all()
        return {r["symbol"]: dict(r) for r in counts}

"""
Live ingestion worker - polls market API and stores 7-day rolling candles
Run via: python backend/live_ingestion_worker.py
Requires TWELVEDATA_API_KEY env or uses synthetic demo with clear label
"""
import asyncio, os, time
from datetime import datetime, timezone
from market import Candle

SUPPORTED = ["EUR/USD","GBP/USD","USD/JPY","AUD/USD","USD/CAD","EUR/GBP","GBP/JPY","CHF/JPY","EUR/CAD","GBP/CHF","GBP/NZD","NZD/USD","BTC/USD"]
INTERVALS = ["1m","5m","15m","30m","1h","4h"]

async def poll_once():
    try:
        from market.twelvedata_adapter import TwelveDataProvider
        key = os.getenv("TWELVEDATA_API_KEY")
        if not key:
            print("[ingest] TWELVEDATA_API_KEY not set - skipping, data will show Data unavailable (no fake)")
            return
        provider = TwelveDataProvider(key)
        from historical_storage import store_candles
        for symbol in SUPPORTED:
            for interval in INTERVALS:
                try:
                    candles = await provider.get_candles(symbol, interval, 200)
                    n = store_candles(candles)
                    if n:
                        print(f"[ingest] stored {n} {symbol} {interval}")
                except Exception as e:
                    print(f"[ingest] {symbol} {interval} error: {e}")
    except Exception as e:
        print(f"[ingest] fatal: {e}")

async def main():
    print("[ingest] worker started - 10s poll for 1m, 7-day retention")
    while True:
        await poll_once()
        # daily cleanup check every hour
        from historical_storage import cleanup_old_candles
        try:
            cleanup_old_candles()
        except: pass
        await asyncio.sleep(10)

if __name__ == "__main__":
    asyncio.run(main())

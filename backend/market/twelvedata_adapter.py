"""Twelve Data adapter - verified /time_series endpoint, no fake data."""
import os
import httpx
from datetime import datetime, timezone
from . import MarketProvider, Candle, Quote

TWELVEDATA_BASE = "https://api.twelvedata.com"
SUPPORTED = {"EUR/USD","GBP/USD","USD/JPY","AUD/USD","USD/CAD","EUR/GBP","GBP/JPY","CHF/JPY","EUR/CAD","GBP/CHF","GBP/NZD","NZD/USD","BTC/USD"}

class TwelveDataProvider(MarketProvider):
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("TWELVEDATA_API_KEY")
        if not self.api_key:
            raise RuntimeError("TWELVEDATA_API_KEY not configured - real market data unavailable. Set env var or configure via /admin/config/market. No fake data will be generated.")

    async def get_candles(self, symbol: str, interval: str = "1min", limit: int = 800) -> list[Candle]:
        if symbol not in SUPPORTED:
            raise ValueError(f"Unsupported instrument {symbol} - no substitution, prediction disabled")
        if interval not in ("1min","5min","15min","30min","1h","4h"):
            raise ValueError(f"Unsupported interval {interval}")
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.get(f"{TWELVEDATA_BASE}/time_series", params={
                "symbol": symbol, "interval": interval, "outputsize": limit, "apikey": self.api_key
            })
            if res.status_code == 401:
                raise RuntimeError("Twelve Data authentication failed - check API key")
            if res.status_code == 429:
                raise RuntimeError("Twelve Data rate limited - retry after delay")
            res.raise_for_status()
            data = res.json()
            if data.get("status") == "error":
                raise RuntimeError(f"Twelve Data error: {data.get('message')}")
            candles = []
            for v in reversed(data.get("values", [])):
                candles.append(Candle(
                    symbol=symbol, interval=interval,
                    open=float(v["open"]), high=float(v["high"]), low=float(v["low"]), close=float(v["close"]),
                    volume=float(v.get("volume",0)) if v.get("volume") else None,
                    candle_time=datetime.strptime(v["datetime"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc),
                    source="twelvedata"
                ))
            return candles

    async def get_quote(self, symbol: str) -> Quote:
        async with httpx.AsyncClient(timeout=5) as client:
            res = await client.get(f"{TWELVEDATA_BASE}/price", params={"symbol": symbol, "apikey": self.api_key})
            res.raise_for_status()
            data = res.json()
            return Quote(symbol=symbol, price=float(data["price"]), timestamp=datetime.now(timezone.utc), source="twelvedata")

    async def health_check(self) -> dict:
        try:
            q = await self.get_quote("EUR/USD")
            return {"status": "connected", "last_price": q.price, "timestamp": q.timestamp.isoformat()}
        except Exception as e:
            return {"status": "error", "detail": str(e)}


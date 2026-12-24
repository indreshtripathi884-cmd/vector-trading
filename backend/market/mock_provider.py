"""Mock provider for development testing only - clearly labeled, never used in production UI as live."""
import random
from datetime import datetime, timezone, timedelta
from . import MarketProvider, Candle, Quote

class MockProvider(MarketProvider):
    """Synthetic data for isolated development tests only. Frontend must show 'Dev Mode' and never claim live."""
    async def get_candles(self, symbol: str, interval: str = "1min", limit: int = 800):
        base = 1.27 if "GBP" in symbol else 1.08
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        candles=[]
        price=base
        for i in range(limit):
            t = now - timedelta(minutes=limit-i)
            o=price; c=price+random.uniform(-0.0005,0.0005); h=max(o,c)+random.uniform(0,0.0003); l=min(o,c)-random.uniform(0,0.0003)
            candles.append(Candle(symbol, interval, o,h,l,c, random.uniform(100,500), t, "mock-dev-only"))
            price=c
        return candles
    async def get_quote(self, symbol: str):
        return Quote(symbol, 1.27+random.uniform(-0.01,0.01), datetime.now(timezone.utc), "mock-dev-only")
    async def health_check(self):
        return {"status": "mock-dev-only", "warning": "Not real market data"}


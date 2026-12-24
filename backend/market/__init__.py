"""Market data provider interface - genuine real-time feed, no fake fallback."""
from abc import ABC, abstractmethod
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime

@dataclass
class Candle:
    symbol: str
    interval: str  # 1m, 5m, 15m, 30m, 1h, 4h
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float]
    candle_time: datetime
    source: str

@dataclass
class Quote:
    symbol: str
    price: float
    timestamp: datetime
    source: str

class MarketProvider(ABC):
    @abstractmethod
    async def get_candles(self, symbol: str, interval: str, limit: int = 800) -> List[Candle]:
        pass
    @abstractmethod
    async def get_quote(self, symbol: str) -> Quote:
        pass
    @abstractmethod
    async def health_check(self) -> dict:
        pass

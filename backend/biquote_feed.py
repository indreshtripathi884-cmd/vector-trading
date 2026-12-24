"""Read-only biquote market adapter. Never routes orders or touches accounts.

Indicative MetaTrader 5 sourced quotes are distinct from Twelve Data candles.
Do not join their prices when evaluating a prediction.
"""
from datetime import datetime, timezone
from math import isfinite
from typing import Any
import httpx

BASE = 'https://biquote.io'
SYMBOLS = {'EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'NZDUSD', 'USDCAD', 'EURGBP', 'EURJPY', 'GBPJPY'}

class FeedError(ValueError):
    pass

def parse_quote(raw: dict[str, Any], symbol: str, now: datetime | None = None) -> dict[str, Any]:
    if symbol not in SYMBOLS or raw.get('symbol') != symbol:
        raise FeedError('Unsupported or mismatched symbol')
    now = now or datetime.now(timezone.utc)
    try:
        timestamp = datetime.fromisoformat(raw['timestamp'].replace('Z', '+00:00')).astimezone(timezone.utc)
        bid, ask = float(raw['bid']), float(raw['ask'])
    except (KeyError, ValueError, TypeError) as exc:
        raise FeedError('Invalid quote') from exc
    if not all(map(isfinite, (bid, ask))) or bid <= 0 or ask < bid:
        raise FeedError('Invalid bid/ask')
    age = (now - timestamp).total_seconds()
    if age < -5 or age > 15 or raw.get('stale') is not False or raw.get('marketState') != 'open':
        raise FeedError('Quote stale or market closed')
    return {'symbol': symbol, 'bid': bid, 'ask': ask, 'mid': (bid + ask)/2,
            'spread': ask-bid, 'timestamp': timestamp.isoformat(),
            'source': 'biquote:' + str(raw.get('source') or 'unknown'),
            'indicative': True}

async def quote(symbol: str) -> dict[str, Any]:
    if symbol not in SYMBOLS:
        raise FeedError('Unsupported symbol')
    async with httpx.AsyncClient(timeout=8, follow_redirects=False) as client:
        response = await client.get(f'{BASE}/api/{symbol}')
        response.raise_for_status()
        return parse_quote(response.json(), symbol)

def parse_closed_bars(raw: dict[str, Any], symbol: str) -> list[dict[str, Any]]:
    if symbol not in SYMBOLS or raw.get('symbol') != symbol or raw.get('interval') != '1m':
        raise FeedError('Symbol or interval mismatch')
    bars = []
    for row in raw.get('bars', []):
        if row.get('isOpen') is not False:
            continue
        try:
            t = datetime.fromisoformat(row['openTime'].replace('Z', '+00:00')).astimezone(timezone.utc)
            o, h, l, c = (float(row[k]) for k in ('open', 'high', 'low', 'close'))
        except (KeyError, TypeError, ValueError) as exc:
            raise FeedError('Invalid OHLC') from exc
        if not all(isfinite(v) and v > 0 for v in (o, h, l, c)) or h < max(o,c,l) or l > min(o,c,h):
            raise FeedError('Invalid OHLC range')
        bars.append({'symbol':symbol, 'candle_time':t.isoformat(), 'open':o,
                     'high':h, 'low':l, 'close':c, 'source':'biquote:' + symbol,
                     'tick_volume':row.get('tickVolume')})
    return sorted(bars,key=lambda r:r['candle_time'])

async def closed_bars(symbol: str, limit: int = 100) -> list[dict[str, Any]]:
    if symbol not in SYMBOLS or not 1 <= limit <= 300:
        raise FeedError('Invalid symbol or limit')
    async with httpx.AsyncClient(timeout=8, follow_redirects=False) as client:
        response = await client.get(f'{BASE}/api/{symbol}/ohlc', params={'interval':'1m','limit':limit})
        response.raise_for_status()
        return parse_closed_bars(response.json(), symbol)

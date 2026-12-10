"""Long-running, read-only EUR/USD SiftingIO WebSocket collector.

Runs outside request lifecycle; does not manufacture missing candles. Service-role
key remains server-side. Uses the existing atomic tick-merge RPC in Supabase.
"""
import asyncio
import json
import logging
import os
import random
import time
from dataclasses import dataclass

import httpx
from websockets.asyncio.client import connect

LOG = logging.getLogger('vektor.ingestion')
WS_URL = 'wss://stream.sifting.io/ws/v1'

@dataclass(frozen=True)
class Tick:
    timestamp: int
    bid: float
    ask: float
    mid: float


def parse_tick(message: dict, last_timestamp: int, now_ms: int) -> Tick | None:
    if message.get('f') != 'tick' or message.get('class') != 'fx' or message.get('s') != 'EURUSD':
        return None
    try:
        t, bid, ask = int(message['t']), float(message['b']), float(message['a'])
    except (KeyError, ValueError, TypeError):
        return None
    from math import isfinite
    if not (isfinite(bid) and isfinite(ask) and bid > 0 and ask >= bid):
        return None
    if t <= last_timestamp or t > now_ms + 5000 or now_ms - t > 30000:
        return None
    return Tick(t, bid, ask, (bid + ask) / 2)


def observation(tick: Tick) -> dict:
    minute = (tick.timestamp // 60000) * 60000
    return {'p_minute': minute, 'p_first': tick.timestamp, 'p_last': tick.timestamp,
            'p_o': tick.mid, 'p_h': tick.mid, 'p_l': tick.mid, 'p_c': tick.mid, 'p_count': 1}


async def run():
    key = os.environ['SIFTINGIO_API_KEY']
    base = os.environ['SUPABASE_URL'].rstrip('/')
    role = os.environ['SUPABASE_SERVICE_ROLE_KEY']
    if not base.startswith('https://'):
        raise ValueError('SUPABASE_URL must use HTTPS')
    headers = {'apikey': role, 'Authorization': 'Bearer ' + role}
    last = 0
    delay = 1.0
    async with httpx.AsyncClient(timeout=8, follow_redirects=False, headers=headers) as client:
        while True:
            try:
                async with connect(WS_URL, ping_interval=20, ping_timeout=15, open_timeout=12, max_size=65536) as ws:
                    await ws.send(json.dumps({'op': 'auth', 'key': key}))
                    auth = json.loads(await asyncio.wait_for(ws.recv(), timeout=12))
                    if auth.get('f') != 'ack' or auth.get('op') != 'auth':
                        raise RuntimeError('SiftingIO authentication not acknowledged')
                    await ws.send(json.dumps({'op': 'subscribe', 'product': 'fx', 'symbols': ['EURUSD']}))
                    LOG.info('SiftingIO connected and subscribed')
                    delay = 1.0
                    while True:
                        message = json.loads(await asyncio.wait_for(ws.recv(), timeout=45))
                        if message.get('f') == 'error':
                            raise RuntimeError('SiftingIO provider error: ' + str(message.get('code')))
                        tick = parse_tick(message, last, int(time.time() * 1000))
                        if tick is None:
                            continue
                        # Persist before advancing timestamp; a write failure forces reconnect.
                        response = await client.post(base + '/rest/v1/rpc/vektor_merge_private_tick_bar', json=observation(tick))
                        response.raise_for_status()
                        last = tick.timestamp
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                LOG.error('Feed disconnected or write failed: %s; retry in %.1fs', type(exc).__name__, delay)
                await asyncio.sleep(delay + random.random() * min(1, delay))
                delay = min(delay * 2, 60)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())

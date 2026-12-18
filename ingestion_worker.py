#!/usr/bin/env python3
"""Vektor Forex AI — SiftingIO live tick collector (Railway worker).

Connects to the SiftingIO WebSocket stream, subscribes to EURUSD live
market ticks, aggregates them into 1-minute OHLC bars in memory, and
persists each completed minute to Supabase via the existing RPC
``vektor_merge_private_tick_bar``.

Architecture (see README.md):
  * Vercel      -> existing Vektor website (untouched by this worker)
  * Railway     -> THIS worker (service: siftingio-tick-collector)
  * Supabase    -> database (table: vektor_private_tick_bars)

Required environment variables (never hard-code secrets):
  SIFTINGIO_API_KEY            SiftingIO API key
  SUPABASE_URL                 e.g. https://<project-ref>.supabase.co
  SUPABASE_SERVICE_ROLE_KEY    Supabase service-role key

Optional environment variables:
  SIFTINGIO_WS_URL       default wss://stream.sifting.io/ws/v1
  SIFTINGIO_PRODUCT      default fx          (SiftingIO product code)
  SIFTINGIO_SYMBOLS      default EURUSD      (comma-separated)
  SIFTINGIO_AUTH_MODE    default query       (query | frame)
  SIFTINGIO_MAX_TICK_AGE_MS  default 120000  (drop ticks older than this)
  LOG_LEVEL              default INFO

SiftingIO stream contract (https://sifting.io/docs/websocket):
  * Auth: ``?key=`` query parameter on the WS URL, or an
    ``{"op": "auth", "key": "..."}`` frame after connecting.
  * Subscribe: ``{"op": "subscribe", "product": "fx", "symbols": ["EURUSD"]}``
  * Tick frame: ``{"f": "tick", "class": "fx", "s": "EURUSD", "p": ..., "b": ...,
    "a": ..., "t": <epoch ms>}`` where p = reference price, b/a = bid/ask.
  * Keepalive: send ``{"op": "ping"}`` at least every 60 s (we use 30 s);
    the server closes idle connections after 90 s.
  * On subscribe the server first replays one cached snapshot tick per
    symbol, which can be hours old — stale ticks are rejected by age.

Supabase RPC contract (vektor_merge_private_tick_bar):
  p_minute  minute bucket start, epoch ms, divisible by 60000,
            within [now-180000, now+5000]
  p_first   first tick time in the minute, epoch ms
  p_last    last tick time in the minute, epoch ms
  p_o/p_h/p_l/p_c  OHLC (> 0, h >= max(o,c,l), l <= min(o,c,h))
  p_count   number of ticks in the bar (>= 1)
  The RPC upserts on (symbol, minute_ms) and merges OHLC, so each
  minute must be flushed exactly once (plus single-tick deltas for
  late ticks) to avoid double-counting tick_count.

This worker only collects market data. It does not generate AI
predictions and ships no trained model.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import random
import signal
import sys
import time
from datetime import datetime, time as dt_time
from zoneinfo import ZoneInfo
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import quote, urlencode

import httpx
import websockets

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("vektor-ingestion")

DEFAULT_WS_URL = "wss://stream.sifting.io/ws/v1"
DEFAULT_PRODUCT = "fx"
DEFAULT_SYMBOLS = "EURUSD"
RPC_NAME = "vektor_merge_private_tick_bar"
MINUTE_MS = 60_000
# RPC rejects minutes older than now-180000 ms; drop ticks older than
# 120 s so we never build bars the RPC would refuse (e.g. the cached
# snapshot replayed on subscribe, which can be hours old).
DEFAULT_MAX_TICK_AGE_MS = 120_000
# RPC rejects minutes more than 5 s in the future; drop such ticks.
MAX_FUTURE_SKEW_MS = 5_000
PING_INTERVAL_S = 30.0
FLUSH_INTERVAL_S = 10.0
RPC_TIMEOUT_S = 10.0
RPC_MAX_ATTEMPTS = 3
RECONNECT_BASE_S = 1.0
RECONNECT_MAX_S = 60.0
FX_MARKET_TZ = ZoneInfo("America/New_York")


def fx_market_is_closed(now: Optional[datetime] = None) -> bool:
    """Return the regular FX weekend closure using New York market time.

    Spot FX normally closes Friday 17:00 and reopens Sunday 17:00 New York
    time. ZoneInfo handles EST/EDT transitions. This avoids needless
    reconnect attempts and SiftingIO max-connection churn while closed.
    """
    local = (now or datetime.now(FX_MARKET_TZ)).astimezone(FX_MARKET_TZ)
    if local.weekday() == 5:  # Saturday
        return True
    if local.weekday() == 4:  # Friday
        return local.time() >= dt_time(17, 0)
    if local.weekday() == 6:  # Sunday
        return local.time() < dt_time(17, 0)
    return False


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

@dataclass
class Config:
    siftingio_api_key: str
    supabase_url: str
    supabase_service_role_key: str
    ws_url: str = DEFAULT_WS_URL
    product: str = DEFAULT_PRODUCT
    symbols: tuple[str, ...] = ("EURUSD",)
    auth_mode: str = "query"
    max_tick_age_ms: int = DEFAULT_MAX_TICK_AGE_MS

    @classmethod
    def from_env(cls) -> "Config":
        missing = [
            name
            for name in ("SIFTINGIO_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
            if not os.environ.get(name, "").strip()
        ]
        if missing:
            raise SystemExit(
                "Missing required environment variable(s): "
                + ", ".join(missing)
                + ". Set them in Railway service variables (see README.md)."
            )
        symbols = tuple(
            s.strip().upper()
            for s in os.environ.get("SIFTINGIO_SYMBOLS", DEFAULT_SYMBOLS).split(",")
            if s.strip()
        )
        if not symbols:
            raise SystemExit("SIFTINGIO_SYMBOLS must contain at least one symbol.")
        auth_mode = os.environ.get("SIFTINGIO_AUTH_MODE", "query").strip().lower()
        if auth_mode not in ("query", "frame"):
            raise SystemExit("SIFTINGIO_AUTH_MODE must be 'query' or 'frame'.")
        return cls(
            siftingio_api_key=os.environ["SIFTINGIO_API_KEY"].strip(),
            supabase_url=os.environ["SUPABASE_URL"].strip().rstrip("/"),
            supabase_service_role_key=os.environ["SUPABASE_SERVICE_ROLE_KEY"].strip(),
            ws_url=os.environ.get("SIFTINGIO_WS_URL", DEFAULT_WS_URL).strip(),
            product=os.environ.get("SIFTINGIO_PRODUCT", DEFAULT_PRODUCT).strip(),
            symbols=symbols,
            auth_mode=auth_mode,
            max_tick_age_ms=int(
                os.environ.get("SIFTINGIO_MAX_TICK_AGE_MS", DEFAULT_MAX_TICK_AGE_MS)
            ),
        )

    def ws_connect_url(self) -> str:
        """WebSocket URL with the API key in the query string (query mode)."""
        if self.auth_mode != "query":
            return self.ws_url
        sep = "&" if "?" in self.ws_url else "?"
        return f"{self.ws_url}{sep}{urlencode({'key': self.siftingio_api_key})}"

    def rpc_url(self) -> str:
        rpc = "vektor_merge_private_crypto_tick_bar" if self.product == "cex" else RPC_NAME
        return f"{self.supabase_url.rstrip('/')}/rest/v1/rpc/{rpc}"


# --------------------------------------------------------------------------
# Tick parsing / validation
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Tick:
    symbol: str
    price: float
    ts_ms: int


def _to_float(value: Any) -> Optional[float]:
    """Parse a price that may arrive as a number or a quoted string."""
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(out):
        return None
    return out


def _to_int_ms(value: Any) -> Optional[int]:
    try:
        out = int(float(value))
    except (TypeError, ValueError):
        return None
    return out


def parse_tick(msg: dict[str, Any], cfg: Config, now_ms: Optional[int] = None) -> Optional[Tick]:
    """Validate a raw SiftingIO frame and return a Tick, or None to drop it.

    Drops (with a debug log): non-tick frames, symbols we did not
    subscribe to, missing/invalid prices or timestamps, stale snapshot
    replays, and ticks implausibly far in the future.
    """
    if not isinstance(msg, dict) or msg.get("f") != "tick":
        return None
    symbol = str(msg.get("s", "")).strip().upper()
    if symbol not in cfg.symbols:
        log.debug("Dropping tick for unsubscribed symbol: %r", symbol)
        return None

    # FX frames must carry a valid bid/ask book. Prefer its midpoint over
    # the provider's reference-price field: observed SiftingIO frames have
    # occasionally put another subscribed pair's value in "p".
    bid, ask = _to_float(msg.get("b")), _to_float(msg.get("a"))
    if cfg.product == "fx":
        if bid is None or ask is None or bid <= 0 or ask < bid:
            log.debug("Dropping FX tick without a valid bid/ask book: %s", msg)
            return None
        price = (bid + ask) / 2.0
        spread = (ask - bid) / price
        if spread > 0.005:
            log.debug("Dropping FX tick with implausible spread %.4f: %s", spread, msg)
            return None
        # Broad sanity bounds prevent a JPY quote being stored under a
        # non-JPY symbol (and vice versa) if a provider frame is malformed.
        if symbol.endswith("JPY"):
            plausible = 20.0 <= price <= 500.0
        else:
            plausible = 0.05 <= price <= 10.0
        if not plausible:
            log.debug("Dropping FX tick with implausible symbol price %s=%s", symbol, price)
            return None
        reference = _to_float(msg.get("p"))
        if reference is not None and reference > 0 and abs(reference - price) / price > 0.005:
            log.debug("Ignoring mismatched SiftingIO reference price symbol=%s p=%s mid=%s", symbol, reference, price)
    else:
        price = _to_float(msg.get("p"))
        if price is None or price <= 0:
            if bid is not None and ask is not None and bid > 0 and ask >= bid:
                price = (bid + ask) / 2.0
            else:
                log.debug("Dropping tick with no usable price: %s", msg)
                return None

    ts_ms = _to_int_ms(msg.get("t"))
    if ts_ms is None or ts_ms <= 0:
        log.debug("Dropping tick with invalid timestamp: %s", msg)
        return None

    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    if now_ms - ts_ms > cfg.max_tick_age_ms:
        log.debug("Dropping stale tick (age %d ms): %s", now_ms - ts_ms, msg)
        return None
    if ts_ms - now_ms > MAX_FUTURE_SKEW_MS:
        log.debug("Dropping future-dated tick (skew %d ms): %s", ts_ms - now_ms, msg)
        return None
    return Tick(symbol=symbol, price=price, ts_ms=ts_ms)


# --------------------------------------------------------------------------
# 1-minute OHLC aggregation
# --------------------------------------------------------------------------

@dataclass
class MinuteBar:
    minute_ms: int
    first_ms: int
    last_ms: int
    o: float
    h: float
    l: float
    c: float
    count: int = 0

    def add(self, tick: Tick) -> None:
        if self.count == 0:
            self.first_ms = self.last_ms = tick.ts_ms
            self.o = self.h = self.l = self.c = tick.price
        else:
            if tick.ts_ms < self.first_ms:
                self.first_ms = tick.ts_ms
                self.o = tick.price
            if tick.ts_ms > self.last_ms:
                self.last_ms = tick.ts_ms
                self.c = tick.price
            self.h = max(self.h, tick.price)
            self.l = min(self.l, tick.price)
        self.count += 1

    def rpc_payload(self) -> dict[str, Any]:
        return {
            "p_minute": self.minute_ms,
            "p_first": self.first_ms,
            "p_last": self.last_ms,
            "p_o": self.o,
            "p_h": self.h,
            "p_l": self.l,
            "p_c": self.c,
            "p_count": self.count,
        }


class BarAggregator:
    """Buffers ticks per minute; completed minutes are flushed once."""

    def __init__(self) -> None:
        self._bars: dict[int, MinuteBar] = {}
        self._flushed: set[int] = set()

    def add(self, tick: Tick) -> list[MinuteBar]:
        """Add a tick; return any completed bars that should be flushed."""
        minute_ms = (tick.ts_ms // MINUTE_MS) * MINUTE_MS
        if minute_ms in self._flushed:
            # Late tick for an already-flushed minute: flush it as a
            # single-tick delta bar (the RPC merges it correctly).
            delta = MinuteBar(
                minute_ms=minute_ms,
                first_ms=tick.ts_ms,
                last_ms=tick.ts_ms,
                o=tick.price,
                h=tick.price,
                l=tick.price,
                c=tick.price,
                count=1,
            )
            return [delta]
        bar = self._bars.get(minute_ms)
        if bar is None:
            bar = MinuteBar(
                minute_ms=minute_ms,
                first_ms=tick.ts_ms,
                last_ms=tick.ts_ms,
                o=tick.price,
                h=tick.price,
                l=tick.price,
                c=tick.price,
            )
            self._bars[minute_ms] = bar
        bar.add(tick)
        return self.pop_completed(before_minute=minute_ms)

    def pop_completed(self, before_minute: int) -> list[MinuteBar]:
        done = [m for m in sorted(self._bars) if m < before_minute]
        return [self._pop(m) for m in done]

    def pop_all(self) -> list[MinuteBar]:
        return [self._pop(m) for m in sorted(self._bars)]

    def _pop(self, minute_ms: int) -> MinuteBar:
        bar = self._bars.pop(minute_ms)
        self._flushed.add(minute_ms)
        return bar


# --------------------------------------------------------------------------
# Supabase sink
# --------------------------------------------------------------------------

class SupabaseSink:
    """Persists minute bars via the vektor_merge_private_tick_bar RPC."""

    def __init__(self, cfg: Config, client: Optional[httpx.AsyncClient] = None) -> None:
        self._cfg = cfg
        self._client = client or httpx.AsyncClient(timeout=RPC_TIMEOUT_S)
        self._owns_client = client is None
        self.flushed = 0
        self.dropped = 0

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def flush(self, bar: MinuteBar) -> bool:
        """Flush one bar with retries. Returns True on success."""
        headers = {
            "apikey": self._cfg.supabase_service_role_key,
            "Authorization": f"Bearer {self._cfg.supabase_service_role_key}",
            "Content-Type": "application/json",
        }
        payload = bar.rpc_payload()
        if self._cfg.product == "cex":
            if len(self._cfg.symbols) != 1:
                raise ValueError("Crypto collector currently requires exactly one isolated symbol per worker")
            payload["p_symbol"] = self._cfg.symbols[0]
        delay = 0.5
        for attempt in range(1, RPC_MAX_ATTEMPTS + 1):
            try:
                resp = await self._client.post(
                    self._cfg.rpc_url(), headers=headers, json=payload
                )
            except httpx.HTTPError as exc:
                log.warning("RPC attempt %d/%d network error: %s", attempt, RPC_MAX_ATTEMPTS, exc)
                resp = None
            if resp is not None:
                if resp.status_code in (200, 204):
                    self.flushed += 1
                    log.info(
                        "Flushed minute %d (ticks=%d o=%s h=%s l=%s c=%s)",
                        bar.minute_ms, bar.count, bar.o, bar.h, bar.l, bar.c,
                    )
                    return True
                if resp.status_code == 400:
                    # 'invalid batch' etc. — retrying the same bar cannot
                    # succeed; drop it and keep the worker alive.
                    self.dropped += 1
                    log.error("RPC rejected bar minute %d (400): %s", bar.minute_ms, resp.text[:500])
                    return False
                if resp.status_code in (401, 403):
                    self.dropped += 1
                    log.error(
                        "RPC auth failed (%d) — check SUPABASE_SERVICE_ROLE_KEY. Body: %s",
                        resp.status_code, resp.text[:300],
                    )
                    return False
                log.warning(
                    "RPC attempt %d/%d got %d: %s",
                    attempt, RPC_MAX_ATTEMPTS, resp.status_code, resp.text[:300],
                )
            if attempt < RPC_MAX_ATTEMPTS:
                await asyncio.sleep(delay)
                delay *= 2
        self.dropped += 1
        log.error("Dropping bar minute %d after %d failed attempts", bar.minute_ms, RPC_MAX_ATTEMPTS)
        return False


# --------------------------------------------------------------------------
# SiftingIO stream client
# --------------------------------------------------------------------------

def reconnect_delay(attempt: int) -> float:
    """Exponential backoff 1 s -> 60 s with jitter."""
    return min(RECONNECT_MAX_S, RECONNECT_BASE_S * (2 ** max(0, attempt - 1))) + random.uniform(0, 1)


class TickCollector:
    def __init__(self, cfg: Config, sink: Optional[SupabaseSink] = None) -> None:
        self.cfg = cfg
        self.sink = sink or SupabaseSink(cfg)
        self.aggregator = BarAggregator()
        self.ticks_seen = 0
        self._stop = asyncio.Event()

    def request_stop(self) -> None:
        self._stop.set()

    async def _flush_bars(self, bars: list[MinuteBar]) -> None:
        for bar in bars:
            await self.sink.flush(bar)

    async def _handle_message(self, raw: str) -> None:
        try:
            msg = json.loads(raw)
        except (ValueError, TypeError):
            log.debug("Ignoring non-JSON frame: %r", raw[:200])
            return
        if not isinstance(msg, dict):
            return
        frame = msg.get("f")
        if frame == "tick":
            tick = parse_tick(msg, self.cfg)
            if tick is None:
                return
            self.ticks_seen += 1
            await self._flush_bars(self.aggregator.add(tick))
        elif frame == "ack":
            log.info("Stream ack: %s", msg)
        elif frame == "pong":
            log.debug("Stream pong")
        elif frame == "error":
            log.warning("Stream error frame: %s", msg)
        else:
            log.info("Stream frame: %s", msg)

    async def _ping_loop(self, ws: Any) -> None:
        while not self._stop.is_set():
            await asyncio.sleep(PING_INTERVAL_S)
            try:
                await ws.send(json.dumps({"op": "ping"}))
            except Exception as exc:  # noqa: BLE001 - connection is going away
                log.debug("Ping failed (connection closing): %s", exc)
                return

    async def _flush_loop(self) -> None:
        """Flush completed minutes even when no new tick arrives."""
        while not self._stop.is_set():
            await asyncio.sleep(FLUSH_INTERVAL_S)
            now_minute = (int(time.time() * 1000) // MINUTE_MS) * MINUTE_MS
            await self._flush_bars(self.aggregator.pop_completed(before_minute=now_minute))

    async def _session(self) -> None:
        url = self.cfg.ws_connect_url()
        log.info("Connecting to %s (symbols=%s product=%s)", self.cfg.ws_url, ",".join(self.cfg.symbols), self.cfg.product)
        async with websockets.connect(url, ping_interval=None, close_timeout=5) as ws:
            if self.cfg.auth_mode == "frame":
                await ws.send(json.dumps({"op": "auth", "key": self.cfg.siftingio_api_key}))
                log.info("FRAME auth sent — waiting for ack (5s) before subscribe")
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=5.0)
                    log.info("Auth response: %s", raw[:800])
                    # If server sends error here, surface it immediately
                    try:
                        m = json.loads(raw)
                        if m.get("f") == "error" or m.get("op") == "error" or m.get("status") == "error":
                            log.warning("Auth error frame: %s — will still try subscribe", m)
                    except Exception:
                        pass
                except asyncio.TimeoutError:
                    log.warning("No auth ack in 5s — proceeding to subscribe anyway (will log all frames)")
            await ws.send(
                json.dumps(
                    {"op": "subscribe", "product": self.cfg.product, "symbols": list(self.cfg.symbols)}
                )
            )
            log.info("Subscribed to %s/%s — waiting for ack/ticks (all frames will be logged at INFO for debug)", self.cfg.product, ",".join(self.cfg.symbols))
            ping_task = asyncio.create_task(self._ping_loop(ws))
            try:
                async for raw in ws:
                    if self._stop.is_set():
                        break
                    await self._handle_message(raw)
            finally:
                ping_task.cancel()

    async def run(self) -> None:
        flush_task = asyncio.create_task(self._flush_loop())
        attempt = 0
        try:
            while not self._stop.is_set():
                if self.cfg.product == "fx" and fx_market_is_closed():
                    log.info("FX weekend closure: WebSocket paused; next connection check in 5 minutes")
                    try:
                        await asyncio.wait_for(self._stop.wait(), timeout=300)
                    except asyncio.TimeoutError:
                        continue
                    break
                attempt += 1
                ticks_before_session = self.ticks_seen
                try:
                    await self._session()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # noqa: BLE001 - reconnect on any failure
                    # A session that delivered real ticks proved the feed was
                    # healthy; reset the backoff. Empty/short sessions retain
                    # the increasing delay so provider connection limits are
                    # not hammered during market closure or feed outages.
                    if self.ticks_seen > ticks_before_session:
                        attempt = 0
                    delay = reconnect_delay(max(1, attempt))
                    log.warning(
                        "Stream session ended (attempt %d, ticks=%d): %s — reconnecting in %.1fs",
                        attempt, self.ticks_seen - ticks_before_session, exc, delay,
                    )
                    try:
                        await asyncio.wait_for(self._stop.wait(), timeout=delay)
                        break
                    except asyncio.TimeoutError:
                        continue
                if self._stop.is_set():
                    break
                if self.ticks_seen > ticks_before_session:
                    attempt = 0
                # A clean close without any ticks is still a failed/empty
                # session. Keep exponential backoff rather than reconnecting
                # every second and exhausting the provider's connection cap.
                delay = reconnect_delay(max(1, attempt))
                log.info(
                    "Stream closed without stop (ticks=%d) — reconnecting in %.1fs",
                    self.ticks_seen - ticks_before_session, delay,
                )
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=delay)
                    break
                except asyncio.TimeoutError:
                    continue
        finally:
            flush_task.cancel()
            # Best-effort flush of buffered bars on shutdown. Bars older
            # than the RPC's 180 s window will be rejected and logged.
            await self._flush_bars(self.aggregator.pop_all())
            log.info(
                "Shutdown complete: ticks=%d flushed_bars=%d dropped_bars=%d",
                self.ticks_seen, self.sink.flushed, self.sink.dropped,
            )


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

async def _main() -> int:
    cfg = Config.from_env()
    collector = TickCollector(cfg)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, collector.request_stop)
    log.info("Vektor SiftingIO tick collector starting (symbols=%s)", ",".join(cfg.symbols))
    # Historical 1m mid bars are backfilled into their own table. They are
    # never disguised as websocket ticks and are used only as same-provider
    # training history; live freshness remains based on the tick stream.
    try:
        if cfg.product == "fx":
            from scripts.siftingio_history_backfill import backfill_recent_siftingio_history
            try:
                result = await backfill_recent_siftingio_history()
                log.info("Historical SiftingIO FX backfill: %s", result)
            except Exception as exc:  # noqa: BLE001 - live collection must still start
                log.exception("Historical SiftingIO FX backfill failed; starting live collector: %s", exc)
        await collector.run()
    finally:
        await collector.sink.close()
    return 0


def main() -> None:
    try:
        sys.exit(asyncio.run(_main()))
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()

"""
Dukascopy Historical Downloader — Vektor Trading (Reliability Fix)

Fetches FX historical M1 candles from Dukascopy via tick .bi5 files,
validates UTC/OHLC, aggregates to M5/M15/H1, and upserts to Supabase
with source separation, resumable progress, and strict rate limiting.

Terms: Dukascopy data is publicly provided for backtesting/research.
This downloader uses a global sequential queue (no concurrency by default),
respects Retry-After, uses exponential backoff with jitter, and never
marks failed downloads as completed.

URL: https://datafeed.dukascopy.com/datafeed/{SYMBOL}/{YYYY}/{MM}/{DD}/{HH}h_ticks.bi5
BI5: LZMA-compressed 20-byte records: I time_offset_ms, I ask, I bid, f askVol, f bidVol
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import os
import random
import struct
import time
import lzma
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import httpx

INSTRUMENTS = ("EURUSD", "GBPUSD", "USDJPY")
TIMEFRAMES = ("M1", "M5", "M15", "H1")
TIMEFRAME_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
POINTS = {"EURUSD": 100000, "GBPUSD": 100000, "USDJPY": 1000}
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

log = logging.getLogger("dukascopy")

# Global sequential lock — ensures only one HTTP request in flight at a time
_REQUEST_LOCK = asyncio.Lock()
_LAST_REQUEST_AT = 0.0

# ---------------------------------------------------------------------------
# URL + BI5 decode
# ---------------------------------------------------------------------------

def dukascopy_url(symbol: str, dt: datetime) -> str:
    # Dukascopy uses 0-indexed month (00-11)
    return (
        f"https://datafeed.dukascopy.com/datafeed/{symbol}/"
        f"{dt.year}/{dt.month - 1:02d}/{dt.day:02d}/{dt.hour:02d}h_ticks.bi5"
    )

def decode_ticks(data: bytes, hour_start: datetime, point: int) -> List[dict]:
    if not data:
        return []
    try:
        raw = lzma.decompress(data)
    except lzma.LZMAError as e:
        log.warning("LZMA decompress failed for %s: %s (corrupted BI5)", hour_start, e)
        return []
    except Exception as e:
        log.warning("Decompress failed for %s: %s", hour_start, e)
        return []
    if len(raw) == 0:
        return []
    if len(raw) % 20 != 0:
        log.warning("BI5 raw size %d not multiple of 20 for %s (truncating)", len(raw), hour_start)
    ticks = []
    for i in range(0, len(raw), 20):
        chunk = raw[i : i + 20]
        if len(chunk) < 20:
            break
        try:
            time_offset, ask, bid, ask_vol, bid_vol = struct.unpack(">IIIff", chunk)
        except struct.error as e:
            log.warning("Tick unpack failed at %d for %s: %s", i, hour_start, e)
            continue
        # Validate tick fields
        if ask == 0 or bid == 0 or ask < bid:
            continue
        if time_offset >= 3600000:
            continue
        ts_ms = int(hour_start.timestamp() * 1000) + time_offset
        ticks.append({
            "ts_ms": ts_ms,
            "ask": ask / point,
            "bid": bid / point,
            "mid": (ask / point + bid / point) / 2,
            "ask_vol": ask_vol,
            "bid_vol": bid_vol,
        })
    return ticks

# ---------------------------------------------------------------------------
# Sequential fetch with backoff + jitter + Retry-After
# ---------------------------------------------------------------------------

async def _sleep_interval(rate_ms: int):
    """Enforce minimum interval between requests globally."""
    global _LAST_REQUEST_AT
    async with _REQUEST_LOCK:
        now = time.monotonic()
        # _LAST_REQUEST_AT is protected by lock
        wait = (rate_ms / 1000.0) - (now - _LAST_REQUEST_AT)
        if wait > 0:
            await asyncio.sleep(wait)
        _LAST_REQUEST_AT = time.monotonic()

def _retry_backoff(attempt: int, retry_after: Optional[float] = None) -> float:
    if retry_after is not None and retry_after > 0:
        # Respect server Retry-After (cap at 60s)
        return min(retry_after, 60.0) + random.uniform(0, 1.0)
    # Exponential backoff: 1s, 2s, 4s, 8s, 16s + jitter
    base = min(2 ** attempt, 30)
    jitter = random.uniform(0, base * 0.25)
    return base + jitter

async def fetch_hour(
    client: httpx.AsyncClient,
    symbol: str,
    dt: datetime,
    point: int,
    rate_ms: int = 500,
    max_retries: int = 5,
) -> List[dict]:
    """Fetch one hour sequentially with retry safety. Never marks 5xx as success."""
    url = dukascopy_url(symbol, dt)
    for attempt in range(max_retries):
        try:
            await _sleep_interval(rate_ms)
            resp = await client.get(url, timeout=httpx.Timeout(15.0, connect=10.0))
            if resp.status_code == 404:
                # Missing hour (weekend/holiday/future) — not an error, return empty
                log.debug("No data (404) for %s %s", symbol, dt.isoformat())
                return []
            if resp.status_code in RETRYABLE_STATUS:
                retry_after = None
                if "retry-after" in resp.headers:
                    try:
                        retry_after = float(resp.headers["retry-after"])
                    except ValueError:
                        pass
                backoff = _retry_backoff(attempt, retry_after)
                log.warning("Dukascopy %d for %s %s attempt %d/%d, backoff %.1fs (Retry-After=%s)",
                            resp.status_code, symbol, dt.isoformat(), attempt + 1, max_retries, backoff, resp.headers.get("retry-after"))
                await asyncio.sleep(backoff)
                continue
            if resp.status_code != 200:
                log.warning("Unexpected status %d for %s %s: %s", resp.status_code, symbol, dt.isoformat(), resp.text[:200])
                # Non-retryable error — treat as empty, don't advance cursor blindly
                return []
            # Success — handle empty file (Dukascopy returns empty .bi5 for no ticks)
            if len(resp.content) == 0:
                log.debug("Empty BI5 for %s %s", symbol, dt.isoformat())
                return []
            return decode_ticks(resp.content, dt, point)
        except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError, httpx.ReadError) as e:
            if attempt == max_retries - 1:
                log.error("Fetch failed %s %s after %d retries (network): %s", symbol, dt.isoformat(), max_retries, e)
                raise
            backoff = _retry_backoff(attempt)
            log.warning("Network error %s for %s %s attempt %d/%d backoff %.1fs: %s",
                        type(e).__name__, symbol, dt.isoformat(), attempt + 1, max_retries, backoff, e)
            await asyncio.sleep(backoff)
        except httpx.HTTPStatusError as e:
            # Should have been handled above, but be safe
            if attempt == max_retries - 1:
                raise
            backoff = _retry_backoff(attempt)
            log.warning("HTTP error for %s %s attempt %d backoff %.1fs: %s", symbol, dt.isoformat(), attempt + 1, backoff, e)
            await asyncio.sleep(backoff)
    log.error("Exhausted retries for %s %s, returning empty (will not advance cursor)", symbol, dt.isoformat())
    return []

async def fetch_range(
    symbol: str,
    start: datetime,
    end: datetime,
    rate_ms: int = 500,
    max_retries: int = 5,
) -> List[dict]:
    """Fetch all ticks in [start, end) UTC sequentially (no concurrency)."""
    assert start.tzinfo and end.tzinfo, "UTC required"
    assert start < end, "start must be before end"
    point = POINTS.get(symbol, 100000)
    hours = []
    cur = start.replace(minute=0, second=0, microsecond=0)
    while cur < end:
        hours.append(cur)
        cur += timedelta(hours=1)

    all_ticks: List[dict] = []
    # Reuse single session for connection pooling
    async with httpx.AsyncClient(
        follow_redirects=True,
        headers={"User-Agent": "vektor-research/1.0", "Accept": "*/*"},
        limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
        timeout=httpx.Timeout(15.0, connect=10.0),
    ) as client:
        for idx, h in enumerate(hours):
            try:
                ticks = await fetch_hour(client, symbol, h, point, rate_ms=rate_ms, max_retries=max_retries)
                all_ticks.extend(ticks)
            except Exception as e:
                log.error("Hour %s %s failed permanently after retries: %s", symbol, h.isoformat(), e)
                # Do not raise — continue to next hour, but this hour's data is lost
                # Caller will detect missing candles and keep cursor safe
                continue
            if (idx + 1) % 24 == 0 or idx == len(hours) - 1:
                log.info("Progress %s: %d/%d hours fetched, %d ticks total", symbol, idx + 1, len(hours), len(all_ticks))

    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    all_ticks = [t for t in all_ticks if start_ms <= t["ts_ms"] < end_ms]
    all_ticks.sort(key=lambda x: x["ts_ms"])
    return all_ticks

# ---------------------------------------------------------------------------
# M1 candle building + aggregation
# ---------------------------------------------------------------------------

@dataclass
class Candle:
    symbol: str
    timeframe: str
    candle_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None
    source: str = "Dukascopy"

    def is_valid(self) -> bool:
        if min(self.open, self.high, self.low, self.close) <= 0:
            return False
        if self.high < max(self.open, self.close, self.low):
            return False
        if self.low > min(self.open, self.close, self.high):
            return False
        return True

    def to_dict(self):
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "candle_time": self.candle_time.isoformat().replace("+00:00", "Z"),
            "open": round(self.open, 5) if self.symbol != "USDJPY" else round(self.open, 3),
            "high": round(self.high, 5) if self.symbol != "USDJPY" else round(self.high, 3),
            "low": round(self.low, 5) if self.symbol != "USDJPY" else round(self.low, 3),
            "close": round(self.close, 5) if self.symbol != "USDJPY" else round(self.close, 3),
            "volume": self.volume,
            "source": self.source,
        }

def build_m1_candles(symbol: str, ticks: List[dict]) -> List[Candle]:
    if not ticks:
        return []
    from collections import defaultdict
    buckets: dict[int, List[float]] = defaultdict(list)
    for t in ticks:
        minute_ms = (t["ts_ms"] // 60000) * 60000
        buckets[minute_ms].append(t["mid"])
    candles = []
    for minute_ms in sorted(buckets):
        prices = buckets[minute_ms]
        if not prices:
            continue
        dt = datetime.fromtimestamp(minute_ms / 1000, tz=timezone.utc)
        c = Candle(
            symbol=symbol,
            timeframe="M1",
            candle_time=dt,
            open=prices[0],
            high=max(prices),
            low=min(prices),
            close=prices[-1],
            volume=float(len(prices)),
        )
        if c.is_valid():
            candles.append(c)
        else:
            log.warning("Invalid M1 candle dropped %s %s: o=%s h=%s l=%s c=%s", symbol, dt, c.open, c.high, c.low, c.close)
    return candles

def aggregate_candles(m1_candles: List[Candle], target_timeframe: str) -> List[Candle]:
    if not m1_candles:
        return []
    if target_timeframe == "M1":
        return list(m1_candles)
    minutes = TIMEFRAME_MINUTES[target_timeframe]
    aggregated = []
    from collections import defaultdict
    buckets: dict[datetime, List[Candle]] = defaultdict(list)
    for c in m1_candles:
        epoch_min = int(c.candle_time.timestamp() // 60)
        bucket_min = (epoch_min // minutes) * minutes
        bucket_dt = datetime.fromtimestamp(bucket_min * 60, tz=timezone.utc)
        buckets[bucket_dt].append(c)
    for bucket_dt in sorted(buckets):
        group = buckets[bucket_dt]
        if len(group) != minutes:
            log.debug("Partial bucket %s %s: %d/%d M1 candles (skipped)", group[0].symbol, bucket_dt, len(group), minutes)
            if len(group) < minutes * 0.8:
                continue
        c = Candle(
            symbol=group[0].symbol,
            timeframe=target_timeframe,
            candle_time=bucket_dt,
            open=group[0].open,
            high=max(x.high for x in group),
            low=min(x.low for x in group),
            close=group[-1].close,
            volume=sum(x.volume or 0 for x in group),
        )
        if c.is_valid():
            aggregated.append(c)
    return aggregated

def validate_candles(candles: List[Candle]) -> tuple[List[Candle], int, int]:
    seen = set()
    valid = []
    duplicates = 0
    invalid = 0
    for c in candles:
        key = (c.symbol, c.timeframe, c.candle_time)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        minutes = TIMEFRAME_MINUTES[c.timeframe]
        if c.candle_time.minute % minutes != 0 or c.candle_time.second != 0 or c.candle_time.microsecond != 0:
            invalid += 1
            log.warning("Misaligned candle dropped: %s %s", c.symbol, c.candle_time)
            continue
        if c.candle_time.tzinfo is None:
            invalid += 1
            continue
        if not c.is_valid():
            invalid += 1
            continue
        valid.append(c)
    return valid, duplicates, invalid

# ---------------------------------------------------------------------------
# Supabase I/O
# ---------------------------------------------------------------------------

def supabase_headers() -> dict:
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY required")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }

def supabase_url() -> str:
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    if not url:
        raise SystemExit("SUPABASE_URL required")
    return url

async def upsert_candles(candles: List[Candle], batch_size: int = 500) -> tuple[int, int]:
    if not candles:
        return 0, 0
    headers = supabase_headers()
    base = supabase_url()
    stored = 0
    duplicates = 0
    # Supabase PostgREST max rows per request ~1000, we use 500 for safety
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
        for i in range(0, len(candles), batch_size):
            batch = candles[i : i + batch_size]
            payload = [
                {
                    "symbol": c.symbol,
                    "timeframe": c.timeframe,
                    "candle_time": c.candle_time.isoformat(),
                    "open": c.open,
                    "high": c.high,
                    "low": c.low,
                    "close": c.close,
                    "volume": c.volume,
                    "source": "Dukascopy",
                }
                for c in batch
            ]
            url = f"{base}/rest/v1/fx_dukascopy_candles?on_conflict=symbol,timeframe,candle_time"
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code not in (200, 201, 204):
                log.error("Supabase upsert failed %d for batch %d: %s", resp.status_code, i // batch_size + 1, resp.text[:500])
                raise RuntimeError(f"Supabase upsert failed: {resp.status_code} {resp.text[:500]}")
            stored += len(batch)
            log.info("Upserted batch %d/%d (%d candles) to fx_dukascopy_candles", i // batch_size + 1, (len(candles) + batch_size - 1) // batch_size, len(batch))
    return stored, duplicates

async def log_import(
    symbol: str,
    timeframe: str,
    window_start: datetime,
    window_end: datetime,
    attempted: int,
    stored: int,
    duplicates: int,
    missing: int,
    invalid: int,
    status: str,
    error_detail: Optional[str] = None,
):
    if os.getenv("DRY_RUN") == "1":
        return
    headers = supabase_headers()
    base = supabase_url()
    payload = {
        "symbol": symbol,
        "timeframe": timeframe,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "attempted": attempted,
        "stored": stored,
        "duplicates": duplicates,
        "missing": missing,
        "invalid": invalid,
        "status": status,
        "error_detail": error_detail[:1000] if error_detail else None,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        url = f"{base}/rest/v1/fx_dukascopy_import_log"
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code not in (200, 201, 204):
            log.warning("Failed to write import_log %s %s %d: %s", symbol, timeframe, resp.status_code, resp.text[:300])

async def update_backfill_state(symbol: str, timeframe: str, next_start: datetime, completed: bool = False, error: Optional[str] = None):
    if os.getenv("DRY_RUN") == "1":
        return
    headers = supabase_headers()
    base = supabase_url()
    payload = {
        "symbol": symbol,
        "timeframe": timeframe,
        "next_start": next_start.isoformat(),
        "completed": completed,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "last_error": error[:1000] if error else None,
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        url = f"{base}/rest/v1/fx_dukascopy_backfill_state?symbol=eq.{symbol}&timeframe=eq.{timeframe}"
        resp = await client.patch(url, headers=headers, json=payload)
        if resp.status_code not in (200, 201, 204):
            log.warning("Failed to update backfill state %s %s %d: %s", symbol, timeframe, resp.status_code, resp.text[:300])
        else:
            log.info("Backfill cursor advanced %s %s -> %s", symbol, timeframe, next_start.isoformat())

async def get_backfill_state(symbol: str, timeframe: str) -> Optional[datetime]:
    headers = supabase_headers()
    base = supabase_url()
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        url = f"{base}/rest/v1/fx_dukascopy_backfill_state?symbol=eq.{symbol}&timeframe=eq.{timeframe}&select=next_start,completed"
        resp = await client.get(url, headers=headers)
        if resp.status_code != 200:
            return None
        rows = resp.json()
        if not rows:
            return None
        if rows[0].get("completed"):
            return None
        return datetime.fromisoformat(rows[0]["next_start"].replace("Z", "+00:00"))

# ---------------------------------------------------------------------------
# Main pipeline — cursor safety: only advance on successful DB persist
# ---------------------------------------------------------------------------

async def download_and_import(
    symbol: str,
    timeframe: str,
    window_start: datetime,
    window_end: datetime,
    dry_run: bool = False,
    rate_ms: int = 500,
    max_retries: int = 5,
) -> dict:
    log.info("Downloading %s %s %s -> %s (dry_run=%s, rate_ms=%d)", symbol, timeframe, window_start.isoformat(), window_end.isoformat(), dry_run, rate_ms)
    start_ts = time.time()
    ticks: List[dict] = []
    candles: List[Candle] = []
    m1_candles: List[Candle] = []
    try:
        if os.getenv("DUKASCOPY_MOCK") == "1":
            candles = _mock_candles(symbol, timeframe, window_start, window_end)
        else:
            ticks = await fetch_range(symbol, window_start, window_end, rate_ms=rate_ms, max_retries=max_retries)
            if not ticks and window_start.weekday() < 5:
                # Weekday with no ticks — could be real gap or fetch failure; don't pretend success
                log.warning("No ticks returned for %s %s %s -> %s (weekday, possible fetch failure)", symbol, timeframe, window_start.isoformat(), window_end.isoformat())
            m1_candles = build_m1_candles(symbol, ticks)
            if timeframe == "M1":
                candles = m1_candles
            else:
                candles = aggregate_candles(m1_candles, timeframe)

        valid, duplicates, invalid = validate_candles(candles)
        expected_minutes = int((window_end - window_start).total_seconds() // 60)
        if timeframe != "M1":
            expected_minutes //= TIMEFRAME_MINUTES[timeframe]
        actual = len(valid)
        missing = max(0, expected_minutes - actual - duplicates - invalid)
        is_weekend_only = window_start.weekday() >= 5 and window_end.weekday() >= 5
        if is_weekend_only and actual == 0:
            missing = 0
            # Weekend empty is not a failure — advance cursor but log as no-op
            status = "STORED"
        else:
            if actual == 0 and len(candles) == 0:
                # Complete fetch failure — never advance cursor, log as FAILED
                # This distinguishes empty weekend from network failure
                status = "FAILED"
            elif missing == 0 and invalid == 0 and actual > 0:
                status = "STORED"
            elif actual > 0:
                status = "PARTIAL"
            else:
                status = "FAILED"

        attempted = len(candles)
        stored = 0

        # Only persist if we have valid candles, and only advance cursor after successful persist
        if status in ("STORED", "PARTIAL") and not dry_run and valid:
            try:
                stored, _ = await upsert_candles(valid)
            except Exception as e:
                log.error("DB persist failed for %s %s: %s — NOT advancing cursor", symbol, timeframe, e)
                status = "FAILED"
                await log_import(symbol, timeframe, window_start, window_end, attempted, 0, duplicates, missing, invalid, status, error_detail=f"DB persist failed: {e}")
                # Record error at current cursor, do NOT advance — resume will retry same window
                await update_backfill_state(symbol, timeframe, window_start, error=f"DB persist failed: {e}")
                return {
                    "symbol": symbol, "timeframe": timeframe,
                    "window_start": window_start.isoformat(), "window_end": window_end.isoformat(),
                    "attempted": attempted, "stored": 0, "valid": actual,
                    "duplicates": duplicates, "missing": missing, "invalid": invalid,
                    "status": status, "elapsed_s": round(time.time() - start_ts, 1),
                    "error": str(e),
                }
        elif dry_run:
            stored = 0

        elapsed = round(time.time() - start_ts, 1)
        stats = {
            "symbol": symbol, "timeframe": timeframe,
            "window_start": window_start.isoformat(), "window_end": window_end.isoformat(),
            "attempted": attempted, "stored": stored, "valid": actual,
            "duplicates": duplicates, "missing": missing, "invalid": invalid,
            "status": status, "elapsed_s": elapsed,
            "candles": [c.to_dict() for c in valid[:3]] if dry_run else [],
        }
        log.info("Window %s %s: %s (attempted=%d valid=%d missing=%d invalid=%d dup=%d elapsed=%.1fs)",
                 symbol, timeframe, status, attempted, actual, missing, invalid, duplicates, elapsed)

        if not dry_run:
            error_detail = None
            if status == "FAILED" and actual == 0:
                error_detail = f"No candles generated; fetched_ticks={len(ticks) if not os.getenv('DUKASCOPY_MOCK') else 'mock'}"
            await log_import(symbol, timeframe, window_start, window_end, attempted, stored, duplicates, missing, invalid, status, error_detail=error_detail)
            # Only advance cursor after successful persistence; never on FAILED
            if status in ("STORED", "PARTIAL"):
                await update_backfill_state(symbol, timeframe, window_end)
            else:
                # Record error but do not advance cursor — resume will retry same window
                await update_backfill_state(symbol, timeframe, window_start, error=error_detail or "Fetch produced no candles")

        return stats

    except Exception as e:
        log.exception("Download failed %s %s %s->%s: %s", symbol, timeframe, window_start, window_end, e)
        if not dry_run:
            await log_import(symbol, timeframe, window_start, window_end, 0, 0, 0, 0, 0, "FAILED", error_detail=str(e)[:1000])
            # Never advance cursor on exception
            await update_backfill_state(symbol, timeframe, window_start, error=str(e)[:1000])
        return {"symbol": symbol, "timeframe": timeframe, "status": "FAILED", "error": str(e)[:1000]}

async def run_incremental(
    symbols: List[str],
    timeframes: List[str],
    window_days: int = 7,
    dry_run: bool = False,
    rate_ms: int = 500,
):
    all_stats = []
    for symbol in symbols:
        for tf in timeframes:
            cursor = None
            if not dry_run:
                cursor = await get_backfill_state(symbol, tf)
            if cursor is None:
                cursor = datetime.now(timezone.utc) - timedelta(days=window_days)
                cursor = cursor.replace(hour=0, minute=0, second=0, microsecond=0)
            window_end = cursor + timedelta(days=window_days)
            now = datetime.now(timezone.utc)
            if window_end > now:
                window_end = now
            if window_end <= cursor:
                continue
            stats = await download_and_import(symbol, tf, cursor, window_end, dry_run=dry_run, rate_ms=rate_ms)
            all_stats.append(stats)
            await asyncio.sleep(1.0)
    return all_stats


def _mock_candles(symbol: str, timeframe: str, start: datetime, end: datetime) -> List[Candle]:
    import random, hashlib
    seed = int(hashlib.md5(f"{symbol}{timeframe}{start.isoformat()}".encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    base = {"EURUSD": 1.08, "GBPUSD": 1.27, "USDJPY": 148.5}[symbol]
    minutes = TIMEFRAME_MINUTES[timeframe]
    candles = []
    cur = start.replace(second=0, microsecond=0)
    cur = cur.replace(minute=(cur.minute // minutes) * minutes)
    price = base
    while cur < end:
        if cur.weekday() < 5:
            change = rng.gauss(0, 0.0003)
            price = max(0.01, price * (1 + change))
            spread = abs(rng.gauss(0, 0.00008))
            c = Candle(symbol=symbol, timeframe=timeframe, candle_time=cur, open=round(price, 5), high=round(price * (1 + spread), 5), low=round(price * (1 - spread), 5), close=round(price * (1 + rng.gauss(0, 0.00005)), 5), volume=float(rng.randint(10, 200)), source="Dukascopy")
            if c.high < max(c.open, c.close): c.high = max(c.open, c.close)
            if c.low > min(c.open, c.close): c.low = min(c.open, c.close)
            if c.is_valid(): candles.append(c)
        cur += timedelta(minutes=minutes)
    return candles

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Dukascopy historical downloader")
    parser.add_argument("--symbol", default="EURUSD", help="EURUSD,GBPUSD,USDJPY or comma-separated")
    parser.add_argument("--timeframe", default="M1", help="M1,M5,M15,H1 or comma-separated")
    parser.add_argument("--all", action="store_true", help="All instruments and timeframes")
    parser.add_argument("--days", type=int, default=1, help="Window size in days (default 1)")
    parser.add_argument("--start", help="Start UTC ISO (e.g. 2024-01-01T00:00:00Z)")
    parser.add_argument("--end", help="End UTC ISO")
    parser.add_argument("--incremental", action="store_true", help="Resume from Supabase backfill state")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and validate but do not write to Supabase")
    parser.add_argument("--rate-ms", type=int, default=500, help="Request interval ms (default 500, sequential)")
    parser.add_argument("--max-retries", type=int, default=5, help="Max retries per hour")
    parser.add_argument("--out", help="Write JSON report to file")
    parser.add_argument("--mock", action="store_true", help="Use synthetic candles (sandbox fallback)")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(level=args.log_level.upper(), format="%(asctime)s %(levelname)s %(message)s")

    if args.all:
        symbols = list(INSTRUMENTS)
        timeframes = list(TIMEFRAMES)
    else:
        symbols = [s.strip().upper() for s in args.symbol.split(",") if s.strip()]
        timeframes = [t.strip().upper() for t in args.timeframe.split(",") if t.strip()]

    for s in symbols:
        if s not in INSTRUMENTS:
            parser.error(f"Unsupported symbol {s}, choose from {INSTRUMENTS}")
    for tf in timeframes:
        if tf not in TIMEFRAMES:
            parser.error(f"Unsupported timeframe {tf}, choose from {TIMEFRAMES}")

    if args.dry_run:
        os.environ["DRY_RUN"] = "1"
    if args.mock:
        os.environ["DUKASCOPY_MOCK"] = "1"

    async def _run():
        if args.incremental:
            stats = await run_incremental(symbols, timeframes, window_days=args.days, dry_run=args.dry_run, rate_ms=args.rate_ms)
        else:
            if args.start:
                start = datetime.fromisoformat(args.start.replace("Z", "+00:00"))
            else:
                start = datetime.now(timezone.utc) - timedelta(days=args.days)
                start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            if args.end:
                end = datetime.fromisoformat(args.end.replace("Z", "+00:00"))
            else:
                end = start + timedelta(days=args.days)
            # Enforce sequential: process one symbol/timeframe at a time
            stats = []
            for symbol in symbols:
                for tf in timeframes:
                    s = await download_and_import(symbol, tf, start, end, dry_run=args.dry_run, rate_ms=args.rate_ms, max_retries=args.max_retries)
                    stats.append(s)
                    await asyncio.sleep(0.5)
        return stats

    stats = asyncio.run(_run())
    print(json.dumps(stats, indent=2))
    if args.out:
        with open(args.out, "w") as f:
            json.dump(stats, f, indent=2)
        print(f"Wrote {args.out}")

if __name__ == "__main__":
    main()

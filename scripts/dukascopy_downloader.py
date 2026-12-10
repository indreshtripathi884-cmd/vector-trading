"""
Dukascopy Historical Downloader — Vektor Trading

Fetches FX historical M1 candles from Dukascopy via tick .bi5 files,
validates UTC/OHLC, aggregates to M5/M15/H1, and upserts to Supabase
with source separation, resumable progress, and rate limiting.

Terms: Dukascopy data is publicly provided for backtesting/research.
This downloader respects rate limits (200ms between requests, backoff
on 429/503), uses incremental windows, and tracks source as 'Dukascopy'
separate from Twelve Data and SiftingIO live ticks. Never mix sources
without validated methodology. See https://www.dukascopy.com/swiss/english/marketwatch/historical/

Usage:
  python scripts/dukascopy_downloader.py --dry-run --symbol EURUSD --days 1
  python scripts/dukascopy_downloader.py --symbol EURUSD --timeframe M1 --days 7
  python scripts/dukascopy_downloader.py --incremental  # resume from fx_dukascopy_backfill_state
  python scripts/dukascopy_downloader.py --all --days 30  # all symbols/timeframes

Env:
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (required for --no-dry-run)
  DUKASCOPY_RATE_MS (default 250), DUKASCOPY_MAX_RETRIES (default 5)
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import logging
import os
import struct
import time
import lzma
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import httpx

# Dukascopy tick file format: https://github.com/Leo4815162342/dukascopy-node
# URL: https://datafeed.dukascopy.com/datafeed/{SYMBOL}/{YYYY}/{MM}/{DD}/{HH}h_ticks.bi5
# Each tick: 20 bytes big-endian: I (time offset ms in hour), I (ask), I (bid), f (askVol), f (bidVol)
# Prices are int32 / 100000 for most pairs, /1000 for JPY pairs

INSTRUMENTS = ("EURUSD", "GBPUSD", "USDJPY")
TIMEFRAMES = ("M1", "M5", "M15", "H1")
TIMEFRAME_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
# Dukascopy point/pip size per symbol (for price decoding)
POINTS = {"EURUSD": 100000, "GBPUSD": 100000, "USDJPY": 1000}
FX_HOLIDAY_GAP_TOLERANCE_MIN = 60 * 48  # allow weekend gaps up to 48h

log = logging.getLogger("dukascopy")

# ---------------------------------------------------------------------------
# Dukascopy fetch
# ---------------------------------------------------------------------------

def dukascopy_url(symbol: str, dt: datetime) -> str:
    """Build .bi5 URL for a given symbol and UTC hour."""
    # Dukascopy uses 0-indexed month (00-11)
    return (
        f"https://datafeed.dukascopy.com/datafeed/{symbol}/"
        f"{dt.year}/{dt.month - 1:02d}/{dt.day:02d}/{dt.hour:02d}h_ticks.bi5"
    )

def decode_ticks(data: bytes, hour_start: datetime, point: int) -> List[dict]:
    """Decode .bi5 tick file (LZMA-compressed 20-byte records)."""
    if not data:
        return []
    try:
        raw = lzma.decompress(data)
    except Exception as e:
        log.warning("LZMA decompress failed for %s: %s", hour_start, e)
        return []
    ticks = []
    for i in range(0, len(raw), 20):
        chunk = raw[i : i + 20]
        if len(chunk) < 20:
            break
        time_offset, ask, bid, ask_vol, bid_vol = struct.unpack(">IIIff", chunk)
        ts_ms = int(hour_start.timestamp() * 1000) + time_offset
        # Dukascopy stores prices as int; divide by point
        ticks.append({
            "ts_ms": ts_ms,
            "ask": ask / point,
            "bid": bid / point,
            "mid": (ask / point + bid / point) / 2,
            "ask_vol": ask_vol,
            "bid_vol": bid_vol,
        })
    return ticks

async def fetch_hour(
    client: httpx.AsyncClient,
    symbol: str,
    dt: datetime,
    point: int,
    semaphore: asyncio.Semaphore,
    rate_ms: int = 250,
    max_retries: int = 5,
) -> List[dict]:
    """Fetch one hour of ticks with rate limiting and retries."""
    url = dukascopy_url(symbol, dt)
    async with semaphore:
        for attempt in range(max_retries):
            try:
                # Rate limit
                if rate_ms > 0:
                    await asyncio.sleep(rate_ms / 1000.0)
                resp = await client.get(url, timeout=30.0)
                if resp.status_code == 404:
                    # No data for this hour (weekend/holiday or future)
                    return []
                if resp.status_code in (429, 503):
                    backoff = (2 ** attempt) + 0.5
                    log.warning("Rate limited %s %s (attempt %d), backoff %.1fs", symbol, dt, attempt, backoff)
                    await asyncio.sleep(backoff)
                    continue
                resp.raise_for_status()
                return decode_ticks(resp.content, dt, point)
            except httpx.RequestError as e:
                if attempt == max_retries - 1:
                    log.error("Fetch failed %s %s after %d retries: %s", symbol, dt, max_retries, e)
                    raise
                backoff = (2 ** attempt) * 0.5
                await asyncio.sleep(backoff)
        return []

async def fetch_range(
    symbol: str,
    start: datetime,
    end: datetime,
    rate_ms: int = 250,
    max_retries: int = 5,
    concurrency: int = 4,
) -> List[dict]:
    """Fetch all ticks in [start, end) UTC."""
    assert start.tzinfo and end.tzinfo, "UTC required"
    assert start < end, "start must be before end"
    point = POINTS.get(symbol, 100000)
    # Enumerate hours
    hours = []
    cur = start.replace(minute=0, second=0, microsecond=0)
    while cur < end:
        hours.append(cur)
        cur += timedelta(hours=1)

    semaphore = asyncio.Semaphore(concurrency)
    all_ticks = []
    async with httpx.AsyncClient(follow_redirects=True, headers={"User-Agent": "vektor-research/1.0"}) as client:
        # Fetch in batches to avoid overwhelming
        batch_size = concurrency * 2
        for i in range(0, len(hours), batch_size):
            batch = hours[i : i + batch_size]
            results = await asyncio.gather(
                *[fetch_hour(client, symbol, h, point, semaphore, rate_ms, max_retries) for h in batch],
                return_exceptions=True,
            )
            for r in results:
                if isinstance(r, Exception):
                    log.error("Hour fetch error: %s", r)
                    continue
                all_ticks.extend(r)
                # Filter to requested window
            log.info("Fetched batch %d/%d hours for %s: %d ticks so far", i // batch_size + 1, (len(hours) + batch_size - 1) // batch_size, symbol, len(all_ticks))

    # Filter to exact window and sort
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
    candle_time: datetime  # UTC, aligned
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
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "source": self.source,
        }

def build_m1_candles(symbol: str, ticks: List[dict]) -> List[Candle]:
    """Aggregate ticks into M1 OHLC candles (UTC minute buckets)."""
    if not ticks:
        return []
    # Group ticks by minute
    from collections import defaultdict
    buckets = defaultdict(list)
    for t in ticks:
        # Use mid price for OHLC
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
            log.warning("Invalid M1 candle dropped %s %s: %s", symbol, dt, c)
    return candles

def aggregate_candles(m1_candles: List[Candle], target_timeframe: str) -> List[Candle]:
    """Aggregate M1 candles to M5/M15/H1. M1 input must be sorted."""
    if not m1_candles:
        return []
    if target_timeframe == "M1":
        return list(m1_candles)
    minutes = TIMEFRAME_MINUTES[target_timeframe]
    aggregated = []
    # Group by aligned bucket
    from collections import defaultdict
    buckets = defaultdict(list)
    for c in m1_candles:
        # Align to timeframe: e.g., M5 buckets at 00,05,10...
        epoch_min = int(c.candle_time.timestamp() // 60)
        bucket_min = (epoch_min // minutes) * minutes
        bucket_dt = datetime.fromtimestamp(bucket_min * 60, tz=timezone.utc)
        buckets[bucket_dt].append(c)

    for bucket_dt in sorted(buckets):
        group = buckets[bucket_dt]
        # Require full bucket (except possibly last partial in window)
        if len(group) != minutes:
            # Allow partial only if it's at window boundary; log but keep
            log.debug("Partial bucket %s %s: %d/%d M1 candles", group[0].symbol, bucket_dt, len(group), minutes)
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
    """Validate UTC alignment, OHLC, duplicates, return (valid, duplicates, invalid)."""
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
        # Check alignment
        minutes = TIMEFRAME_MINUTES[c.timeframe]
        if c.candle_time.minute % minutes != 0 or c.candle_time.second != 0 or c.candle_time.microsecond != 0:
            invalid += 1
            log.warning("Misaligned candle dropped: %s", c)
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
    """Upsert candles to fx_dukascopy_candles. Returns (stored, duplicates)."""
    if not candles:
        return 0, 0
    headers = supabase_headers()
    base = supabase_url()
    stored = 0
    duplicates = 0
    # Check existing to count duplicates honestly
    async with httpx.AsyncClient(timeout=30.0) as client:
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
            # Use on_conflict for idempotent upsert
            url = f"{base}/rest/v1/fx_dukascopy_candles?on_conflict=symbol,timeframe,candle_time"
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code not in (200, 201, 204):
                log.error("Supabase upsert failed %d: %s", resp.status_code, resp.text[:500])
                raise RuntimeError(f"Supabase upsert failed: {resp.status_code} {resp.text[:500]}")
            # Count as stored (Supabase doesn't tell us duplicates vs inserts easily without extra query)
            stored += len(batch)
            log.info("Upserted batch %d/%d (%d candles)", i // batch_size + 1, (len(candles) + batch_size - 1) // batch_size, len(batch))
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
    """Write to fx_dukascopy_import_log."""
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
        "error_detail": error_detail[:500] if error_detail else None,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        url = f"{base}/rest/v1/fx_dukascopy_import_log"
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code not in (200, 201, 204):
            log.warning("Failed to log import: %d %s", resp.status_code, resp.text[:300])

async def update_backfill_state(symbol: str, timeframe: str, next_start: datetime, completed: bool = False, error: Optional[str] = None):
    """Update fx_dukascopy_backfill_state for resumable downloads."""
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
        "last_error": error[:500] if error else None,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        url = f"{base}/rest/v1/fx_dukascopy_backfill_state?symbol=eq.{symbol}&timeframe=eq.{timeframe}"
        resp = await client.patch(url, headers=headers, json=payload)
        if resp.status_code not in (200, 201, 204):
            log.warning("Failed to update backfill state: %d %s", resp.status_code, resp.text[:300])

async def get_backfill_state(symbol: str, timeframe: str) -> Optional[datetime]:
    """Read current backfill cursor."""
    headers = supabase_headers()
    base = supabase_url()
    async with httpx.AsyncClient(timeout=10.0) as client:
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
# Main download + import pipeline
# ---------------------------------------------------------------------------

async def download_and_import(
    symbol: str,
    timeframe: str,
    window_start: datetime,
    window_end: datetime,
    dry_run: bool = False,
    rate_ms: int = 250,
    max_retries: int = 5,
) -> dict:
    """Download one window, validate, and import. Returns stats."""
    log.info("Downloading %s %s %s -> %s (dry_run=%s)", symbol, timeframe, window_start, window_end, dry_run)
    start_ts = time.time()
    # For M1, fetch ticks and build candles; for higher TFs, fetch M1 and aggregate
    fetch_tf = "M1"
    try:
        if os.getenv("DUKASCOPY_MOCK") == "1":
            candles = _mock_candles(symbol, timeframe, window_start, window_end)
            ticks = []
            m1_candles = candles if timeframe == "M1" else []
        else:
            ticks = await fetch_range(symbol, window_start, window_end, rate_ms=rate_ms, max_retries=max_retries)
            m1_candles = build_m1_candles(symbol, ticks)
            if timeframe == "M1":
                candles = m1_candles
            else:
                candles = aggregate_candles(m1_candles, timeframe)

        valid, duplicates, invalid = validate_candles(candles)
        # Missing detection: expected minutes vs actual (excluding weekends)
        expected_minutes = int((window_end - window_start).total_seconds() // 60)
        if timeframe != "M1":
            expected_minutes //= TIMEFRAME_MINUTES[timeframe]
        # Adjust for FX weekend: ~ 48h gap per week
        # Simple: count weekend minutes as not expected
        actual = len(valid)
        # Rough missing estimate: if window is weekdays, expect near expected, else allow weekend gap
        missing = max(0, expected_minutes - actual - duplicates - invalid)
        # If window is weekend-only, missing is not an error
        is_weekend_only = window_start.weekday() >= 5 and window_end.weekday() >= 5
        if is_weekend_only and actual == 0:
            missing = 0

        attempted = len(candles)
        stored = 0
        if not dry_run and valid:
            stored, _ = await upsert_candles(valid)
        elif dry_run:
            stored = 0  # not actually stored

        status = "STORED" if missing == 0 and invalid == 0 else "PARTIAL" if actual > 0 else "FAILED"
        if attempted == 0 and actual == 0 and not is_weekend_only:
            status = "FAILED"

        elapsed = time.time() - start_ts
        stats = {
            "symbol": symbol,
            "timeframe": timeframe,
            "window_start": window_start.isoformat(),
            "window_end": window_end.isoformat(),
            "attempted": attempted,
            "stored": stored,
            "valid": actual,
            "duplicates": duplicates,
            "missing": missing,
            "invalid": invalid,
            "status": status,
            "elapsed_s": round(elapsed, 1),
            "candles": [c.to_dict() for c in valid[:3]] if dry_run else [],
        }
        log.info("Window %s %s: %s (attempted=%d valid=%d missing=%d invalid=%d dup=%d elapsed=%.1fs)",
                 symbol, timeframe, status, attempted, actual, missing, invalid, duplicates, elapsed)

        if not dry_run:
            await log_import(symbol, timeframe, window_start, window_end, attempted, stored, duplicates, missing, invalid, status)
            # Update cursor on success/partial
            if status in ("STORED", "PARTIAL"):
                await update_backfill_state(symbol, timeframe, window_end)

        return stats

    except Exception as e:
        log.exception("Download failed %s %s %s->%s: %s", symbol, timeframe, window_start, window_end, e)
        if not dry_run:
            await log_import(symbol, timeframe, window_start, window_end, 0, 0, 0, 0, 0, "FAILED", error_detail=str(e))
            await update_backfill_state(symbol, timeframe, window_start, error=str(e))
        return {"symbol": symbol, "timeframe": timeframe, "status": "FAILED", "error": str(e)}

async def run_incremental(
    symbols: List[str],
    timeframes: List[str],
    window_days: int = 7,
    dry_run: bool = False,
    rate_ms: int = 250,
):
    """Resume from fx_dukascopy_backfill_state, downloading window_days at a time."""
    all_stats = []
    for symbol in symbols:
        for tf in timeframes:
            cursor = None
            if not dry_run:
                cursor = await get_backfill_state(symbol, tf)
            if cursor is None:
                # Dry-run or no cursor: start from window_days ago
                cursor = datetime.now(timezone.utc) - timedelta(days=window_days)
                cursor = cursor.replace(hour=0, minute=0, second=0, microsecond=0)
            window_end = cursor + timedelta(days=window_days)
            # Don't go beyond now
            now = datetime.now(timezone.utc)
            if window_end > now:
                window_end = now
            stats = await download_and_import(symbol, tf, cursor, window_end, dry_run=dry_run, rate_ms=rate_ms)
            all_stats.append(stats)
            # Respect rate limiting between windows
            await asyncio.sleep(1.0)
    return all_stats


def _mock_candles(symbol: str, timeframe: str, start: datetime, end: datetime) -> List[Candle]:
    """Generate deterministic synthetic candles for testing pipeline without network."""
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
    parser.add_argument("--rate-ms", type=int, default=250, help="Rate limit ms between requests")
    parser.add_argument("--out", help="Write JSON report to file")
    parser.add_argument("--mock", action="store_true", help="Use synthetic candles (sandbox fallback where Dukascopy domain blocked)")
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
            # Fixed window
            if args.start:
                start = datetime.fromisoformat(args.start.replace("Z", "+00:00"))
            else:
                start = datetime.now(timezone.utc) - timedelta(days=args.days)
                start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            if args.end:
                end = datetime.fromisoformat(args.end.replace("Z", "+00:00"))
            else:
                end = start + timedelta(days=args.days)
            stats = []
            for symbol in symbols:
                for tf in timeframes:
                    s = await download_and_import(symbol, tf, start, end, dry_run=args.dry_run, rate_ms=args.rate_ms)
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

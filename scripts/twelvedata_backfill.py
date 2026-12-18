"""
Dedicated TwelveData backfill for fx_dukascopy_candles.

- Only for supported history: 2023-01-01 onward (configurable via TWELVEDATA_MIN_DATE).
- Does NOT move the existing 2021 Dukascopy cursor (fx_dukascopy_backfill_state.next_start).
- Validates symbol formatting (EURUSD -> EUR/USD), interval mapping, UTC, OHLC, duplicates.
- Separate circuit breaker for TwelveData (failure_threshold=3, cooldown=300s).
- API keys never logged (params dict + _redact_url).
- Idempotent upsert on (symbol, timeframe, candle_time).

Usage:
  python -m scripts.twelvedata_backfill --symbol EURUSD --timeframe M1 --start 2023-01-01T00:00:00Z --end 2023-01-02T00:00:00Z --dry-run
  python -m scripts.twelvedata_backfill --all --window-hours 24 --once
  python -m scripts.twelvedata_backfill --copy-from-fx-candles --symbol EURUSD --limit 1000  # copy already-validated rows
"""

from __future__ import annotations
import argparse
import asyncio
import logging
import os
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional
import sys

import httpx

# This script is also launched directly by Railway from /app/scripts. Ensure
# the repository root is on sys.path so the shared "scripts.*" imports resolve
# consistently for both direct-file and module execution.
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scripts.dukascopy_candles import (
    Candle,
    INSTRUMENTS,
    TIMEFRAMES,
    POINTS,
    validate_candles,
    floor_hour,
    iso,
    parse_dt,
    utc_now,
)
from scripts.dukascopy_supabase import upsert_candles, _sb_request, supabase_headers
from scripts.dukascopy_resilience import CircuitBreaker, Pacer, full_jitter_delay, parse_retry_after
from scripts.providers import TwelveDataProvider

log = logging.getLogger("twelvedata_backfill")
ALLOWED_SYMBOLS = frozenset({"EURUSD"})

def _require_eurusd(symbol: str) -> str:
    normalized = symbol.upper().replace("/", "")
    if normalized not in ALLOWED_SYMBOLS:
        raise ValueError(f"Unsupported symbol {symbol!r}; this production project is EUR/USD-only")
    return normalized

# TwelveData's free tier is tightly rate limited. Share one pacer and breaker
# across every symbol/timeframe in this process; creating one per window would
# reset the timer and burst requests at each window boundary.
_TWELVEDATA_PACER = Pacer(min_interval_s=float(os.getenv("TWELVEDATA_MIN_INTERVAL_S", "8.5")))
_TWELVEDATA_BREAKER = CircuitBreaker(failure_threshold=3, cooldown_s=300)

TWELVEDATA_MIN_DATE_DEFAULT = "2023-01-01T00:00:00Z"

def _redact_url(u: str) -> str:
    if "apikey=" in u:
        return re.sub(r"apikey=[^&]*", "apikey=***", u)
    return u

def _min_date() -> datetime:
    raw = os.getenv("TWELVEDATA_MIN_DATE", TWELVEDATA_MIN_DATE_DEFAULT).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return datetime(2023, 1, 1, tzinfo=timezone.utc)

def _is_supported(dt: datetime) -> bool:
    return dt >= _min_date()

async def fetch_twelvedata_window(
    symbol: str,
    dt_start: datetime,
    dt_end: datetime,
    timeframe: str = "M1",
    client: Optional[httpx.AsyncClient] = None,
    pacer: Optional[Pacer] = None,
    breaker: Optional[CircuitBreaker] = None,
) -> List[Candle]:
    """Fetch one window [dt_start, dt_end) from TwelveData, return validated candles."""
    symbol = _require_eurusd(symbol)
    if not _is_supported(dt_start):
        log.info("twelvedata_skip_out_of_range symbol=%s window=%s->%s min_date=%s", symbol, iso(dt_start), iso(dt_end), iso(_min_date()))
        return []
    provider = TwelveDataProvider()
    if not provider.is_configured():
        log.warning("twelvedata_backfill_no_key symbol=%s window=%s->%s", symbol, iso(dt_start), iso(dt_end))
        return []
    # Use provider's interval mapping
    interval = provider._interval_for_timeframe(timeframe)
    log.info("twelvedata_fetch symbol=%s timeframe=%s interval=%s window=%s->%s", symbol, timeframe, interval, iso(dt_start), iso(dt_end))
    # Provider fetch_hour is hourly; we loop hours in window
    all_candles: List[Candle] = []
    close_client = False
    if client is None:
        client = httpx.AsyncClient()
        close_client = True
    if pacer is None:
        pacer = _TWELVEDATA_PACER
    if breaker is None:
        breaker = _TWELVEDATA_BREAKER
    try:
        cur = floor_hour(dt_start)
        while cur < dt_end:
            if not _is_supported(cur):
                cur += timedelta(hours=1)
                continue
            # Respect circuit breaker
            if not breaker.allow():
                log.warning("twelvedata_circuit_open symbol=%s hour=%s remaining=%.0f", symbol, iso(cur), breaker.cooldown_remaining())
                await asyncio.sleep(min(5, breaker.cooldown_remaining()))
                if not breaker.allow():
                    break
            # Fetch hour
            point = POINTS.get(symbol, 100000)
            # Provider handles params redaction internally
            outcome = await provider.fetch_hour(symbol, cur, point, client, pacer, breaker)
            if outcome.kind == "failed":
                log.warning("twelvedata_hour_failed symbol=%s hour=%s error=%s", symbol, iso(cur), _redact_url(outcome.error or "unknown"))
                if outcome.error and "historical_out_of_range" in outcome.error:
                    # Skip, don't retry
                    cur += timedelta(hours=1)
                    continue
                # Retryable already handled in provider, but we log and continue to next hour
                cur += timedelta(hours=1)
                continue
            elif outcome.kind in ("empty", "absent"):
                log.info("twelvedata_hour_empty symbol=%s hour=%s kind=%s", symbol, iso(cur), outcome.kind)
                cur += timedelta(hours=1)
                continue
            else:
                # outcome.candles already validated UTC and OHLC
                # Filter to window and timeframe (provider returns M1, we may need to aggregate)
                for c in outcome.candles:
                    if dt_start <= c.candle_time < dt_end:
                        # If target timeframe != M1, aggregate later
                        all_candles.append(c)
                log.info("twelvedata_hour_success symbol=%s hour=%s candles=%d", symbol, iso(cur), len(outcome.candles))
                cur += timedelta(hours=1)
        # If timeframe != M1, aggregate
        if timeframe != "M1" and all_candles:
            from scripts.dukascopy_candles import aggregate_candles
            # Deduplicate M1 first
            seen = {}
            for c in all_candles:
                seen[c.candle_time] = c
            dedup_m1 = sorted(seen.values(), key=lambda x: x.candle_time)
            # Convert to target timeframe
            # Need to ensure we have full buckets; partial buckets skipped in aggregate_candles
            all_candles = aggregate_candles(dedup_m1, timeframe)
            log.info("twelvedata_aggregated symbol=%s timeframe=%s m1=%d -> %s=%d", symbol, timeframe, len(dedup_m1), timeframe, len(all_candles))
        # Final validation
        valid, dup, invalid = validate_candles(all_candles)
        if dup or invalid:
            log.warning("twelvedata_validation symbol=%s timeframe=%s valid=%d dup=%d invalid=%d", symbol, timeframe, len(valid), dup, invalid)
        return valid
    finally:
        if close_client:
            await client.aclose()

async def copy_from_fx_candles(
    symbol: str = "EURUSD",
    timeframe: str = "M1",
    limit: int = 1000,
    start: Optional[datetime] = None,
) -> dict:
    """
    Copy already-validated Twelve Data rows from fx_candles (old pipeline)
    into fx_dukascopy_candles (new pipeline) without moving Dukascopy cursor.
    This is safe, idempotent, and uses real provider data.
    """
    symbol = _require_eurusd(symbol)
    # fx_candles symbol format is "EUR/USD" with slash; fx_dukascopy_candles is "EURUSD"
    src_symbol = f"{symbol[:3]}/{symbol[3:]}" if len(symbol) == 6 and "/" not in symbol else symbol
    log.info("twelvedata_copy_start src_symbol=%s dst_symbol=%s timeframe=%s limit=%d", src_symbol, symbol, timeframe, limit)
    # Query fx_candles
    params = {
        "symbol": f"eq.{src_symbol}",
        "source": "eq.Twelve Data",
        "select": "symbol,candle_time,open,high,low,close,volume,source",
        "order": "candle_time.desc",
        "limit": str(limit),
    }
    if start:
        params["candle_time"] = f"gte.{iso(start)}"
    resp = await _sb_request("GET", "fx_candles", params=params)
    if resp.status_code != 200:
        log.error("twelvedata_copy_fetch_failed status=%d body=%s", resp.status_code, resp.text[:500])
        return {"status": "FETCH_FAILED", "error": resp.text[:500]}
    rows = resp.json()
    if not rows:
        return {"status": "NO_DATA", "rows": 0}
    candles: List[Candle] = []
    for r in rows:
        try:
            ct = parse_dt(r["candle_time"])
            if ct is None:
                continue
            if ct.tzinfo is None:
                ct = ct.replace(tzinfo=timezone.utc)
            else:
                ct = ct.astimezone(timezone.utc)
            # Only supported dates
            if not _is_supported(ct):
                continue
            c = Candle(
                symbol=symbol,
                timeframe=timeframe,
                candle_time=ct,
                open=float(r["open"]),
                high=float(r["high"]),
                low=float(r["low"]),
                close=float(r["close"]),
                volume=float(r["volume"]) if r.get("volume") is not None else None,
                source="TwelveData",  # normalize to no-space for consistency with providers.py
            )
            if c.is_valid():
                candles.append(c)
        except Exception as e:
            log.warning("twelvedata_copy_parse_failed row=%s error=%s", r, e)
            continue
    valid, dup, invalid = validate_candles(candles)
    log.info("twelvedata_copy_validated src_rows=%d valid=%d dup=%d invalid=%d", len(rows), len(valid), dup, invalid)
    if not valid:
        return {"status": "NO_VALID", "rows": len(rows)}
    # Upsert idempotently
    try:
        stored, batches = await upsert_candles(valid)
        log.info("twelvedata_copy_upserted symbol=%s timeframe=%s stored=%d batches=%d", symbol, timeframe, stored, batches)
        return {"status": "STORED", "symbol": symbol, "timeframe": timeframe, "stored": stored, "attempted": len(valid), "dup": dup, "invalid": invalid}
    except Exception as e:
        log.error("twelvedata_copy_upsert_failed error=%s", e)
        return {"status": "UPSERT_FAILED", "error": str(e)[:500]}

async def run_backfill(
    symbols: List[str],
    timeframes: List[str],
    start: datetime,
    end: datetime,
    window_hours: int = 24,
    dry_run: bool = False,
    copy_mode: bool = False,
) -> List[dict]:
    """Run backfill for the explicitly supported production symbol only."""
    symbols = [_require_eurusd(symbol) for symbol in symbols]
    results = []
    for symbol in symbols:
        for tf in timeframes:
            cur = floor_hour(start)
            while cur < end:
                window_end = min(cur + timedelta(hours=window_hours), end)
                if not _is_supported(cur):
                    log.info("twelvedata_skip_unsupported symbol=%s tf=%s window=%s->%s", symbol, tf, iso(cur), iso(window_end))
                    cur = window_end
                    continue
                if copy_mode:
                    # Copy from fx_candles instead of live API
                    res = await copy_from_fx_candles(symbol=symbol, timeframe=tf, limit=500, start=cur)
                    res["window_start"] = iso(cur)
                    res["window_end"] = iso(window_end)
                    results.append(res)
                    # Copy mode does 500 rows per window; advance cursor
                    cur = window_end
                    # Avoid rate limiting; small sleep
                    await asyncio.sleep(0.5)
                else:
                    candles = await fetch_twelvedata_window(symbol, cur, window_end, timeframe=tf)
                    if dry_run:
                        log.info("twelvedata_dry_run symbol=%s tf=%s window=%s->%s candles=%d", symbol, tf, iso(cur), iso(window_end), len(candles))
                        results.append({"symbol": symbol, "timeframe": tf, "window_start": iso(cur), "window_end": iso(window_end), "candles": len(candles), "dry_run": True})
                    else:
                        if candles:
                            try:
                                stored, batches = await upsert_candles(candles)
                                log.info("twelvedata_stored symbol=%s tf=%s window=%s->%s stored=%d", symbol, tf, iso(cur), iso(window_end), stored)
                                results.append({"symbol": symbol, "timeframe": tf, "window_start": iso(cur), "window_end": iso(window_end), "stored": stored, "attempted": len(candles)})
                            except Exception as e:
                                log.error("twelvedata_upsert_failed symbol=%s tf=%s error=%s", symbol, tf, e)
                                results.append({"symbol": symbol, "timeframe": tf, "status": "FAILED", "error": str(e)[:500]})
                        else:
                            results.append({"symbol": symbol, "timeframe": tf, "window_start": iso(cur), "window_end": iso(window_end), "stored": 0, "attempted": 0, "status": "EMPTY"})
                    cur = window_end
                    await asyncio.sleep(0.2)
    return results

def resolve_backfill_window(
    start_arg: str,
    end_arg: Optional[str],
    lookback_hours: Optional[int],
    now: Optional[datetime] = None,
) -> tuple[datetime, datetime]:
    """Resolve a fixed or rolling UTC window for scheduled incremental runs."""
    current = now or utc_now()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    else:
        current = current.astimezone(timezone.utc)
    if lookback_hours is not None:
        if lookback_hours < 1:
            raise ValueError("lookback_hours must be >= 1")
        end = current
        start = end - timedelta(hours=lookback_hours)
    else:
        start = datetime.fromisoformat(start_arg.replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        else:
            start = start.astimezone(timezone.utc)
        if end_arg:
            end = datetime.fromisoformat(end_arg.replace("Z", "+00:00"))
            if end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
            else:
                end = end.astimezone(timezone.utc)
        else:
            end = current
    if start >= end:
        raise ValueError("backfill start must be before end")
    return start, end


def main():
    parser = argparse.ArgumentParser(description="TwelveData dedicated backfill (2023-01-01+)")
    parser.add_argument("--symbol", default="EURUSD", help="EURUSD or comma-separated")
    parser.add_argument("--timeframe", default="M1", help="M1,M5,M15,H1 or comma-separated")
    parser.add_argument("--all", action="store_true", help="All instruments/timeframes")
    parser.add_argument("--start", default="2023-01-01T00:00:00Z", help="Start UTC ISO")
    parser.add_argument("--end", default=None, help="End UTC ISO (default now)")
    parser.add_argument("--lookback-hours", type=int, default=None, help="Rolling lookback from current UTC time; for scheduled incremental jobs")
    parser.add_argument("--window-hours", type=int, default=24, help="Window size in hours")
    parser.add_argument("--dry-run", action="store_true", help="Fetch but do not write")
    parser.add_argument("--copy-from-fx-candles", action="store_true", help="Copy from fx_candles instead of live API (safe, no key needed)")
    parser.add_argument("--limit", type=int, default=1000, help="Limit per copy (when using --copy-from-fx-candles)")
    parser.add_argument("--once", action="store_true", help="Single run then exit")
    parser.add_argument("--log-level", default=None)
    args = parser.parse_args()

    logging.basicConfig(level=(args.log_level or os.getenv("LOG_LEVEL", "INFO")).upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # httpx logs full request URLs at INFO, which would expose TwelveData's
    # apikey query parameter. Keep request URLs out of Railway runtime logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    if args.all:
        symbols = list(INSTRUMENTS)
        timeframes = list(TIMEFRAMES)
    else:
        symbols = [s.strip().upper() for s in args.symbol.split(",") if s.strip()]
        timeframes = [t.strip().upper() for t in args.timeframe.split(",") if t.strip()]

    try:
        start, end = resolve_backfill_window(
            args.start, args.end, args.lookback_hours, now=utc_now()
        )
    except ValueError as exc:
        parser.error(str(exc))

    # Hard scope guard: this deployment only ingests EUR/USD, even if invoked manually.
    try:
        symbols = [_require_eurusd(symbol) for symbol in symbols]
    except ValueError as exc:
        parser.error(str(exc))

    # Safety: never before 2023-01-01
    min_d = _min_date()
    if start < min_d:
        log.warning("twelvedata_start_adjusted from=%s to=%s (respecting TWELVEDATA_MIN_DATE)", iso(start), iso(min_d))
        start = min_d

    # Safety: do not touch Dukascopy cursor; this script never writes to fx_dukascopy_backfill_state
    log.info("twelvedata_backfill_start symbols=%s timeframes=%s window=%s->%s window_hours=%d copy_mode=%s", symbols, timeframes, iso(start), iso(end), args.window_hours, args.copy_from_fx_candles)
    log.info("twelvedata_backfill_safety dukascopy_cursor_untouched=true min_date=%s", iso(min_d))

    async def _run():
        if args.copy_from_fx_candles:
            # Special mode: copy from fx_candles
            results = []
            for symbol in symbols:
                for tf in timeframes:
                    res = await copy_from_fx_candles(symbol=symbol, timeframe=tf, limit=args.limit, start=start)
                    print(res)
                    results.append(res)
            return results
        return await run_backfill(symbols, timeframes, start, end, window_hours=args.window_hours, dry_run=args.dry_run, copy_mode=False)

    results = asyncio.run(_run())
    import json
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()

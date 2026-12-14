"""
Dukascopy Historical Downloader - Vektor Trading

Fetches FX historical candles from Dukascopy tick ``.bi5`` files, validates
UTC/OHLC, aggregates to M1/M5/M15/H1, and upserts to Supabase.

Reliability model
-----------------
* Requests are sequential by default (one global pacer, one connection).
* HTTP 429/500/502/503/504 are retried with exponential backoff and full
  jitter. ``Retry-After`` (seconds or HTTP-date) is always honoured.
* Connect/read timeouts and TLS/network errors are retried.
* A circuit breaker stops all traffic after repeated failures, waits a long
  cooldown and then probes once before resuming.
* Every attempt writes one structured log line.
* A failed hour is never reported as a successful empty hour. Definitive
  provider answers (HTTP 200 with a body, HTTP 200 empty, HTTP 404) are
  ``data``/``empty``/``absent``; everything else is ``failed``.
* Failed hours go to a durable retry queue (``fx_dukascopy_failed_hours``).
  The cursor never moves past a failed hour until it is resolved or declared
  permanent (dead letter). Permanent hours are reported as gaps.
* Cursors are hour-aligned and updated with an optimistic lock so two workers
  cannot process the same symbol/timeframe at the same time.
* Inserts are idempotent (upsert on the existing primary key).

URL: https://datafeed.dukascopy.com/datafeed/{SYMBOL}/{YYYY}/{MM}/{DD}/{HH}h_ticks.bi5
BI5: LZMA-compressed 20-byte records: I time_offset_ms, I ask, I bid, f askVol, f bidVol
"""

from __future__ import annotations

import sys as _sys

if __package__ in (None, ""):  # allow `python scripts/dukascopy_downloader.py`
    import os as _os

    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import asyncio
import hashlib
import json
import logging
import os
import random
import socket
import time
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

import httpx

from scripts.dukascopy_candles import (  # noqa: F401  (re-exported)
    DEFAULT_BACKFILL_START,
    INSTRUMENTS,
    MAX_HOURS_PER_REQUEST,
    POINTS,
    TIMEFRAME_MINUTES,
    TIMEFRAMES,
    Candle,
    aggregate_candles,
    backfill_start as _backfill_start,
    build_candles,
    build_m1_candles,
    ceil_hour as _ceil_hour,
    decode_ticks,
    dukascopy_url,
    env_float as _env_float,
    env_int as _env_int,
    expected_trading_bars,
    floor_hour as _floor_hour,
    iso as _iso,
    parse_dt as _parse_dt,
    utc_now as _utc_now,
    validate_candles,
)
from scripts.dukascopy_resilience import (
    KIND_ABSENT,
    KIND_DATA,
    KIND_EMPTY,
    KIND_FAILED,
    RETRYABLE_STATUS as RESILIENCE_RETRYABLE_STATUS,
    CircuitBreaker,
    FetchOutcome,
    Pacer,
    datafeed_user_agent,
    full_jitter_delay,
    http_get,
)
from scripts import dukascopy_supabase as _supabase
from scripts.dukascopy_supabase import (  # noqa: F401  (re-exported)
    compute_provider_status,
    count_rows,
    due_failed_hours,
    ensure_backfill_state,
    get_backfill_state,
    get_failed_hours,
    get_state_row,
    log_import,
    mark_failed_hour,
    mark_gap_permanent,
    record_failed_hour,
    record_gap,
    release_lock,
    resolve_gap,
    retry_queue_available,
    supabase_headers,
    supabase_url,
    try_lock,
    update_backfill_state,
    update_provider_health,
    upsert_candles,
)

RETRYABLE_STATUS = set(RESILIENCE_RETRYABLE_STATUS)

log = logging.getLogger("dukascopy")

# Global sequential state - one request in flight per process.
_REQUEST_LOCK = asyncio.Lock()
_LAST_REQUEST_AT = 0.0

# Shared circuit breaker / pacer for the provider.
_BREAKER: Optional[CircuitBreaker] = None
_PACER: Optional[Pacer] = None


def get_breaker() -> CircuitBreaker:
    global _BREAKER
    if _BREAKER is None:
        _BREAKER = CircuitBreaker(
            failure_threshold=_env_int("DUKASCOPY_BREAKER_THRESHOLD", 5),
            cooldown_s=_env_float("DUKASCOPY_BREAKER_COOLDOWN_S", 900.0),
            max_cooldown_s=_env_float("DUKASCOPY_BREAKER_MAX_COOLDOWN_S", 3600.0),
        )
    return _BREAKER


def get_pacer() -> Pacer:
    global _PACER
    if _PACER is None:
        _PACER = Pacer(min_interval_s=_env_float("DUKASCOPY_RATE_MS", 3000.0) / 1000.0)
    return _PACER


def reset_runtime_state() -> None:
    """Reset process-level pacing/breaker state. Used by tests and on restart."""
    global _BREAKER, _PACER, _LAST_REQUEST_AT
    _BREAKER = None
    _PACER = None
    _LAST_REQUEST_AT = 0.0


def _retry_backoff(attempt: int, retry_after: Optional[float] = None) -> float:
    """Legacy helper kept for callers/tests. Full-jitter exponential backoff."""
    if retry_after is not None and retry_after > 0:
        return min(retry_after, 300.0) + random.uniform(0, 1.0)
    return full_jitter_delay(attempt, base=1.0, cap=60.0)


def _http_timeout() -> httpx.Timeout:
    # Separate connect/read/write/pool timeouts. Connect is critical for TLS
    # handshake failures; read for BI5 body. Write/pool derived from connect.
    read = _env_float("DUKASCOPY_READ_TIMEOUT_S", 20.0)
    connect = _env_float("DUKASCOPY_CONNECT_TIMEOUT_S", 8.0)
    write = _env_float("DUKASCOPY_WRITE_TIMEOUT_S", 10.0)
    pool = _env_float("DUKASCOPY_POOL_TIMEOUT_S", 10.0)
    return httpx.Timeout(connect=connect, read=read, write=write, pool=pool)


def _http_limits() -> httpx.Limits:
    # Single connection, keepalive 1 for provider friendliness; allows pooling
    # while keeping concurrency bounded.
    return httpx.Limits(
        max_connections=_env_int("DUKASCOPY_MAX_CONNECTIONS", 1),
        max_keepalive_connections=_env_int("DUKASCOPY_MAX_KEEPALIVE", 1),
    )


async def fetch_hour_outcome(
    client: httpx.AsyncClient,
    symbol: str,
    dt: datetime,
    point: int,
    rate_ms: int = 3000,
    max_retries: int = 5,
) -> Tuple[List[dict], FetchOutcome]:
    """Fetch one hour and return (ticks, outcome). Never raises."""
    pacer = get_pacer()
    pacer.min_interval_s = max(0.0, rate_ms / 1000.0)
    outcome = await http_get(
        client,
        dukascopy_url(symbol, dt),
        hour=dt,
        symbol=symbol,
        pacer=pacer,
        breaker=get_breaker(),
        max_attempts=max_retries,
        base_delay=_env_float("DUKASCOPY_BACKOFF_BASE_S", 1.0),
        max_delay=_env_float("DUKASCOPY_BACKOFF_MAX_S", 60.0),
        timeout=_http_timeout(),
    )
    if outcome.kind == KIND_DATA:
        return decode_ticks(outcome.content, dt, point), outcome
    return [], outcome


async def fetch_hour_via_provider(
    client: httpx.AsyncClient,
    symbol: str,
    dt: datetime,
    point: int,
    rate_ms: int = 3000,
    max_retries: int = 5,
):
    """Fetch via provider registry (primary+fallback). Returns ProviderOutcome."""
    from scripts.providers import get_registry

    pacer = get_pacer()
    pacer.min_interval_s = max(0.0, rate_ms / 1000.0)
    registry = get_registry()
    return await registry.fetch_hour(symbol, dt, point, client, pacer, get_breaker(), rate_ms=rate_ms, max_retries=max_retries)


async def fetch_hour(
    client: httpx.AsyncClient,
    symbol: str,
    dt: datetime,
    point: int,
    rate_ms: int = 3000,
    max_retries: int = 5,
) -> List[dict]:
    """Legacy wrapper: returns ticks, [] for resolved-empty and for failures."""
    ticks, outcome = await fetch_hour_outcome(client, symbol, dt, point, rate_ms, max_retries)
    if outcome.kind == KIND_FAILED:
        log.error(
            "Hour fetch failed %s %s after %d attempts: %s",
            symbol, dt.isoformat(), outcome.attempts, outcome.error,
        )
    return ticks


async def fetch_range(
    symbol: str,
    start: datetime,
    end: datetime,
    rate_ms: int = 3000,
    max_retries: int = 5,
    report: Optional[List[FetchOutcome]] = None,
) -> List[dict]:
    """Fetch every hour in [start, end) sequentially (no concurrency).

    When ``report`` is given it is filled with one ``FetchOutcome`` per hour so
    the caller can tell failed hours from genuinely empty ones.
    """
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("UTC-aware datetimes required")
    if start >= end:
        return []
    point = POINTS.get(symbol, 100000)
    hours = []
    cur = _floor_hour(start)
    while cur < end:
        hours.append(cur)
        cur += timedelta(hours=1)

    # Provider-aware path: when DUKASCOPY_PROVIDER_FALLBACK=1 (default), use
    # registry which handles Dukascopy primary + TwelveData fallback with
    # failover. Otherwise use direct fetch.
    use_provider = os.getenv("DUKASCOPY_PROVIDER_FALLBACK", "1") != "0"
    all_ticks: List[dict] = []
    provider_candles: List[Candle] = []  # populated only when fallback provides candles directly

    async with httpx.AsyncClient(
        follow_redirects=True,
        headers={"User-Agent": datafeed_user_agent(), "Accept": "*/*"},
        limits=_http_limits(),
        timeout=_http_timeout(),
        http2=False,
    ) as client:
        for idx, h in enumerate(hours):
            if report is None:
                ticks = await fetch_hour(client, symbol, h, point, rate_ms=rate_ms, max_retries=max_retries)
                all_ticks.extend(ticks)
            else:
                if use_provider:
                    try:
                        from scripts.providers import get_registry
                        registry = get_registry()
                        prov_out = await registry.fetch_hour(symbol, h, point, client, get_pacer(), get_breaker(), rate_ms=rate_ms, max_retries=max_retries)
                        # Convert ProviderOutcome to FetchOutcome for reporting
                        if prov_out.outcome:
                            outcome = prov_out.outcome
                        else:
                            outcome = FetchOutcome(hour=h, kind=prov_out.kind, error=prov_out.error, attempts=prov_out.attempts)
                            # Ensure error reflects source for observability
                            if prov_out.source and prov_out.source != "Dukascopy":
                                outcome.error = (outcome.error + f" source={prov_out.source}") if outcome.error else f"source={prov_out.source}"
                        # If fallback returned candles directly, collect them
                        if prov_out.candles:
                            provider_candles.extend(prov_out.candles)
                            # Synthesize ticks placeholder not needed; mark outcome as data if needed
                            if outcome.kind != KIND_DATA:
                                outcome.kind = KIND_DATA
                        if prov_out.ticks:
                            all_ticks.extend(prov_out.ticks)
                        elif outcome.kind == KIND_DATA and outcome.content and outcome.content != b"__provider_fallback__":
                            ticks = decode_ticks(outcome.content, h, point)
                            all_ticks.extend(ticks)
                        report.append(outcome)
                    except Exception as e:
                        log.warning("provider_fetch_fallback_to_direct hour=%s error=%s", h.isoformat(), e)
                        ticks, outcome = await fetch_hour_outcome(client, symbol, h, point, rate_ms=rate_ms, max_retries=max_retries)
                        report.append(outcome)
                        all_ticks.extend(ticks)
                else:
                    ticks, outcome = await fetch_hour_outcome(
                        client, symbol, h, point, rate_ms=rate_ms, max_retries=max_retries
                    )
                    report.append(outcome)
                    all_ticks.extend(ticks)
                # Circuit breaker handling: do NOT permanently skip remaining hours.
                # Instead, let each hour attempt go through registry fallback logic;
                # only log and continue so retries can resume after cooldown.
                if report and report[-1].kind == KIND_FAILED and report[-1].error and "circuit_open" in report[-1].error:
                    log.warning(
                        "dukascopy_circuit_hit symbol=%s hour=%s cooldown_s=%.0f remaining_hours=%d",
                        symbol, h.isoformat(), get_breaker().cooldown_remaining(), len(hours) - idx - 1,
                    )
                    # Continue to next hour — it will quickly return circuit_open but
                    # registry may still trigger fallback after threshold.
                if report and report[-1].error and report[-1].error.startswith("circuit_open") and get_breaker().state == CircuitBreaker.OPEN:
                    # If truly open, we still continue loop; break only if we have
                    # exceeded max consecutive skips that would exhaust fallback credits.
                    # Previous code broke and permanently hid retryable hours — removed.
                    pass
            if (idx + 1) % 24 == 0 or idx == len(hours) - 1:
                log.info(
                    "dukascopy_progress symbol=%s hours=%d/%d ticks=%d provider_candles=%d",
                    symbol, idx + 1, len(hours), len(all_ticks), len(provider_candles),
                )

    # If fallback provided candles directly, they bypass tick building; merge later.
    # We stash them via a hidden attribute on report for download_and_import to consume.
    if provider_candles and report is not None:
        # Attach to report list as sentinel (report is List[FetchOutcome]; we add attribute)
        try:
            report._provider_candles = provider_candles  # type: ignore
        except Exception:
            pass
        # Also return ticks for primary hours; fallback candles handled upstream
    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    all_ticks = [t for t in all_ticks if start_ms <= t["ts_ms"] < end_ms]
    all_ticks.sort(key=lambda x: x["ts_ms"])
    return all_ticks


async def download_and_import(
    symbol: str,
    timeframe: str,
    window_start: datetime,
    window_end: datetime,
    dry_run: bool = False,
    rate_ms: int = 3000,
    max_retries: int = 5,
) -> dict:
    """Fetch one bounded window, persist candles, and advance the cursor only
    up to the first failed hour that still has retries left.
    """
    started = time.time()
    fetch_start = _floor_hour(window_start)
    log.info(
        "dukascopy_window_start symbol=%s timeframe=%s start=%s end=%s rate_ms=%d",
        symbol, timeframe, _iso(fetch_start), _iso(window_end), rate_ms,
    )
    report: List[FetchOutcome] = []
    ticks: List[dict] = []
    candles: List[Candle] = []
    try:
        if os.getenv("DUKASCOPY_MOCK") == "1":
            candles = _mock_candles(symbol, timeframe, window_start, window_end)
        else:
            ticks = await fetch_range(
                symbol, fetch_start, window_end, rate_ms=rate_ms, max_retries=max_retries, report=report
            )
            candles = build_candles(symbol, timeframe, ticks)
            # Merge any provider fallback candles (M1) that bypass tick building
            provider_candles = getattr(report, "_provider_candles", None)
            if provider_candles:
                if timeframe == "M1":
                    candles.extend(provider_candles)
                    seen = {}
                    for c in candles:
                        if c.candle_time not in seen:
                            seen[c.candle_time] = c
                    candles = sorted(seen.values(), key=lambda x: x.candle_time)
                    log.info("provider_fallback_merged_m1 symbol=%s added=%d total=%d", symbol, len(provider_candles), len(candles))
                else:
                    duk_m1 = build_candles(symbol, "M1", ticks)
                    combined_m1 = duk_m1 + provider_candles
                    m1_seen = {}
                    for c in combined_m1:
                        if c.candle_time not in m1_seen:
                            m1_seen[c.candle_time] = c
                    dedup_m1 = sorted(m1_seen.values(), key=lambda x: x.candle_time)
                    candles = aggregate_candles(dedup_m1, timeframe)
                    log.info("provider_fallback_merged_higher symbol=%s timeframe=%s duk_m1=%d fallback_m1=%d dedup_m1=%d aggregated=%d",
                             symbol, timeframe, len(duk_m1), len(provider_candles), len(dedup_m1), len(candles))

        valid, duplicates, invalid = validate_candles(candles)
        failed_outcomes = [o for o in report if o.kind == KIND_FAILED]
        empty_outcomes = [o for o in report if o.kind in (KIND_EMPTY, KIND_ABSENT)]
        failed_hours = [_floor_hour(o.hour) for o in failed_outcomes if o.hour]
        max_attempts = _env_int("DUKASCOPY_MAX_ATTEMPTS_PER_HOUR", 8)

        if report:
            bars_per_hour = max(1, 60 // TIMEFRAME_MINUTES[timeframe])
            missing = len(failed_hours) * bars_per_hour
            if failed_hours and not valid:
                status = "FAILED"
            elif failed_hours:
                status = "PARTIAL"
            elif valid:
                status = "STORED"
            else:
                status = "EMPTY"
        else:
            # Mock/offline path: no provider evidence, so use a weekday estimate.
            expected = expected_trading_bars(timeframe, fetch_start, window_end)
            missing = max(0, expected - len(valid) - duplicates - invalid)
            if not valid and not candles:
                status = "FAILED"
            elif valid and missing == 0 and invalid == 0:
                status = "STORED"
            elif valid:
                status = "PARTIAL"
            else:
                status = "FAILED"

        attempted = len(candles)
        stored = 0

        if valid and not dry_run:
            try:
                stored, _ = await upsert_candles(valid)
                log.info("dukascopy_persist symbol=%s timeframe=%s stored=%d attempted=%d valid=%d duplicates=%d invalid=%d",
                         symbol, timeframe, stored, attempted, len(valid), duplicates, invalid)
            except Exception as e:
                log.error("DB persist failed for %s %s: %s - cursor NOT advanced", symbol, timeframe, e)
                log.warning("dukascopy_persistence_result symbol=%s timeframe=%s status=FAILED error=%s cursor_stayed=%s",
                            symbol, timeframe, str(e)[:200], _iso(fetch_start))
                await log_import(
                    symbol, timeframe, fetch_start, window_end, attempted, 0, duplicates,
                    missing, invalid, "FAILED", error_detail=f"DB persist failed: {e}",
                    failed_hours=len(failed_hours), empty_hours=len(empty_outcomes),
                )
                await update_backfill_state(
                    symbol, timeframe, fetch_start, error=f"DB persist failed: {e}"
                )
                log.warning("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=persist_failed",
                            symbol, timeframe, _iso(fetch_start), _iso(fetch_start))
                return {
                    "symbol": symbol, "timeframe": timeframe,
                    "window_start": _iso(fetch_start), "window_end": _iso(window_end),
                    "attempted": attempted, "stored": 0, "valid": len(valid),
                    "duplicates": duplicates, "missing": missing, "invalid": invalid,
                    "status": "FAILED", "failed_hours": len(failed_hours),
                    "empty_hours": len(empty_outcomes),
                    "elapsed_s": round(time.time() - started, 1), "error": str(e),
                    "cursor_after": _iso(fetch_start),
                }

        # Decide how far the cursor may move.
        advance_to = window_end
        unresolved = failed_hours
        if not report and status == "FAILED":
            # No provider evidence and nothing stored: never advance.
            advance_to = fetch_start
            log.warning("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=no_report_and_failed cursor_blocked",
                        symbol, timeframe, _iso(fetch_start), _iso(advance_to))
        if failed_hours and not dry_run:
            real_failed_hours = []
            circuit_skipped = []
            for fh, out in zip(failed_hours, failed_outcomes):
                if out.error and "circuit_open" in out.error:
                    circuit_skipped.append(fh)
                else:
                    real_failed_hours.append(fh)
            if real_failed_hours:
                known = await get_failed_hours(symbol, timeframe, real_failed_hours)
                permanently_dead = []
                blocked_real = []
                for hour in real_failed_hours:
                    row = known.get(str(hour)) or {}
                    attempts = int(row.get("attempts") or 0)
                    if row.get("status") == "DEAD" or attempts + 1 >= max_attempts:
                        permanently_dead.append(hour)
                    else:
                        blocked_real.append(hour)
                for hour in permanently_dead:
                    await mark_failed_hour(symbol, timeframe, hour, "DEAD", "max attempts reached")
                    await mark_gap_permanent(symbol, timeframe, hour, "max attempts reached")
                if blocked_real:
                    advance_to = min(blocked_real + circuit_skipped) if circuit_skipped else min(blocked_real)
                    unresolved = blocked_real + circuit_skipped
                    log.warning("dukascopy_cursor_blocked symbol=%s timeframe=%s blocked_hours=%d real_failed=%d circuit_skipped=%d cursor=%s",
                                symbol, timeframe, len(unresolved), len(blocked_real), len(circuit_skipped), _iso(advance_to))
                else:
                    if circuit_skipped:
                        advance_to = min(circuit_skipped)
                        unresolved = circuit_skipped
                        log.warning("dukascopy_cursor_blocked symbol=%s timeframe=%s reason=circuit_open_skipped hours=%d cursor=%s",
                                    symbol, timeframe, len(circuit_skipped), _iso(advance_to))
                    else:
                        unresolved = []
                        log.warning(
                            "dukascopy_permanent_gaps symbol=%s timeframe=%s hours=%d (recorded as gaps)",
                            symbol, timeframe, len(permanently_dead),
                        )
            else:
                if circuit_skipped:
                    advance_to = min(circuit_skipped)
                    unresolved = circuit_skipped
                    log.warning("dukascopy_cursor_blocked symbol=%s timeframe=%s reason=circuit_open_skipped hours=%d cursor=%s",
                                symbol, timeframe, len(circuit_skipped), _iso(advance_to))
                else:
                    unresolved = failed_hours

        error_detail = None
        if failed_hours:
            error_detail = (
                f"{len(failed_hours)} hour(s) failed: "
                + "; ".join(sorted({(o.error or 'unknown') for o in failed_outcomes}))[:800]
            )
        elif status == "EMPTY":
            error_detail = f"Provider returned no data for all {len(empty_outcomes)} hour(s)"

        if not dry_run:
            await log_import(
                symbol, timeframe, fetch_start, window_end, attempted, stored, duplicates,
                missing, invalid, status, error_detail=error_detail,
                failed_hours=len(failed_hours), empty_hours=len(empty_outcomes),
            )
            extra = {
                "failed_hours": len(unresolved),
                "missing_hours": missing,
            }
            if stored or status == "EMPTY":
                extra["last_success_at"] = _iso(_utc_now())
            await update_backfill_state(
                symbol, timeframe, advance_to, error=error_detail, extra=extra
            )
            if unresolved:
                log.warning("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=failed_hours_blocked failed=%d",
                            symbol, timeframe, _iso(fetch_start), _iso(advance_to), len(unresolved))
            elif status in ("STORED","EMPTY") and advance_to == window_end:
                log.info("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=persisted_and_verified status=%s",
                         symbol, timeframe, _iso(fetch_start), _iso(advance_to), status)
            else:
                log.info("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=%s",
                         symbol, timeframe, _iso(fetch_start), _iso(advance_to), status)
            for outcome in failed_outcomes:
                if outcome.hour:
                    if outcome.error and "circuit_open" in outcome.error:
                        log.info("dukascopy_retry_skipped symbol=%s timeframe=%s hour=%s reason=circuit_open (retryable without increment)",
                                 symbol, timeframe, _iso(_floor_hour(outcome.hour)))
                        continue
                    hour = _floor_hour(outcome.hour)
                    await record_failed_hour(
                        symbol, timeframe, hour, outcome.error or "unknown", max_attempts
                    )
                    await record_gap(symbol, timeframe, hour, "MISSING", outcome.error)
                    log.warning("dukascopy_failed_hour_recorded symbol=%s timeframe=%s hour=%s error=%s",
                                symbol, timeframe, _iso(hour), (outcome.error or "unknown")[:200])

        elapsed = round(time.time() - started, 1)
        stats = {
            "symbol": symbol, "timeframe": timeframe,
            "window_start": _iso(fetch_start), "window_end": _iso(window_end),
            "attempted": attempted, "stored": stored, "valid": len(valid),
            "duplicates": duplicates, "missing": missing, "invalid": invalid,
            "status": status, "failed_hours": len(unresolved),
            "empty_hours": len(empty_outcomes),
            "cursor_after": _iso(advance_to),
            "elapsed_s": elapsed,
            "error": error_detail,
            "candles": [c.to_dict() for c in valid[:3]] if dry_run else [],
        }
        log.info(
            "dukascopy_window_done symbol=%s timeframe=%s status=%s stored=%d valid=%d "
            "failed_hours=%d empty_hours=%d cursor=%s elapsed_s=%.1f",
            symbol, timeframe, status, stored, len(valid), len(unresolved),
            len(empty_outcomes), _iso(advance_to), elapsed,
        )
        return stats

    except Exception as e:
        log.exception("Window failed %s %s %s->%s: %s", symbol, timeframe, window_start, window_end, e)
        if not dry_run:
            await log_import(
                symbol, timeframe, fetch_start, window_end, 0, 0, 0, 0, 0, "FAILED",
                error_detail=str(e)[:1000],
            )
            await update_backfill_state(symbol, timeframe, fetch_start, error=str(e)[:1000])
        return {
            "symbol": symbol, "timeframe": timeframe, "status": "FAILED",
            "error": str(e)[:1000],
        }


async def process_retry_queue(
    symbol: str, timeframe: str, limit: int = 24, rate_ms: int = 3000, max_retries: int = 5
) -> dict:
    """Retry due failed hours. Resolved hours are stored and marked RESOLVED."""
    if os.getenv("DRY_RUN") == "1":
        return {"symbol": symbol, "timeframe": timeframe, "retried": 0, "resolved": 0, "dead": 0}
    rows = await due_failed_hours(symbol, timeframe, limit=limit)
    if not rows:
        return {"symbol": symbol, "timeframe": timeframe, "retried": 0, "resolved": 0, "dead": 0}
    point = POINTS.get(symbol, 100000)
    resolved = dead = 0
    max_attempts = _env_int("DUKASCOPY_MAX_ATTEMPTS_PER_HOUR", 8)
    async with httpx.AsyncClient(
        follow_redirects=True,
        headers={"User-Agent": "vektor-research/2.0", "Accept": "*/*"},
        limits=_http_limits(),
        timeout=_http_timeout(),
    ) as client:
        for row in rows:
            hour = _parse_dt(row.get("hour_start"))
            if hour is None:
                continue
            hour = _floor_hour(hour)
            # Use provider registry so TwelveData fallback can resolve failed hours
            use_provider = os.getenv("DUKASCOPY_PROVIDER_FALLBACK", "1") != "0"
            if use_provider:
                try:
                    from scripts.providers import get_registry
                    registry = get_registry()
                    prov_out = await registry.fetch_hour(symbol, hour, point, client, get_pacer(), get_breaker(), rate_ms=rate_ms, max_retries=max_retries)
                    # Convert to legacy ticks/outcome for existing logic
                    if prov_out.candles:
                        # Fallback already provides candles directly
                        ticks = []  # ticks not needed
                        outcome = prov_out.outcome or FetchOutcome(hour=hour, kind=prov_out.kind, error=prov_out.error, attempts=prov_out.attempts)
                        # Fabricate resolved outcome for candle persistence below
                        if prov_out.kind == KIND_DATA:
                            outcome.kind = KIND_DATA
                            outcome.content = b"__provider_fallback__"  # marker
                            outcome._fallback_candles = prov_out.candles  # type: ignore
                        else:
                            outcome.kind = prov_out.kind
                        # For circuit_open cases, preserve error
                        if prov_out.error and "circuit_open" in prov_out.error:
                            outcome.error = prov_out.error
                    else:
                        ticks = prov_out.ticks
                        outcome = prov_out.outcome or FetchOutcome(hour=hour, kind=prov_out.kind, error=prov_out.error, attempts=prov_out.attempts)
                        if outcome.kind == KIND_DATA and outcome.content:
                            ticks = decode_ticks(outcome.content, hour, point)
                except Exception as e:
                    log.warning("provider_retry_fallback_to_direct hour=%s error=%s", hour.isoformat(), e)
                    ticks, outcome = await fetch_hour_outcome(client, symbol, hour, point, rate_ms=rate_ms, max_retries=max_retries)
            else:
                ticks, outcome = await fetch_hour_outcome(
                    client, symbol, hour, point, rate_ms=rate_ms, max_retries=max_retries
                )
            # Circuit-open skips are retryable without consuming an attempt
            if outcome.error and "circuit_open" in outcome.error:
                log.warning("dukascopy_retry_skipped_circuit_open symbol=%s timeframe=%s hour=%s reason=%s attempts_stayed=%s",
                            symbol, timeframe, _iso(hour), outcome.error, row.get("attempts"))
                # Do not break permanently — allow cooldown to expire and retry next cycle
                # Only pause drain if still open, but next cycle will resume after cooldown
                if get_breaker().state == CircuitBreaker.OPEN:
                    log.warning("dukascopy_breaker_open_retry_paused symbol=%s timeframe=%s cooldown=%.0f",
                                symbol, timeframe, get_breaker().cooldown_remaining())
                    # Continue to next row only if it's not also blocked; but to avoid hammering,
                    # we break the drain for this batch but keep pending rows for next cycle
                    # This is graceful — not permanent skip
                    break
                continue
            attempts = int(row.get("attempts") or 0) + 1
            log.info("dukascopy_retry_attempt symbol=%s timeframe=%s hour=%s outcome=%s attempts=%d/%d error=%s",
                     symbol, timeframe, _iso(hour), outcome.kind, attempts, max_attempts, outcome.error or "-" )
            if outcome.resolved:
                # Never mark RESOLVED without actual stored candle evidence
                # Determine candles: fallback provides directly, Dukascopy via ticks
                fallback_candles = getattr(outcome, "_fallback_candles", None)
                if fallback_candles:
                    candles = fallback_candles
                    if timeframe != "M1":
                        candles = aggregate_candles(fallback_candles, timeframe)
                else:
                    candles = build_candles(symbol, timeframe, ticks)
                # For KIND_DATA, require actual candles; for EMPTY/ABSENT, 0 candles is valid (weekend)
                has_evidence = bool(candles) or outcome.kind in (KIND_EMPTY, KIND_ABSENT)
                if not has_evidence:
                    log.warning("dukascopy_retry_no_evidence symbol=%s timeframe=%s hour=%s kind=%s - not marking RESOLVED", symbol, timeframe, _iso(hour), outcome.kind)
                    await record_failed_hour(symbol, timeframe, hour, f"no_evidence: {outcome.error or outcome.kind}", max_attempts)
                    continue
                if candles:
                    try:
                        stored, _ = await upsert_candles(candles)
                        if stored == 0:
                            log.warning("dukascopy_retry_upsert_zero symbol=%s timeframe=%s hour=%s - not marking RESOLVED without stored evidence", symbol, timeframe, _iso(hour))
                            await record_failed_hour(symbol, timeframe, hour, "upsert_zero", max_attempts)
                            continue
                        log.info("dukascopy_retry_persisted symbol=%s timeframe=%s hour=%s candles=%d stored=%d source=%s", symbol, timeframe, _iso(hour), len(candles), stored, candles[0].source if candles else "none")
                    except Exception as e:
                        log.error("Retry persist failed %s %s %s: %s", symbol, timeframe, hour, e)
                        await record_failed_hour(symbol, timeframe, hour, f"db: {e}", max_attempts)
                        continue
                # Only mark RESOLVED after verified persistence or definitive empty
                await mark_failed_hour(symbol, timeframe, hour, "RESOLVED")
                await resolve_gap(symbol, timeframe, hour)
                resolved += 1
                log.info(
                    "dukascopy_retry_resolved symbol=%s timeframe=%s hour=%s kind=%s candles=%d",
                    symbol, timeframe, _iso(hour), outcome.kind, len(candles) if candles else 0,
                )
            elif attempts >= max_attempts:
                await mark_failed_hour(symbol, timeframe, hour, "DEAD", outcome.error)
                await mark_gap_permanent(symbol, timeframe, hour, outcome.error)
                dead += 1
                log.error(
                    "dukascopy_retry_dead symbol=%s timeframe=%s hour=%s attempts=%d error=%s",
                    symbol, timeframe, _iso(hour), attempts, outcome.error,
                )
            else:
                await record_failed_hour(symbol, timeframe, hour, outcome.error or "unknown", max_attempts)
                log.warning(
                    "dukascopy_retry_still_failing symbol=%s timeframe=%s hour=%s attempts=%d error=%s",
                    symbol, timeframe, _iso(hour), attempts, outcome.error,
                )
            if get_breaker().state != CircuitBreaker.CLOSED:
                log.error("dukascopy_breaker_open: stopping retry drain for %s %s", symbol, timeframe)
                break
    return {
        "symbol": symbol, "timeframe": timeframe,
        "retried": len(rows), "resolved": resolved, "dead": dead,
    }


async def reconcile_symbol(symbol: str, timeframe: str) -> dict:
    """Compare the cursor with the stored data. Read-only; never deletes rows.

    ``rows_beyond_cursor`` > 0 means real candles exist later than the cursor
    (for example an old one-day test import in 2024). They are kept, not
    deleted, and are not interpreted as proof that the gap is filled.
    """
    ref = await get_state_row(symbol, timeframe)
    if ref is None:
        return {
            "symbol": symbol, "timeframe": timeframe, "cursor": None,
            "stored_candles": 0, "max_candle_time": None,
            "rows_beyond_cursor": 0, "completed": False,
        }
    cursor_dt = _parse_dt(ref.get("next_start"))
    cursor = _floor_hour(cursor_dt) if cursor_dt else None

    stored = await count_rows(
        "fx_dukascopy_candles", {"symbol": f"eq.{symbol}", "timeframe": f"eq.{timeframe}"}
    )
    resp = await _supabase._sb_request(
        "GET",
        "fx_dukascopy_candles",
        params={
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "select": "candle_time",
            "order": "candle_time.desc",
            "limit": "1",
        },
    )
    max_time = None
    if resp.status_code == 200:
        rows = resp.json()
        if rows:
            max_time = _parse_dt(rows[0].get("candle_time"))
    beyond = 0
    if cursor and max_time and max_time >= cursor:
        beyond = await count_rows(
            "fx_dukascopy_candles",
            {
                "symbol": f"eq.{symbol}",
                "timeframe": f"eq.{timeframe}",
                "candle_time": f"gte.{_iso(cursor)}",
            },
        )
        if beyond < 0:
            beyond = 0
    failed = await count_rows(
        "fx_dukascopy_failed_hours",
        {
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "status": "in.(PENDING,RETRY,DEAD)",
        },
    )
    open_gaps = await count_rows(
        "fx_dukascopy_gaps",
        {
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "status": "in.(OPEN,PERMANENT)",
        },
    )
    failed = max(0, failed)
    open_gaps = max(0, open_gaps)
    completed = bool(ref.get("completed")) and failed == 0 and open_gaps == 0
    await update_backfill_state(
        symbol, timeframe, cursor or _backfill_start(), completed=completed,
        error=ref.get("last_error"),
        extra={
            "stored_candles": max(0, stored),
            "max_candle_time": _iso(max_time) if max_time else None,
            "rows_beyond_cursor": beyond,
            "retry_queue_size": failed,
        },
    )
    return {
        "symbol": symbol, "timeframe": timeframe,
        "cursor": _iso(cursor) if cursor else None,
        "stored_candles": max(0, stored),
        "max_candle_time": _iso(max_time) if max_time else None,
        "rows_beyond_cursor": beyond,
        "retry_queue_size": failed,
        "open_gaps": open_gaps,
        "completed": completed,
    }


async def publish_health(breaker: CircuitBreaker, had_success: bool, recent_failures: int) -> str:
    """Write evidence-based provider health. Never invents a HEALTHY status."""
    last_success_row = await _supabase._sb_request(
        "GET",
        "fx_dukascopy_backfill_state",
        params={"select": "last_success_at", "order": "last_success_at.desc.nullslast", "limit": "1"},
    )
    last_success = None
    if last_success_row.status_code == 200:
        rows = last_success_row.json()
        if rows:
            last_success = _parse_dt(rows[0].get("last_success_at"))
    age = (_utc_now() - last_success).total_seconds() if last_success else None
    failed = await count_rows("fx_dukascopy_failed_hours", {"status": "in.(PENDING,RETRY,DEAD)"})
    gaps = await count_rows("fx_dukascopy_gaps", {"status": "in.(OPEN,PERMANENT)"})
    failed = max(0, failed)
    gaps = max(0, gaps)
    status = compute_provider_status(
        had_success=had_success,
        recent_failures=recent_failures,
        failed_hours=failed,
        missing_hours=gaps,
        breaker_open=breaker.state == CircuitBreaker.OPEN,
        last_success_age_s=age,
    )
    detail = {
        "status": status,
        "last_successful_request": _iso(_utc_now()) if had_success else None,
        "last_successful_import": _iso(last_success) if last_success else None,
        "failed_hours": failed,
        "missing_hours": gaps,
        "retry_queue_size": failed,
        "circuit_state": breaker.state,
        "circuit_open_count": breaker.open_count,
        "consecutive_failures": breaker.consecutive_failures,
        "cycles_with_failures": recent_failures,
        "note": "Health is derived from observed requests; it is never set manually.",
    }
    await update_provider_health(status, detail, provider="Dukascopy")
    # Publish fallback health from observed successful requests only. A configured
    # API key or an inactive fallback state is not proof that TwelveData worked.
    try:
        from scripts.providers import get_registry
        reg = get_registry()
        if reg.fallback:
            fb_health = reg.health()
            fallback_stats = fb_health.get("fallback", {}) or {}
            configured = bool(reg.fallback.is_configured())
            try:
                success_count = int(fallback_stats.get("success") or 0)
            except (TypeError, ValueError):
                success_count = 0
            last_success_monotonic = fallback_stats.get("last_success")
            verified = configured and success_count > 0 and last_success_monotonic is not None
            if verified:
                fallback_status = "FALLBACK_ACTIVE" if reg._in_fallback else "HEALTHY"
            else:
                fallback_status = "UNVERIFIED" if configured else "NOT_CONFIGURED"
            fb_detail = {
                "status": fallback_status,
                "verified": verified,
                "configured": configured,
                "success": success_count,
                "fail": int(fallback_stats.get("fail") or 0),
                "last_success": last_success_monotonic,
                "in_fallback": reg._in_fallback,
                "consecutive_primary_failures": reg._consecutive_primary_failures,
                "primary_threshold": reg.primary_threshold,
                "note": "HEALTHY requires at least one observed successful TwelveData fetch in this worker process.",
            }
            await update_provider_health(fallback_status, fb_detail, provider="TwelveData")
    except Exception as e:
        log.warning("fallback_health_publish_failed %s", type(e).__name__)
    log.info(
        "dukascopy_health status=%s failed_hours=%d gaps=%d circuit=%s",
        status, failed, gaps, breaker.state,
    )
    return status


async def download_and_import_symbol(
    symbol: str,
    timeframes: List[str],
    window_start: datetime,
    window_end: datetime,
    dry_run: bool = False,
    rate_ms: int = 3000,
    max_retries: int = 5,
) -> List[dict]:
    """Single-fetch, multi-timeframe import.

    Fetches each symbol-hour exactly once, then fans out the same ticks
    to M1/M5/M15/H1 via ``build_candles``.  Preserves per-timeframe
    cursor safety, empty/failed-hour accounting, circuit breaker and
    retry-queue behaviour.
    """
    fetch_start = _floor_hour(window_start)
    # window_end is already hour-aligned by caller
    started = time.time()
    report: List[FetchOutcome] = []
    ticks: List[dict] = []

    # Acquire fetch result once for all timeframes
    if os.getenv("DUKASCOPY_MOCK") == "1":
        # Mock path still needs per-timeframe generation (cheap, no network)
        ticks = []
        log.info("dukascopy_fetch_summary symbol=%s window=%s->%s hours=%d ticks=%d mode=mock",
                 symbol, _iso(fetch_start), _iso(window_end), 0, 0)
    else:
        ticks = await fetch_range(
            symbol, fetch_start, window_end, rate_ms=rate_ms, max_retries=max_retries, report=report
        )
        # Structured per-hour fetch result logs
        for outcome in report:
            hour_iso = outcome.hour.isoformat() if outcome.hour else "?"
            if outcome.kind == KIND_FAILED:
                reason = outcome.error or "unknown"
                log.warning("dukascopy_fetch_hour symbol=%s hour=%s kind=%s attempts=%d error=%s retry_after=%s",
                            symbol, hour_iso, outcome.kind, outcome.attempts, reason, outcome.retry_after_s)
            else:
                log.info("dukascopy_fetch_hour symbol=%s hour=%s kind=%s attempts=%d status=%s bytes=%d",
                         symbol, hour_iso, outcome.kind, outcome.attempts, outcome.status_code, len(outcome.content or b""))

    results: List[dict] = []
    for timeframe in timeframes:
        tf_started = time.time()
        try:
            if os.getenv("DUKASCOPY_MOCK") == "1":
                candles = _mock_candles(symbol, timeframe, window_start, window_end)
                # No provider report in mock mode
                tf_report: List[FetchOutcome] = []
                tf_ticks = []
            else:
                candles = build_candles(symbol, timeframe, ticks)
                tf_report = report
                tf_ticks = ticks
            log.info("dukascopy_fanout symbol=%s timeframe=%s window=%s->%s ticks_in=%d candles_out=%d fetch_start=%s window_end=%s",
                     symbol, timeframe, _iso(window_start), _iso(window_end), len(tf_ticks), len(candles), _iso(fetch_start), _iso(window_end))

            # Reuse existing per-timeframe logic by delegating to a helper
            # that operates on already-fetched data (no second fetch).
            stats = await _process_timeframe_window(
                symbol=symbol,
                timeframe=timeframe,
                fetch_start=fetch_start,
                window_end=window_end,
                candles=candles,
                report=tf_report,
                ticks=tf_ticks,
                started=tf_started,
                dry_run=dry_run,
                overall_report=report,
            )
            results.append(stats)
        except Exception as e:
            log.exception("Timeframe window failed %s %s %s->%s: %s", symbol, timeframe, window_start, window_end, e)
            results.append({"symbol": symbol, "timeframe": timeframe, "status": "FAILED", "error": str(e)[:1000]})

    total_elapsed = round(time.time() - started, 1)
    log.info("dukascopy_symbol_window_done symbol=%s timeframes=%s stored_total=%d elapsed_s=%.1f",
             symbol, timeframes, sum(r.get("stored", 0) for r in results), total_elapsed)
    return results


async def _process_timeframe_window(
    symbol: str,
    timeframe: str,
    fetch_start: datetime,
    window_end: datetime,
    candles: List[Candle],
    report: List[FetchOutcome],
    ticks: List[dict],
    started: float,
    dry_run: bool,
    overall_report: List[FetchOutcome],
) -> dict:
    """Per-timeframe persistence + cursor logic extracted from download_and_import.

    Never fetches; operates on the shared ticks/report.
    """
    valid, duplicates, invalid = validate_candles(candles)
    failed_outcomes = [o for o in report if o.kind == KIND_FAILED]
    empty_outcomes = [o for o in report if o.kind in (KIND_EMPTY, KIND_ABSENT)]
    failed_hours = [_floor_hour(o.hour) for o in failed_outcomes if o.hour]
    max_attempts = _env_int("DUKASCOPY_MAX_ATTEMPTS_PER_HOUR", 8)

    if report:
        bars_per_hour = max(1, 60 // TIMEFRAME_MINUTES[timeframe])
        missing = len(failed_hours) * bars_per_hour
        if failed_hours and not valid:
            status = "FAILED"
        elif failed_hours:
            status = "PARTIAL"
        elif valid:
            status = "STORED"
        else:
            status = "EMPTY"
    else:
        expected = expected_trading_bars(timeframe, fetch_start, window_end)
        missing = max(0, expected - len(valid) - duplicates - invalid)
        if not valid and not candles:
            status = "FAILED"
        elif valid and missing == 0 and invalid == 0:
            status = "STORED"
        elif valid:
            status = "PARTIAL"
        else:
            status = "FAILED"

    attempted = len(candles)
    stored = 0

    if valid and not dry_run:
        try:
            stored, _ = await upsert_candles(valid)
            log.info("dukascopy_persist symbol=%s timeframe=%s stored=%d attempted=%d valid=%d duplicates=%d invalid=%d",
                     symbol, timeframe, stored, attempted, len(valid), duplicates, invalid)
        except Exception as e:
            log.error("DB persist failed for %s %s: %s - cursor NOT advanced",
                      symbol, timeframe, e)
            log.warning("dukascopy_persistence_result symbol=%s timeframe=%s status=FAILED error=%s cursor_stayed=%s",
                        symbol, timeframe, str(e)[:200], _iso(fetch_start))
            await log_import(
                symbol, timeframe, fetch_start, window_end, attempted, 0, duplicates,
                missing, invalid, "FAILED", error_detail=f"DB persist failed: {e}",
                failed_hours=len(failed_hours), empty_hours=len(empty_outcomes),
            )
            await update_backfill_state(symbol, timeframe, fetch_start, error=f"DB persist failed: {e}")
            log.warning("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=persist_failed",
                        symbol, timeframe, _iso(fetch_start), _iso(fetch_start))
            return {
                "symbol": symbol, "timeframe": timeframe,
                "window_start": _iso(fetch_start), "window_end": _iso(window_end),
                "attempted": attempted, "stored": 0, "valid": len(valid),
                "duplicates": duplicates, "missing": missing, "invalid": invalid,
                "status": "FAILED", "failed_hours": len(failed_hours),
                "empty_hours": len(empty_outcomes),
                "elapsed_s": round(time.time() - started, 1), "error": str(e),
                "cursor_after": _iso(fetch_start),
            }
    else:
        if valid:
            log.info("dukascopy_persistence_skipped symbol=%s timeframe=%s reason=dry_run_or_no_valid valid=%d",
                     symbol, timeframe, len(valid))
        else:
            log.info("dukascopy_persistence_result symbol=%s timeframe=%s status=%s stored=0 valid=0 reason=no_candles",
                     symbol, timeframe, status)

    advance_to = window_end
    unresolved = failed_hours
    if not report and status == "FAILED":
        advance_to = fetch_start
        log.warning("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=no_report_and_failed cursor_blocked",
                    symbol, timeframe, _iso(fetch_start), _iso(advance_to))
    if failed_hours and not dry_run:
        # Circuit-open skips remain retryable without consuming a real attempt
        real_failed_hours = []
        circuit_skipped = []
        for fh, out in zip(failed_hours, failed_outcomes):
            if out.error and "circuit_open" in out.error:
                circuit_skipped.append(fh)
            else:
                real_failed_hours.append(fh)
        # Cursor must block on any failed hour, including circuit skips
        # but DB retry count only increments for real failures
        if real_failed_hours:
            known = await get_failed_hours(symbol, timeframe, real_failed_hours)
            permanently_dead = []
            blocked_real = []
            for hour in real_failed_hours:
                row = known.get(str(hour)) or {}
                attempts = int(row.get("attempts") or 0)
                if row.get("status") == "DEAD" or attempts + 1 >= max_attempts:
                    permanently_dead.append(hour)
                else:
                    blocked_real.append(hour)
            for hour in permanently_dead:
                await mark_failed_hour(symbol, timeframe, hour, "DEAD", "max attempts reached")
                await mark_gap_permanent(symbol, timeframe, hour, "max attempts reached")
            if blocked_real:
                advance_to = min(blocked_real + circuit_skipped) if circuit_skipped else min(blocked_real)
                unresolved = blocked_real + circuit_skipped
                log.warning("dukascopy_cursor_blocked symbol=%s timeframe=%s blocked_hours=%d real_failed=%d circuit_skipped=%d cursor=%s",
                            symbol, timeframe, len(unresolved), len(blocked_real), len(circuit_skipped), _iso(advance_to))
            else:
                if circuit_skipped:
                    advance_to = min(circuit_skipped)
                    unresolved = circuit_skipped
                    log.warning("dukascopy_cursor_blocked symbol=%s timeframe=%s reason=circuit_open_skipped hours=%d cursor=%s",
                                symbol, timeframe, len(circuit_skipped), _iso(advance_to))
                else:
                    unresolved = []
                    log.warning("dukascopy_permanent_gaps symbol=%s timeframe=%s hours=%d", symbol, timeframe, len(permanently_dead))
        else:
            # Only circuit skips
            if circuit_skipped:
                advance_to = min(circuit_skipped)
                unresolved = circuit_skipped
                log.warning("dukascopy_cursor_blocked symbol=%s timeframe=%s reason=circuit_open_skipped hours=%d cursor=%s",
                            symbol, timeframe, len(circuit_skipped), _iso(advance_to))
            else:
                unresolved = failed_hours

    error_detail = None
    if failed_hours:
        error_detail = f"{len(failed_hours)} hour(s) failed: " + "; ".join(sorted({(o.error or 'unknown') for o in failed_outcomes}))[:800]
    elif status == "EMPTY":
        error_detail = f"Provider returned no data for all {len(empty_outcomes)} hour(s)"

    if not dry_run:
        await log_import(
            symbol, timeframe, fetch_start, window_end, attempted, stored, duplicates,
            missing, invalid, status, error_detail=error_detail,
            failed_hours=len(failed_hours), empty_hours=len(empty_outcomes),
        )
        extra = {"failed_hours": len(unresolved), "missing_hours": missing}
        if stored or status == "EMPTY":
            extra["last_success_at"] = _iso(_utc_now())
        await update_backfill_state(symbol, timeframe, advance_to, error=error_detail, extra=extra)
        # Structured cursor decision log
        if unresolved:
            log.warning("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=failed_hours_blocked failed=%d",
                        symbol, timeframe, _iso(fetch_start), _iso(advance_to), len(unresolved))
        elif status in ("STORED","EMPTY") and advance_to == window_end:
            log.info("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=persisted_and_verified status=%s",
                     symbol, timeframe, _iso(fetch_start), _iso(advance_to), status)
        else:
            log.info("dukascopy_cursor_decision symbol=%s timeframe=%s from=%s to=%s reason=%s",
                     symbol, timeframe, _iso(fetch_start), _iso(advance_to), status)
        for outcome in failed_outcomes:
            if outcome.hour:
                # Do not increment DB attempt count for circuit-open skips
                if outcome.error and "circuit_open" in outcome.error:
                    log.info("dukascopy_retry_skipped symbol=%s timeframe=%s hour=%s reason=circuit_open (retryable without increment)",
                             symbol, timeframe, _iso(_floor_hour(outcome.hour)))
                    continue
                hour = _floor_hour(outcome.hour)
                await record_failed_hour(symbol, timeframe, hour, outcome.error or "unknown", max_attempts)
                await record_gap(symbol, timeframe, hour, "MISSING", outcome.error)
                log.warning("dukascopy_failed_hour_recorded symbol=%s timeframe=%s hour=%s error=%s",
                            symbol, timeframe, _iso(hour), (outcome.error or "unknown")[:200])

    elapsed = round(time.time() - started, 1)
    stats = {
        "symbol": symbol, "timeframe": timeframe,
        "window_start": _iso(fetch_start), "window_end": _iso(window_end),
        "attempted": attempted, "stored": stored, "valid": len(valid),
        "duplicates": duplicates, "missing": missing, "invalid": invalid,
        "status": status, "failed_hours": len(unresolved),
        "empty_hours": len(empty_outcomes),
        "cursor_after": _iso(advance_to),
        "elapsed_s": elapsed,
        "error": error_detail,
        "candles": [c.to_dict() for c in valid[:3]] if dry_run else [],
    }
    log.info("dukascopy_window_done symbol=%s timeframe=%s status=%s stored=%d valid=%d failed_hours=%d empty_hours=%d cursor=%s elapsed_s=%.1f",
             symbol, timeframe, status, stored, len(valid), len(unresolved), len(empty_outcomes), _iso(advance_to), elapsed)
    return stats


async def run_incremental(
    symbols: List[str],
    timeframes: List[str],
    window_days: int = 7,
    dry_run: bool = False,
    rate_ms: int = 3000,
    window_hours: Optional[int] = None,
    max_windows: Optional[int] = None,
) -> List[dict]:
    """Process every symbol once per cycle (single fetch → all timeframes) and return per-timeframe stats.

    Respects 3000 ms pacing by default, preserves per-timeframe cursor locking,
    retry queue, reconciliation and provider health.
    """
    if window_hours is not None:
        window_hours = max(1, int(window_hours))
    else:
        window_hours = max(1, min(MAX_HOURS_PER_REQUEST, int(window_days) * 24))
    owner = f"{socket.gethostname()}:{os.getpid()}"
    ttl = _env_int("DUKASCOPY_LOCK_TTL_S", 3600)
    all_stats: List[dict] = []
    cycle_failures = 0
    cycle_success = False

    # Group by symbol: fetch once, fan-out to all timeframes
    for symbol in symbols:
        # Collect per-timeframe cursors and lock status
        tf_cursors: dict[str, datetime] = {}
        locked_tfs: set[str] = set()
        for tf in timeframes:
            if os.getenv("DRY_RUN") != "1":
                await ensure_backfill_state(symbol, tf, _backfill_start())
                if not await try_lock(symbol, tf, owner, ttl):
                    log.warning("dukascopy_lock_busy symbol=%s timeframe=%s - another worker owns this cursor", symbol, tf)
                    all_stats.append({"symbol": symbol, "timeframe": tf, "status": "LOCKED", "attempted": 0, "stored": 0, "valid": 0})
                    locked_tfs.add(tf)
                    continue
            cursor = None
            if not dry_run:
                cursor = await get_backfill_state(symbol, tf)
            if cursor is None:
                cursor = _backfill_start()
            tf_cursors[tf] = _floor_hour(cursor)

        # Active timeframes are those not locked
        active_tfs = [tf for tf in timeframes if tf not in locked_tfs]
        if not active_tfs:
            continue

        # Determine per-timeframe windows and a single union fetch (one symbol-hour once)
        # Common safe window: union of all pending windows, then per-TF slicing ensures
        # each cursor advances only on its own verified persistance, failed hours block
        # only their own cursor, and no hour is fetched separately per timeframe.
        try:
            tf_windows: dict[str, tuple[datetime, datetime]] = {}
            pending_tfs: list[str] = []
            for tf in active_tfs:
                w_end = min(tf_cursors[tf] + timedelta(hours=window_hours), _utc_now())
                if w_end <= tf_cursors[tf]:
                    all_stats.append({"symbol": symbol, "timeframe": tf, "status": "COMPLETE", "attempted": 0, "stored": 0, "valid": 0})
                    log.info("dukascopy_tf_complete symbol=%s timeframe=%s cursor=%s", symbol, tf, _iso(tf_cursors[tf]))
                else:
                    tf_windows[tf] = (tf_cursors[tf], w_end)
                    pending_tfs.append(tf)
            if not pending_tfs:
                for tf in locked_tfs:
                    await release_lock(symbol, tf, owner)
                continue
            # Union fetch: one network round-trip per symbol covers all its timeframes
            overall_start = min(s for s, _ in tf_windows.values())
            overall_end = max(e for _, e in tf_windows.values())
            if overall_end <= overall_start:
                for tf in pending_tfs:
                    all_stats.append({"symbol": symbol, "timeframe": tf, "status": "COMPLETE", "attempted": 0, "stored": 0, "valid": 0})
                continue
            log.info("dukascopy_symbol_batch symbol=%s overall_window=%s->%s pending_tfs=%s cursors=%s",
                     symbol, _iso(overall_start), _iso(overall_end), pending_tfs,
                     {tf: _iso(c) for tf, c in tf_cursors.items() if tf in pending_tfs})

            # Single network fetch for this symbol (all hours once)
            if os.getenv("DUKASCOPY_MOCK") == "1":
                # Mock: no network, will generate per-TF below
                overall_report: list[FetchOutcome] = []
                overall_ticks: list[dict] = []
                log.info("dukascopy_fetch_summary symbol=%s window=%s->%s mode=mock tfs=%s",
                         symbol, _iso(overall_start), _iso(overall_end), pending_tfs)
            else:
                overall_report: list[FetchOutcome] = []
                overall_ticks = await fetch_range(symbol, overall_start, overall_end, rate_ms=rate_ms, max_retries=_env_int("DUKASCOPY_MAX_ATTEMPTS", 4), report=overall_report)
                for outcome in overall_report:
                    hour_iso = outcome.hour.isoformat() if outcome.hour else "?"
                    if outcome.kind == KIND_FAILED:
                        log.warning("dukascopy_fetch_hour symbol=%s hour=%s kind=%s attempts=%d error=%s",
                                    symbol, hour_iso, outcome.kind, outcome.attempts, outcome.error or "unknown")
                    else:
                        log.info("dukascopy_fetch_hour symbol=%s hour=%s kind=%s attempts=%d status=%s",
                                 symbol, hour_iso, outcome.kind, outcome.attempts, outcome.status_code)
            # Fan-out per timeframe with slicing to its own safe window
            multi_results: list[dict] = []
            for tf in pending_tfs:
                tf_start, tf_end = tf_windows[tf]
                tf_start_ms = int(tf_start.timestamp() * 1000)
                tf_end_ms = int(tf_end.timestamp() * 1000)
                if os.getenv("DUKASCOPY_MOCK") == "1":
                    candles = _mock_candles(symbol, tf, tf_start, tf_end)
                    tf_report: list[FetchOutcome] = []
                    tf_ticks: list[dict] = []
                else:
                    # Slice ticks and report to this TF's window only
                    tf_ticks = [tt for tt in overall_ticks if tf_start_ms <= int(tt["ts_ms"]) < tf_end_ms]
                    tf_report = [o for o in overall_report if o.hour and tf_start <= _floor_hour(o.hour) < tf_end]
                    candles = build_candles(symbol, tf, tf_ticks)
                log.info("dukascopy_fanout symbol=%s timeframe=%s window=%s->%s ticks_in=%d candles_out=%d raw_hours=%d filtered_hours=%d",
                         symbol, tf, _iso(tf_start), _iso(tf_end), len(tf_ticks), len(candles), len(overall_report), len(tf_report))
                stats = await _process_timeframe_window(
                    symbol=symbol,
                    timeframe=tf,
                    fetch_start=tf_start,
                    window_end=tf_end,
                    candles=candles,
                    report=tf_report,
                    ticks=tf_ticks,
                    started=time.time(),
                    dry_run=dry_run,
                    overall_report=overall_report,
                )
                multi_results.append(stats)
            for stats in multi_results:
                all_stats.append(stats)
                if stats.get("failed_hours"):
                    cycle_failures += int(stats["failed_hours"])
                if stats.get("stored") or stats.get("status") in ("STORED", "EMPTY"):
                    cycle_success = True
                # Per-timeframe retry queue + reconcile (preserved)
                tf = stats.get("timeframe")
                if not dry_run and retry_queue_available() and tf:
                    retry_stats = await process_retry_queue(symbol, tf, limit=_env_int("DUKASCOPY_RETRY_BATCH", 12), rate_ms=rate_ms)
                    if retry_stats.get("retried"):
                        log.info("dukascopy_retry_batch %s", json.dumps(retry_stats))
                    if retry_stats.get("resolved"):
                        cycle_success = True
                if not dry_run and tf:
                    stats["reconcile"] = await reconcile_symbol(symbol, tf)
                    if max_windows is not None:
                        max_windows -= 1
        finally:
            if os.getenv("DRY_RUN") != "1":
                for tf in active_tfs:
                    await release_lock(symbol, tf, owner)
        await asyncio.sleep(0)

    if not dry_run and retry_queue_available():
        await publish_health(get_breaker(), cycle_success, cycle_failures)
    return all_stats


def _mock_candles(symbol: str, timeframe: str, start: datetime, end: datetime) -> List[Candle]:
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
            c = Candle(
                symbol=symbol, timeframe=timeframe, candle_time=cur,
                open=round(price, 5), high=round(price * (1 + spread), 5),
                low=round(price * (1 - spread), 5),
                close=round(price * (1 + rng.gauss(0, 0.00005)), 5),
                volume=float(rng.randint(10, 200)), source="Dukascopy",
            )
            if c.high < max(c.open, c.close):
                c.high = max(c.open, c.close)
            if c.low > min(c.open, c.close):
                c.low = min(c.open, c.close)
            if c.is_valid():
                candles.append(c)
        cur += timedelta(minutes=minutes)
    return candles


def _split(value: str) -> List[str]:
    return [item.strip().upper() for item in value.split(",") if item.strip()]


def main():
    parser = argparse.ArgumentParser(description="Dukascopy historical downloader")
    parser.add_argument("--symbol", default="EURUSD", help="EURUSD,GBPUSD,USDJPY or comma-separated")
    parser.add_argument("--timeframe", default="M1", help="M1,M5,M15,H1 or comma-separated")
    parser.add_argument("--all", action="store_true", help="All instruments and timeframes")
    parser.add_argument("--days", type=int, default=1, help="Window size in days")
    parser.add_argument("--hours", type=int, help="Window size in hours (overrides --days)")
    parser.add_argument("--start", help="Start UTC ISO (e.g. 2024-01-01T00:00:00Z)")
    parser.add_argument("--end", help="End UTC ISO")
    parser.add_argument("--incremental", action="store_true", help="Resume from Supabase backfill state")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and validate but do not write to Supabase")
    parser.add_argument("--rate-ms", type=int, default=None, help="Request interval ms (sequential)")
    parser.add_argument("--max-retries", type=int, default=None, help="Max attempts per hour")
    parser.add_argument("--reconcile", action="store_true", help="Report cursor/data mismatch and exit")
    parser.add_argument("--out", help="Write JSON report to file")
    parser.add_argument("--mock", action="store_true", help="Use synthetic candles (tests only)")
    parser.add_argument("--log-level", default=None)
    args = parser.parse_args()

    logging.basicConfig(
        level=(args.log_level or os.getenv("LOG_LEVEL", "INFO")).upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    if args.all:
        symbols = list(INSTRUMENTS)
        timeframes = list(TIMEFRAMES)
    else:
        symbols = _split(args.symbol)
        timeframes = _split(args.timeframe)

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

    rate_ms = args.rate_ms if args.rate_ms is not None else _env_int("DUKASCOPY_RATE_MS", 3000)
    max_retries = (
        args.max_retries if args.max_retries is not None else _env_int("DUKASCOPY_MAX_ATTEMPTS", 4)
    )

    async def _run():
        if args.reconcile:
            out = []
            for symbol in symbols:
                for tf in timeframes:
                    out.append(await reconcile_symbol(symbol, tf))
            return out
        if args.incremental:
            return await run_incremental(
                symbols, timeframes,
                window_days=args.days,
                dry_run=args.dry_run,
                rate_ms=rate_ms,
                window_hours=args.hours,
            )
        if args.start:
            start = datetime.fromisoformat(args.start.replace("Z", "+00:00"))
        else:
            start = _utc_now() - timedelta(days=args.days)
            start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        if args.end:
            end = datetime.fromisoformat(args.end.replace("Z", "+00:00"))
        elif args.hours:
            end = start + timedelta(hours=args.hours)
        else:
            end = start + timedelta(days=args.days)
        stats = []
        for symbol in symbols:
            for tf in timeframes:
                stats.append(
                    await download_and_import(
                        symbol, tf, start, end,
                        dry_run=args.dry_run, rate_ms=rate_ms, max_retries=max_retries,
                    )
                )
        if not args.dry_run:
            for symbol in symbols:
                for tf in timeframes:
                    stats.append({"reconcile": await reconcile_symbol(symbol, tf)})
        return stats

    stats = asyncio.run(_run())
    print(json.dumps(stats, indent=2))
    if args.out:
        with open(args.out, "w") as f:
            json.dump(stats, f, indent=2)
        print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()

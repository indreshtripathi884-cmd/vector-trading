#!/usr/bin/env python3
"""
Dukascopy Historical Worker - Vektor Trading

Backfills Dukascopy M1/M5/M15/H1 candles to Supabase for EURUSD, GBPUSD and
USDJPY. Runs alongside ingestion_worker.py (SiftingIO live ticks).

Design
------
* One symbol/timeframe at a time; one HTTP request in flight (sequential).
* Bounded windows (``DUKASCOPY_WINDOW_HOURS``, default 24) so a Railway
  restart can only lose the current window, never the whole backfill.
* Cursor is durable in ``fx_dukascopy_backfill_state`` and is only advanced
  after candles are persisted. A failed hour blocks the cursor until it is
  resolved or declared permanent in the retry queue.
* Failed hours are retried from ``fx_dukascopy_failed_hours`` after a cooldown.
* A circuit breaker pauses all traffic during a provider outage and resumes
  automatically after the cooldown.

Env:
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (required)
  DUKASCOPY_SYMBOLS (default EURUSD,GBPUSD,USDJPY)
  DUKASCOPY_TIMEFRAMES (default M1,M5,M15,H1)
  DUKASCOPY_BACKFILL_START (default 2021-12-01T00:00:00Z)
  DUKASCOPY_WINDOW_HOURS (default 24)
  DUKASCOPY_RATE_MS (default 3000, sequential pacing)
  DUKASCOPY_MAX_ATTEMPTS (default 4 per hour)
  DUKASCOPY_MAX_ATTEMPTS_PER_HOUR (default 8 before a gap is permanent)
  DUKASCOPY_BREAKER_THRESHOLD (default 5)
  DUKASCOPY_BREAKER_COOLDOWN_S (default 900)
  DUKASCOPY_POLL_INTERVAL_S (default 300)
  DUKASCOPY_ONCE (default 0; 1 = one cycle then exit)
  LOG_LEVEL (default INFO)
"""
from __future__ import annotations

import asyncio
import fcntl
import logging
import os
import signal
import sys

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("dukascopy-worker")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from scripts.dukascopy_downloader import (  # noqa: E402
    INSTRUMENTS,
    TIMEFRAMES,
    _env_int,
    get_breaker,
    reconcile_symbol,
    run_incremental,
)

RUNNING = True
_MAIN_TASK = None
WORKER_LOCK_FILE = os.getenv("DUKASCOPY_LOCK_FILE", "/tmp/dukascopy-worker.lock")
_LOCK_HANDLE = None


def handle_signal(signum, frame):  # noqa: ARG001
    global RUNNING
    log.info("signal_received signum=%s action=cancel_active_cycle_and_release_locks", signum)
    RUNNING = False
    # Cancel the active cycle immediately. run_incremental() has a per-symbol
    # finally block that releases every acquired database cursor lock. Merely
    # setting RUNNING=False leaves an in-flight 24h window running for hours
    # during Railway rollouts and makes the replacement worker see LOCKED.
    if _MAIN_TASK is not None and not _MAIN_TASK.done():
        _MAIN_TASK.cancel()


def acquire_process_lock():
    """Advisory lock so two worker processes cannot double-process cursors."""
    global _LOCK_HANDLE
    try:
        handle = open(WORKER_LOCK_FILE, "w")
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        handle.write(str(os.getpid()))
        handle.flush()
        _LOCK_HANDLE = handle
        return True
    except (OSError, IOError) as exc:
        log.error("dukascopy_worker_lock_failed file=%s error=%s", WORKER_LOCK_FILE, exc)
        return False


def release_process_lock():
    global _LOCK_HANDLE
    if _LOCK_HANDLE is None:
        return
    try:
        fcntl.flock(_LOCK_HANDLE.fileno(), fcntl.LOCK_UN)
        _LOCK_HANDLE.close()
        os.remove(WORKER_LOCK_FILE)
    except OSError:
        pass
    finally:
        _LOCK_HANDLE = None


def parse_list(value: str, allowed) -> list:
    items = [item.strip().upper() for item in value.split(",") if item.strip()]
    valid = [i for i in items if i in allowed]
    if not valid:
        log.error("No valid values in %r (allowed: %s); using defaults", value, allowed)
        return list(allowed)
    return valid


async def _interruptible_sleep(seconds: float) -> None:
    waited = 0.0
    while RUNNING and waited < seconds:
        step = min(1.0, seconds - waited)
        await asyncio.sleep(step)
        waited += step


async def main(once: bool = False) -> int:
    global _MAIN_TASK
    _MAIN_TASK = asyncio.current_task()
    symbols = parse_list(os.getenv("DUKASCOPY_SYMBOLS", ",".join(INSTRUMENTS)), INSTRUMENTS)
    timeframes = parse_list(os.getenv("DUKASCOPY_TIMEFRAMES", ",".join(TIMEFRAMES)), TIMEFRAMES)
    window_hours = _env_int("DUKASCOPY_WINDOW_HOURS", _env_int("DUKASCOPY_WINDOW_DAYS", 1) * 24)
    rate_ms = _env_int("DUKASCOPY_RATE_MS", 3000)
    poll_interval = _env_int("DUKASCOPY_POLL_INTERVAL_S", 300)
    max_attempts = _env_int("DUKASCOPY_MAX_ATTEMPTS", 4)
    once = once or os.getenv("DUKASCOPY_ONCE", "0").strip() == "1"

    log.info("dukascopy_worker_start symbols=%s timeframes=%s window_hours=%d",
             symbols, timeframes, window_hours)
    log.info("dukascopy_worker_config rate_ms=%d max_attempts=%d poll_s=%d once=%s",
             rate_ms, max_attempts, poll_interval, once)
    log.info("dukascopy_worker_features sequential=true pacing=adaptive backoff=full_jitter "
             "retry_after=true circuit_breaker=true retry_queue=true cursor_lock=true")
    # Verify TwelveData API key without logging its value
    has_twelvedata = bool(os.getenv("TWELVEDATA_API_KEY") or os.getenv("TWELVE_DATA_API_KEY"))
    log.info("dukascopy_provider_startup dukascopy_primary=enabled twelvedata_configured=%s", has_twelvedata)
    try:
        from scripts.providers import get_registry, reset_registry
        # Reset to pick up env changes, then initialize
        reset_registry()
        registry = get_registry()
        fb = registry.fallback
        if fb and fb.is_configured():
            log.info("dukascopy_provider_registry primary=%s fallback=%s threshold=%d twelvedata_configured=true",
                     registry.primary.name, fb.name, registry.primary_threshold)
        else:
            log.warning("dukascopy_provider_registry primary=%s fallback=none twelvedata_configured=%s threshold=%d reason=TWELVEDATA_API_KEY missing or fallback disabled",
                        registry.primary.name, has_twelvedata, registry.primary_threshold)
    except Exception as e:
        log.error("dukascopy_provider_registry_init_failed error=%s", e)

    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not supabase_url or not supabase_key:
        log.error("dukascopy_worker_missing_env SUPABASE_URL/SUPABASE_SERVICE_ROLE_KEY")
        return 2

    if not acquire_process_lock():
        log.error("dukascopy_worker_exit duplicate_process")
        return 3

    iteration = 0
    try:
        while RUNNING:
            iteration += 1
            log.info("dukascopy_cycle_start iteration=%d", iteration)
            try:
                stats = await run_incremental(
                    symbols, timeframes,
                    dry_run=False,
                    rate_ms=rate_ms,
                    window_hours=window_hours,
                )
                stored = sum(int(s.get("stored") or 0) for s in stats)
                failed = sum(int(s.get("failed_hours") or 0) for s in stats)
                statuses = {}
                for stat in stats:
                    key = stat.get("status") or "UNKNOWN"
                    statuses[key] = statuses.get(key, 0) + 1
                    log.info(
                        "dukascopy_result symbol=%s timeframe=%s status=%s stored=%d "
                        "valid=%d failed_hours=%d cursor=%s",
                        stat.get("symbol"), stat.get("timeframe"), stat.get("status"),
                        int(stat.get("stored") or 0), int(stat.get("valid") or 0),
                        int(stat.get("failed_hours") or 0),
                        (stat.get("reconcile") or {}).get("cursor"),
                    )
                log.info("dukascopy_cycle_done iteration=%d stored=%d failed_hours=%d statuses=%s",
                         iteration, stored, failed, statuses)
            except asyncio.CancelledError:
                log.info("dukascopy_cycle_cancelled iteration=%d action=release_locks_and_exit", iteration)
                break
            except Exception as exc:  # never die because of one bad cycle
                log.exception("dukascopy_cycle_failed iteration=%d error=%s", iteration, exc)

            if once:
                break

            breaker = get_breaker()
            if breaker.state == breaker.OPEN:
                cooldown = breaker.cooldown_remaining()
                log.warning(
                    "dukascopy_provider_cooldown seconds=%.0f consecutive_failures=%d "
                    "open_count=%d action=sleep_then_resume",
                    cooldown, breaker.consecutive_failures, breaker.open_count,
                )
                await _interruptible_sleep(max(1.0, cooldown))
                continue

            await _interruptible_sleep(max(1, poll_interval))
    finally:
        release_process_lock()
        log.info("dukascopy_worker_stopped iterations=%d", iteration)
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    raise SystemExit(asyncio.run(main(once="--once" in sys.argv)))

#!/usr/bin/env python3
"""
Dukascopy Historical Worker — Permanent Fix

Runs alongside ingestion_worker.py (SiftingIO live ticks).
Incrementally backfills Dukascopy M1/M5/M15/H1 to Supabase.

Fixes:
- UnboundLocalError: corrected list comprehension variable shadowing
- No concurrency: sequential processing, one symbol/timeframe at a time
- Global sequential request queue in downloader (rate_ms 500 default)
- Exponential backoff with jitter + Retry-After
- Only advances cursor after successful DB persist
- Graceful shutdown, resume after restart

Env:
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (required)
  DUKASCOPY_SYMBOLS (default EURUSD)
  DUKASCOPY_TIMEFRAMES (default M1)
  DUKASCOPY_WINDOW_DAYS (default 1 for small test, 7 for production)
  DUKASCOPY_RATE_MS (default 800 for 503 safety)
  DUKASCOPY_POLL_INTERVAL_S (default 3600)
  LOG_LEVEL (default INFO)
"""
from __future__ import annotations
import asyncio
import logging
import os
import signal
import sys

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("dukascopy-worker")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.dukascopy_downloader import run_incremental, INSTRUMENTS, TIMEFRAMES  # noqa: E402

RUNNING = True
WORKER_LOCK_FILE = "/tmp/dukascopy-worker.lock"

def handle_signal(signum, frame):  # noqa: ARG001
    global RUNNING
    log.info("Received signal %s, shutting down gracefully...", signum)
    RUNNING = False

async def main():
    # --- Fixed: was `if s.strip() for s in [t]` causing UnboundLocalError ---
    symbols = [item.strip().upper() for item in os.getenv("DUKASCOPY_SYMBOLS", "EURUSD").split(",") if item.strip()]
    timeframes = [item.strip().upper() for item in os.getenv("DUKASCOPY_TIMEFRAMES", "M1").split(",") if item.strip()]

    # Fallback if env parsing produced empty list
    if not symbols:
        symbols = ["EURUSD"]
    if not timeframes:
        timeframes = ["M1"]

    # Validate
    symbols = [s for s in symbols if s in INSTRUMENTS]
    timeframes = [t for t in timeframes if t in TIMEFRAMES]
    if not symbols:
        log.error("No valid symbols after validation (allowed: %s)", INSTRUMENTS)
        symbols = ["EURUSD"]
    if not timeframes:
        log.error("No valid timeframes after validation (allowed: %s)", TIMEFRAMES)
        timeframes = ["M1"]

    window_days = int(os.getenv("DUKASCOPY_WINDOW_DAYS", "1"))
    rate_ms = int(os.getenv("DUKASCOPY_RATE_MS", "800"))
    poll_interval = int(os.getenv("DUKASCOPY_POLL_INTERVAL_S", "3600"))

    log.info("=" * 60)
    log.info("Dukascopy worker starting (permanent fix)")
    log.info("  symbols=%s timeframes=%s window_days=%d rate_ms=%d poll=%ds",
             symbols, timeframes, window_days, rate_ms, poll_interval)
    log.info("  sequential queue: enabled, backoff+jitter: enabled, Retry-After: respected")
    log.info("=" * 60)

    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not supabase_url or not supabase_key:
        log.error("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY required; worker idle (will retry on next poll)")
        while RUNNING:
            await asyncio.sleep(poll_interval)
        return

    # Prevent duplicate workers via file lock (best-effort)
    if os.path.exists(WORKER_LOCK_FILE):
        log.warning("Lock file %s exists — another worker may be running; continuing anyway (Railway ensures single replica)", WORKER_LOCK_FILE)
    try:
        with open(WORKER_LOCK_FILE, "w") as f:
            f.write(str(os.getpid()))
    except OSError:
        pass

    # Main loop: process one symbol/timeframe at a time, small test first
    iteration = 0
    while RUNNING:
        iteration += 1
        log.info("--- Iteration %d: checking backfill state ---", iteration)
        try:
            # Process sequentially — run_incremental already does one at a time
            stats = await run_incremental(symbols, timeframes, window_days=window_days, dry_run=False, rate_ms=rate_ms)
            for stat in stats:
                log.info("Result %s %s: status=%s attempted=%s stored=%s valid=%s error=%s",
                         stat.get("symbol"), stat.get("timeframe"),
                         stat.get("status"), stat.get("attempted"),
                         stat.get("stored"), stat.get("valid"),
                         stat.get("error", "")[:200] if stat.get("error") else "")
            # Detect completion
            if not stats:
                log.info("No stats returned — all backfills complete or no cursor")
            elif all(s.get("status") in ("STORED",) for s in stats):
                log.info("All windows stored successfully; sleeping %ds", poll_interval)
            elif all(s.get("status") == "FAILED" for s in stats):
                log.warning("All windows FAILED — likely 503 rate limit; will retry after poll interval with backoff")
        except Exception as e:
            log.exception("Iteration %d failed: %s", iteration, e)

        # Interruptible sleep
        for _ in range(poll_interval):
            if not RUNNING:
                break
            await asyncio.sleep(1)

    # Cleanup
    try:
        if os.path.exists(WORKER_LOCK_FILE):
            os.remove(WORKER_LOCK_FILE)
    except OSError:
        pass
    log.info("Dukascopy worker stopped cleanly")

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("KeyboardInterrupt, exiting")

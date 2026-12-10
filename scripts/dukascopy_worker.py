#!/usr/bin/env python3
"""
Dukascopy Historical Worker — Railway compatible

Runs alongside ingestion_worker.py (SiftingIO live ticks). This worker
incrementally backfills Dukascopy M1/M5/M15/H1 to Supabase with
resumable progress, rate limiting, and source separation.

Deploy: Set Railway Dockerfile to Dockerfile.ingestion and override
command to `python scripts/dukascopy_worker.py` via service setting,
or create a second Railway service using same image.

Env:
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (required)
  DUKASCOPY_SYMBOLS (default EURUSD,GBPUSD,USDJPY)
  DUKASCOPY_TIMEFRAMES (default M1,M5,M15,H1)
  DUKASCOPY_WINDOW_DAYS (default 7)
  DUKASCOPY_RATE_MS (default 300)
  DUKASCOPY_POLL_INTERVAL_S (default 3600)  # check for next window every hour
  LOG_LEVEL (default INFO)
"""
from __future__ import annotations
import asyncio
import logging
import os
import signal
import sys

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("dukascopy-worker")

# Ensure imports work from repo root and from /app in Docker
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.dukascopy_downloader import run_incremental, INSTRUMENTS, TIMEFRAMES

RUNNING = True

def handle_signal(signum, frame):
    global RUNNING
    log.info("Received signal %s, shutting down gracefully...", signum)
    RUNNING = False

async def main():
    symbols = [s.strip().upper() for s in os.getenv("DUKASCOPY_SYMBOLS", "EURUSD,GBPUSD,USDJPY").split(",") if s.strip()]
    timeframes = [t.strip().upper() for t in os.getenv("DUKASCOPY_TIMEFRAMES", "M1,M5,M15,H1").split(",") if s.strip() for s in [t] if s.strip()]
    # fallback if env parsing above fails
    if not timeframes:
        timeframes = list(TIMEFRAMES)
    window_days = int(os.getenv("DUKASCOPY_WINDOW_DAYS", "7"))
    rate_ms = int(os.getenv("DUKASCOPY_RATE_MS", "300"))
    poll_interval = int(os.getenv("DUKASCOPY_POLL_INTERVAL_S", "3600"))

    log.info("Dukascopy worker starting: symbols=%s timeframes=%s window_days=%s rate_ms=%s poll=%ss", symbols, timeframes, window_days, rate_ms, poll_interval)

    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        log.error("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY required; worker idle")
        # Idle loop so Railway doesn't crash-restart
        while RUNNING:
            await asyncio.sleep(poll_interval)
        return

    while RUNNING:
        try:
            stats = await run_incremental(symbols, timeframes, window_days=window_days, dry_run=False, rate_ms=rate_ms)
            for s in stats:
                log.info("Incremental result: %s %s %s stored=%s", s.get("symbol"), s.get("timeframe"), s.get("status"), s.get("stored"))
            # Check if all completed
            all_done = all(s.get("status") == "STORED" and s.get("stored", 0) == 0 for s in stats)  # no new data
            if all_done:
                log.info("All windows up to date; sleeping %ss", poll_interval)
        except Exception as e:
            log.exception("Incremental run failed: %s", e)
        # Sleep with interruptible wait
        for _ in range(poll_interval):
            if not RUNNING:
                break
            await asyncio.sleep(1)

    log.info("Dukascopy worker stopped")

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

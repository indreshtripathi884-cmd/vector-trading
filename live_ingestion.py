"""Shim for Railway mis-configured start command.

Railway service `siftingio-tick-collector` must use `Dockerfile.ingestion`
(CMD: python ingestion_worker.py). Some deployments have a stale
`Start Command: python -m live_ingestion` which fails with
`No module named live_ingestion` because the real module is
`backend/live_ingestion.py`.

This shim makes both `python -m live_ingestion` and `python live_ingestion.py`
work from the repo root by delegating to `backend.live_ingestion`.
If the preferred production collector `ingestion_worker.py` exists, we
delegate to it instead — it does bar-aggregated, RPC-merge writes and is
the preserved Railway config. Use that for Railway; this shim is only
for backward-compat with the compose `ingestion` service.
"""
from pathlib import Path
import sys

# Prefer the production bar-aggregated collector when available.
if Path(__file__).with_name("ingestion_worker.py").exists():
    # Re-exec as ingestion_worker to keep one code path in production
    import runpy
    runpy.run_path(str(Path(__file__).with_name("ingestion_worker.py")), run_name="__main__")
else:
    # Fallback: delegate to backend module
    from backend.live_ingestion import run
    import asyncio
    import logging
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())

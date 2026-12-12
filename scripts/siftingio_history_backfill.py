"""Backfill recent SiftingIO EURUSD 1-minute mid-price bars into a separate history table.

Historical OHLC bars are deliberately kept separate from websocket tick bars:
their provenance and timestamp semantics are different. No weekend/closed-market
bars are fabricated. Training code can combine both sources from the same
SiftingIO mid-price family while live freshness continues to use websocket ticks.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

log = logging.getLogger("siftingio-history")

API_URL = "https://api.sifting.io/v1/hist/forex/EURUSD/bars"
TABLE = "vektor_private_siftingio_history_bars"
SOURCE = "SiftingIO historical mid"


def _utc_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


async def backfill_recent_siftingio_history() -> dict[str, Any]:
    key = os.environ.get("SIFTINGIO_API_KEY", "").strip()
    sb_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    sb_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not key or not sb_url or not sb_key:
        return {"status": "SKIPPED", "reason": "missing_required_configuration"}

    now = datetime.now(timezone.utc)
    end = now.replace(second=0, microsecond=0)
    lookback = timedelta(days=int(os.environ.get("SIFTINGIO_HISTORY_LOOKBACK_DAYS", "90")))
    desired_start = now - lookback
    headers = {"X-API-Key": key, "Accept-Encoding": "gzip"}
    sb_headers = {
        "apikey": sb_key,
        "Authorization": f"Bearer {sb_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    rows_by_minute: dict[int, dict[str, Any]] = {}
    cursor: str | None = None
    pages = 0
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
        # Keep a rolling 90-day recent sample (never a 2021 backfill). If the
        # table already has a shorter seed, fill the older missing interval first,
        # then refresh a small overlap at the newest edge.
        oldest_response = await client.get(
            f"{sb_url}/rest/v1/{TABLE}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            params={"select": "minute_ms", "order": "minute_ms.asc", "limit": "1"},
        )
        oldest_response.raise_for_status()
        oldest = oldest_response.json()
        latest_response = await client.get(
            f"{sb_url}/rest/v1/{TABLE}",
            headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
            params={"select": "minute_ms", "order": "minute_ms.desc", "limit": "1"},
        )
        latest_response.raise_for_status()
        existing = latest_response.json()
        ranges: list[tuple[datetime, datetime]] = []
        if existing and oldest:
            oldest_dt = datetime.fromtimestamp(int(oldest[0]["minute_ms"]) / 1000.0, tz=timezone.utc)
            latest_dt = datetime.fromtimestamp(int(existing[0]["minute_ms"]) / 1000.0, tz=timezone.utc)
            if desired_start < oldest_dt - timedelta(minutes=1):
                ranges.append((desired_start, oldest_dt + timedelta(minutes=1)))
            ranges.append((max(desired_start, latest_dt - timedelta(hours=2)), end))
        else:
            ranges.append((desired_start, end))

        pages = 0
        for range_start, range_end in ranges:
            cursor: str | None = None
            while pages < 100:
                params: dict[str, Any] = {
                    "start": _utc_iso(range_start),
                    "end": _utc_iso(range_end),
                    "interval": "1m",
                    "order": "asc",
                    "limit": 2000,
                }
                if cursor:
                    params["cursor"] = cursor
                response = await client.get(API_URL, headers=headers, params=params)
                if response.status_code == 429:
                    retry_after = float(response.headers.get("Retry-After", "5"))
                    await asyncio.sleep(min(max(retry_after, 1), 60))
                    continue
                response.raise_for_status()
                body = response.json()
                data = body.get("data") or []
                for item in data:
                    try:
                        minute_ms = int(item["t"])
                        o, h, low, close = (float(item[k]) for k in ("o", "h", "l", "c"))
                        if minute_ms % 60000 or minute_ms >= int(end.timestamp() * 1000):
                            continue
                        if min(o, h, low, close) <= 0 or h < max(o, close, low) or low > min(o, close, h):
                            continue
                        rows_by_minute[minute_ms] = {
                            "symbol": "EURUSD",
                            "minute_ms": minute_ms,
                            "o": o, "h": h, "l": low, "c": close,
                            "volume": float(item["v"]) if item.get("v") is not None else None,
                            "source": SOURCE,
                        }
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
                pages += 1
                meta = body.get("meta") or {}
                cursor = meta.get("next_cursor")
                log.info("SiftingIO history page=%d received=%d valid_total=%d", pages, len(data), len(rows_by_minute))
                if not cursor:
                    break
                if pages >= 100:
                    break

        rows = [rows_by_minute[k] for k in sorted(rows_by_minute)]
        stored = 0
        for offset in range(0, len(rows), 500):
            batch = rows[offset:offset + 500]
            response = await client.post(
                f"{sb_url}/rest/v1/{TABLE}?on_conflict=symbol,minute_ms",
                headers=sb_headers,
                json=batch,
            )
            response.raise_for_status()
            stored += len(batch)

    result = {
        "status": "STORED" if stored else "EMPTY",
        "bars_upserted": stored,
        "pages": pages,
        "start": _utc_iso(desired_start),
        "end": _utc_iso(end),
        "source": SOURCE,
    }
    log.info("SiftingIO historical backfill result=%s", result)
    return result

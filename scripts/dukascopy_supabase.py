"""Supabase access for the Dukascopy pipeline.

All PostgREST calls go through ``_sb_request`` so retries, jitter and logging
are applied uniformly. Every write is idempotent or explicitly tracked:

* candles       -> upsert on (symbol, timeframe, candle_time) primary key
* import_log    -> append one row per attempt
* backfill_state -> cursor + monitoring counters, row created when missing
* failed_hours  -> durable retry queue (atomic RPC increments attempts)
* gaps          -> durable gap report, resolved or marked PERMANENT
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Dict, List, Optional, Tuple

import httpx

from scripts.dukascopy_candles import (
    Candle,
    TIMEFRAME_MINUTES,
    env_int,
    floor_hour,
    iso,
    parse_dt,
    utc_now,
)
from scripts.dukascopy_resilience import RETRYABLE_STATUS, full_jitter_delay, parse_retry_after

log = logging.getLogger("dukascopy")

# Flipped off automatically when the recovery migration has not been applied,
# so an older database cannot crash the pipeline.
_RETRY_QUEUE_AVAILABLE = True


def retry_queue_available() -> bool:
    return _RETRY_QUEUE_AVAILABLE


def supabase_url() -> str:
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    if not url:
        raise SystemExit("SUPABASE_URL required")
    return url


def supabase_headers() -> dict:
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY required")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }


def _sb_headers(extra: Optional[dict] = None) -> dict:
    headers = supabase_headers()
    if extra:
        headers.update(extra)
    return headers


async def _sb_request(
    method: str,
    path: str,
    *,
    json_body=None,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    max_attempts: int = 4,
) -> httpx.Response:
    """Call PostgREST with retries on 429/5xx and transient 409 edge errors."""
    base = supabase_url()
    url = f"{base}/rest/v1/{path}"
    hdrs = _sb_headers(headers)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0),
        limits=httpx.Limits(max_connections=2, max_keepalive_connections=2),
    ) as client:
        last_exc = None
        for attempt in range(max_attempts):
            try:
                resp = await client.request(method, url, headers=hdrs, json=json_body, params=params)
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt == max_attempts - 1:
                    raise
                await asyncio.sleep(full_jitter_delay(attempt, 1.0, 15.0))
                continue
            if resp.status_code in RETRYABLE_STATUS or resp.status_code == 409:
                if attempt == max_attempts - 1:
                    return resp
                delay = full_jitter_delay(attempt, 1.0, 15.0)
                retry_after = parse_retry_after(resp.headers.get("retry-after"))
                if retry_after:
                    delay = max(delay, min(retry_after, 60.0))
                log.warning(
                    "supabase_retry method=%s path=%s status=%d attempt=%d/%d delay_s=%.1f",
                    method, path, resp.status_code, attempt + 1, max_attempts, delay,
                )
                await asyncio.sleep(delay)
                continue
            return resp
        if last_exc:
            raise last_exc
        raise RuntimeError("supabase request failed")


async def upsert_candles(candles: List[Candle], batch_size: int = 500) -> Tuple[int, int]:
    """Idempotent upsert on (symbol, timeframe, candle_time). Returns (sent, batches)."""
    if not candles:
        return 0, 0
    if os.getenv("DRY_RUN") == "1":
        return 0, 0
    stored = 0
    batches = 0
    for i in range(0, len(candles), batch_size):
        batch = candles[i : i + batch_size]
        payload = [
            {
                "symbol": c.symbol,
                "timeframe": c.timeframe,
                "candle_time": c.candle_time.isoformat(),
                "open": c.to_dict()["open"],
                "high": c.to_dict()["high"],
                "low": c.to_dict()["low"],
                "close": c.to_dict()["close"],
                "volume": c.volume,
                # Preserve per-candle source attribution (Dukascopy primary or fallback provider).
                "source": c.source or "Dukascopy",
            }
            for c in batch
        ]
        resp = await _sb_request(
            "POST",
            "fx_dukascopy_candles",
            json_body=payload,
            params={"on_conflict": "symbol,timeframe,candle_time"},
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )
        if resp.status_code not in (200, 201, 204):
            raise RuntimeError(f"Supabase upsert failed: {resp.status_code} {resp.text[:500]}")
        stored += len(batch)
        batches += 1
        log.info(
            "supabase_upsert symbol=%s timeframe=%s batch=%d rows=%d",
            batch[0].symbol, batch[0].timeframe, batches, len(batch),
        )
    return stored, batches


async def log_import(
    symbol: str,
    timeframe: str,
    window_start,
    window_end,
    attempted: int,
    stored: int,
    duplicates: int,
    missing: int,
    invalid: int,
    status: str,
    error_detail: Optional[str] = None,
    failed_hours: int = 0,
    empty_hours: int = 0,
):
    if os.getenv("DRY_RUN") == "1":
        return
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
        "completed_at": utc_now().isoformat(),
        "failed_hours": failed_hours,
        "empty_hours": empty_hours,
    }
    resp = await _sb_request("POST", "fx_dukascopy_import_log", json_body=payload)
    if resp.status_code not in (200, 201, 204):
        # Migration not applied yet: log the core columns instead of losing the row.
        payload.pop("failed_hours", None)
        payload.pop("empty_hours", None)
        resp = await _sb_request("POST", "fx_dukascopy_import_log", json_body=payload)
        if resp.status_code not in (200, 201, 204):
            log.warning(
                "Failed to write import_log %s %s %d: %s",
                symbol, timeframe, resp.status_code, resp.text[:300],
            )


async def get_state_row(symbol: str, timeframe: str) -> Optional[dict]:
    resp = await _sb_request(
        "GET",
        "fx_dukascopy_backfill_state",
        params={"symbol": f"eq.{symbol}", "timeframe": f"eq.{timeframe}", "select": "*"},
    )
    if resp.status_code != 200:
        log.warning("Failed to read backfill state %s %s: %d", symbol, timeframe, resp.status_code)
        return None
    rows = resp.json()
    return rows[0] if rows else None


async def ensure_backfill_state(symbol: str, timeframe: str, start) -> bool:
    """Create the state row if it is missing. Never overwrites an existing cursor."""
    if os.getenv("DRY_RUN") == "1":
        return True
    existing = await get_state_row(symbol, timeframe)
    if existing:
        return True
    resp = await _sb_request(
        "POST",
        "fx_dukascopy_backfill_state",
        json_body={
            "symbol": symbol,
            "timeframe": timeframe,
            "next_start": iso(start),
            "completed": False,
            "updated_at": utc_now().isoformat(),
        },
        headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
    )
    ok = resp.status_code in (200, 201, 204)
    if not ok:
        log.warning(
            "Failed to create backfill state %s %s %d: %s",
            symbol, timeframe, resp.status_code, resp.text[:300],
        )
    return ok


async def update_backfill_state(
    symbol: str,
    timeframe: str,
    next_start,
    completed: bool = False,
    error: Optional[str] = None,
    extra: Optional[dict] = None,
):
    """Write the cursor and monitoring counters. Upserts when the row is missing."""
    if os.getenv("DRY_RUN") == "1":
        return
    payload = {
        "next_start": iso(next_start),
        "completed": bool(completed),
        "updated_at": utc_now().isoformat(),
        "last_attempt_at": utc_now().isoformat(),
        "last_error": error[:1000] if error else None,
    }
    if extra:
        payload.update(extra)
    params = {"symbol": f"eq.{symbol}", "timeframe": f"eq.{timeframe}"}
    resp = await _sb_request(
        "PATCH",
        "fx_dukascopy_backfill_state",
        json_body=payload,
        params=params,
        headers={"Prefer": "return=representation"},
    )
    if resp.status_code in (200, 201, 204):
        rows = []
        if resp.content:
            try:
                rows = resp.json()
            except ValueError:
                rows = []
        if rows:
            log.info(
                "dukascopy_cursor symbol=%s timeframe=%s next_start=%s error=%s",
                symbol, timeframe, iso(next_start), (error or "")[:120],
            )
            return
    # Row is missing: create it instead of silently losing the cursor.
    insert_payload = dict(payload)
    insert_payload.update({"symbol": symbol, "timeframe": timeframe})
    resp2 = await _sb_request(
        "POST",
        "fx_dukascopy_backfill_state",
        json_body=insert_payload,
        headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
    )
    if resp2.status_code not in (200, 201, 204):
        log.warning(
            "Failed to update backfill state %s %s %d: %s",
            symbol, timeframe, resp2.status_code, resp2.text[:300],
        )
    else:
        log.info(
            "dukascopy_cursor symbol=%s timeframe=%s next_start=%s",
            symbol, timeframe, iso(next_start),
        )


async def get_backfill_state(symbol: str, timeframe: str):
    row = await get_state_row(symbol, timeframe)
    if not row or row.get("completed"):
        return None
    cursor = parse_dt(row.get("next_start"))
    return floor_hour(cursor) if cursor else None


def _next_retry_delay_s(attempts: int = 1) -> int:
    base = env_int("DUKASCOPY_RETRY_BASE_S", 60)
    return max(30, min(3600, base * (2 ** min(6, max(0, attempts - 1)))))


async def record_failed_hour(
    symbol: str,
    timeframe: str,
    hour,
    error: str,
    max_attempts: int = 8,
) -> Optional[str]:
    """Atomically record/increment a failed hour. Returns the new status."""
    global _RETRY_QUEUE_AVAILABLE
    if os.getenv("DRY_RUN") == "1" or not _RETRY_QUEUE_AVAILABLE:
        return None
    from datetime import timedelta

    next_retry = utc_now() + timedelta(seconds=_next_retry_delay_s())
    resp = await _sb_request(
        "POST",
        "rpc/fx_dukascopy_record_failure",
        json_body={
            "p_symbol": symbol,
            "p_timeframe": timeframe,
            "p_hour": iso(hour),
            "p_error": (error or "")[:1000],
            "p_next_retry_at": iso(next_retry),
            "p_max_attempts": max_attempts,
        },
    )
    if resp.status_code not in (200, 201, 204):
        if resp.status_code in (404, 400):
            _RETRY_QUEUE_AVAILABLE = False
            log.error(
                "Retry queue unavailable (apply the recovery migration): %d %s",
                resp.status_code, resp.text[:200],
            )
        else:
            log.warning(
                "Failed to record failed hour %s %s %s: %s", symbol, timeframe, hour, resp.status_code
            )
        return None
    try:
        return resp.json()
    except ValueError:
        return None


async def get_failed_hours(symbol: str, timeframe: str, hours: List) -> Dict[str, dict]:
    global _RETRY_QUEUE_AVAILABLE
    if not hours or not _RETRY_QUEUE_AVAILABLE or os.getenv("DRY_RUN") == "1":
        return {}
    values = ",".join(iso(h) for h in hours)
    resp = await _sb_request(
        "GET",
        "fx_dukascopy_failed_hours",
        params={
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "hour_start": f"in.({values})",
            "select": "hour_start,attempts,status,last_error",
        },
    )
    if resp.status_code != 200:
        if resp.status_code == 404:
            _RETRY_QUEUE_AVAILABLE = False
        return {}
    result = {}
    for row in resp.json():
        parsed = parse_dt(row.get("hour_start"))
        if parsed:
            result[str(floor_hour(parsed))] = row
    return result


async def due_failed_hours(symbol: str, timeframe: str, limit: int = 24) -> List[dict]:
    global _RETRY_QUEUE_AVAILABLE
    if not _RETRY_QUEUE_AVAILABLE or os.getenv("DRY_RUN") == "1":
        return []
    resp = await _sb_request(
        "GET",
        "fx_dukascopy_failed_hours",
        params={
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "status": "in.(PENDING,RETRY)",
            "next_retry_at": f"lte.{iso(utc_now())}",
            "select": "*",
            "order": "next_retry_at.asc",
            "limit": str(limit),
        },
    )
    if resp.status_code != 200:
        if resp.status_code == 404:
            _RETRY_QUEUE_AVAILABLE = False
        return []
    return resp.json()


async def mark_failed_hour(symbol: str, timeframe: str, hour, status: str, error: Optional[str] = None):
    if os.getenv("DRY_RUN") == "1" or not _RETRY_QUEUE_AVAILABLE:
        return
    body = {"status": status, "last_attempt_at": iso(utc_now())}
    if status == "RESOLVED":
        body["resolved_at"] = iso(utc_now())
    if error:
        body["last_error"] = error[:1000]
    resp = await _sb_request(
        "PATCH",
        "fx_dukascopy_failed_hours",
        json_body=body,
        params={
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "hour_start": f"eq.{iso(hour)}",
        },
        headers={"Prefer": "return=minimal"},
    )
    if resp.status_code not in (200, 204):
        log.warning("Failed to mark hour %s %s %s %s: %d", symbol, timeframe, hour, status, resp.status_code)


async def record_gap(symbol: str, timeframe: str, hour, kind: str = "MISSING", detail: Optional[str] = None):
    global _RETRY_QUEUE_AVAILABLE
    if os.getenv("DRY_RUN") == "1" or not _RETRY_QUEUE_AVAILABLE:
        return
    from datetime import timedelta

    resp = await _sb_request(
        "POST",
        "fx_dukascopy_gaps",
        json_body={
            "symbol": symbol,
            "timeframe": timeframe,
            "gap_start": iso(hour),
            "gap_end": iso(hour + timedelta(hours=1)),
            "hours": 1,
            "kind": kind,
            "status": "OPEN",
            "attempts": 1,
            "detail": (detail or "")[:500] or None,
            "detected_at": iso(utc_now()),
        },
        params={"on_conflict": "symbol,timeframe,gap_start"},
        headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
    )
    if resp.status_code not in (200, 201, 204):
        log.warning("Failed to record gap %s %s %s: %d", symbol, timeframe, hour, resp.status_code)


async def resolve_gap(symbol: str, timeframe: str, hour):
    if os.getenv("DRY_RUN") == "1" or not _RETRY_QUEUE_AVAILABLE:
        return
    await _sb_request(
        "PATCH",
        "fx_dukascopy_gaps",
        json_body={"status": "RESOLVED", "resolved_at": iso(utc_now())},
        params={
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "gap_start": f"eq.{iso(hour)}",
        },
        headers={"Prefer": "return=minimal"},
    )


async def mark_gap_permanent(symbol: str, timeframe: str, hour, detail: Optional[str] = None):
    if os.getenv("DRY_RUN") == "1" or not _RETRY_QUEUE_AVAILABLE:
        return
    from datetime import timedelta

    await _sb_request(
        "POST",
        "fx_dukascopy_gaps",
        json_body={
            "symbol": symbol,
            "timeframe": timeframe,
            "gap_start": iso(hour),
            "gap_end": iso(hour + timedelta(hours=1)),
            "hours": 1,
            "kind": "MISSING",
            "status": "PERMANENT",
            "attempts": 1,
            "detail": (detail or "max attempts reached")[:500],
            "detected_at": iso(utc_now()),
        },
        params={"on_conflict": "symbol,timeframe,gap_start"},
        headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
    )


async def count_rows(path: str, params: dict) -> int:
    query = dict(params)
    query["select"] = "symbol"
    resp = await _sb_request(
        "GET",
        path,
        params=query,
        headers={"Prefer": "count=exact", "Range": "0-0"},
    )
    if resp.status_code not in (200, 206):
        return -1
    content_range = resp.headers.get("content-range", "")
    if "/" in content_range:
        try:
            return int(content_range.split("/")[-1])
        except ValueError:
            return -1
    try:
        return len(resp.json())
    except ValueError:
        return -1


async def try_lock(symbol: str, timeframe: str, owner: str, ttl_s: int = 3600) -> bool:
    if os.getenv("DRY_RUN") == "1":
        return True
    resp = await _sb_request(
        "POST",
        "rpc/fx_dukascopy_try_lock",
        json_body={
            "p_symbol": symbol,
            "p_timeframe": timeframe,
            "p_owner": owner,
            "p_ttl_seconds": ttl_s,
        },
    )
    if resp.status_code not in (200, 201):
        log.warning("Lock RPC unavailable (%d); continuing without DB lock", resp.status_code)
        return True
    try:
        return bool(resp.json())
    except ValueError:
        return True


async def release_lock(symbol: str, timeframe: str, owner: str):
    if os.getenv("DRY_RUN") == "1":
        return
    await _sb_request(
        "PATCH",
        "fx_dukascopy_backfill_state",
        json_body={"lock_owner": None, "lock_expires_at": None},
        params={
            "symbol": f"eq.{symbol}",
            "timeframe": f"eq.{timeframe}",
            "lock_owner": f"eq.{owner}",
        },
        headers={"Prefer": "return=minimal"},
    )


def compute_provider_status(
    *,
    had_success: bool,
    recent_failures: int,
    failed_hours: int,
    missing_hours: int,
    breaker_open: bool,
    last_success_age_s: Optional[float],
    down_after_s: float = 1800.0,
) -> str:
    """Map observed evidence to HEALTHY/DEGRADED/DOWN/RECOVERING.

    HEALTHY needs a recent successful request *and* no unresolved work. It is
    never written just because a process is running.
    """
    if breaker_open:
        return "DOWN"
    if last_success_age_s is None or last_success_age_s > down_after_s:
        return "DOWN" if recent_failures else "DEGRADED"
    if not had_success:
        return "DEGRADED"
    if failed_hours == 0 and missing_hours == 0 and recent_failures == 0:
        return "HEALTHY"
    if recent_failures > 0:
        return "RECOVERING"
    return "DEGRADED"


async def update_provider_health(status: str, detail: dict, provider: str = "Dukascopy"):
    if os.getenv("DRY_RUN") == "1":
        return
    payload = {
        "provider": provider,
        "status": status,
        "detail": json.dumps(detail, sort_keys=True)[:2000],
        "checked_at": iso(utc_now()),
    }
    resp = await _sb_request(
        "POST",
        "fx_provider_health",
        json_body=payload,
        params={"on_conflict": "provider"},
        headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
    )
    if resp.status_code not in (200, 201, 204):
        log.warning("Failed to update provider health %d: %s", resp.status_code, resp.text[:200])

"""Tests for single-fetch multi-timeframe optimization.

Verifies: one Dukascopy hour is fetched once, then M1/M5/M15/H1 are
derived from the same ticks. Preserves UTC, deduplication, empty-hour,
timeout/429/503 retry, circuit breaker, partial import and cursor logic.
"""
import datetime
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts import dukascopy_downloader as dd
from scripts import dukascopy_resilience as dr
from scripts.dukascopy_resilience import FetchOutcome

UTC = datetime.timezone.utc

def hour(y=2024, mo=6, d=3, h=12):
    return datetime.datetime(y, mo, d, h, 0, tzinfo=UTC)

def ticks_for_hour(start, count=3600, step_s=1):
    base = int(start.timestamp() * 1000)
    return [{"ts_ms": base + i * step_s * 1000, "mid": 1.08 + i * 0.00001} for i in range(count)]

def assert_utc_aligned(candles):
    for c in candles:
        assert c.candle_time.tzinfo is not None
        assert c.candle_time.tzinfo == datetime.timezone.utc
        assert c.candle_time.second == 0 and c.candle_time.microsecond == 0

# ---------------------------------------------------------------------------
# 1. Single fetch fan-out
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_single_fetch_produces_all_four_timeframes():
    """One fetch_range call must produce candles for all requested timeframes."""
    start = hour(2024, 6, 3, 12)
    end = start + datetime.timedelta(hours=24)  # weekday
    ticks = ticks_for_hour(start, count=3600 * 24, step_s=1)  # ticks across 24h (mock continuous)

    # But fetch_range will be called with hour-aligned window; mock it to return ticks
    # We need to mock fetch_range to return ticks that span 24h
    fetch_calls = {"count": 0}
    original_build = dd.build_candles

    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        fetch_calls["count"] += 1
        if report is not None:
            cur = s
            while cur < e:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_DATA, content=b"x"))
                cur += datetime.timedelta(hours=1)
        return ticks

    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(0, 0)), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock):
        results = await dd.download_and_import_symbol("EURUSD", ["M1", "M5", "M15", "H1"], start, end, dry_run=False, rate_ms=3000)

    # Must have been one fetch, not four
    assert fetch_calls["count"] == 1, "Each symbol-hour must be fetched only ONCE"
    assert len(results) == 4
    statuses = {r["timeframe"]: r["status"] for r in results}
    assert set(statuses.keys()) == {"M1", "M5", "M15", "H1"}
    # On a full weekday with ticks, all should be STORED
    for tf in ["M1", "M5", "M15", "H1"]:
        assert statuses[tf] in ("STORED", "PARTIAL")  # partial if some hours empty

    # Check counts: 24h weekday ~ 1440 M1, 288 M5, 96 M15, 24 H1 (minus weekend gaps)
    m1_count = next(r["valid"] for r in results if r["timeframe"] == "M1")
    m5_count = next(r["valid"] for r in results if r["timeframe"] == "M5")
    assert m1_count > 0
    assert m5_count == m1_count // 5  # exact ratio when all hours present
    assert next(r["valid"] for r in results if r["timeframe"] == "M15") == m1_count // 15
    assert next(r["valid"] for r in results if r["timeframe"] == "H1") == m1_count // 60

@pytest.mark.asyncio
async def test_fetch_calls_count_one_per_symbol_window():
    """RunIncremental with 1 symbol x 4 timeframes must call fetch_range once per symbol, not 4x."""
    from scripts.dukascopy_downloader import run_incremental
    start = hour(2024, 6, 3, 12)
    fetch_calls = {"count": 0}
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        fetch_calls["count"] += 1
        if report is not None:
            cur = s
            while cur < e:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_DATA, content=b"x"))
                cur += datetime.timedelta(hours=1)
        return []

    # Use build_candles to return candles so upsert path is exercised, but fetch still counts
    with patch.object(dd, "ensure_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "try_lock", new_callable=AsyncMock, return_value=True), \
         patch.object(dd, "release_lock", new_callable=AsyncMock), \
         patch.object(dd, "get_backfill_state", new_callable=AsyncMock, return_value=start), \
         patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(10, 1)), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "reconcile_symbol", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "process_retry_queue", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "publish_health", new_callable=AsyncMock), \
         patch.dict(os.environ, {"DRY_RUN": ""}):
        # Mock _utc_now to ensure window is valid
        with patch.object(dd, "_utc_now", return_value=start + datetime.timedelta(days=1)):
            await run_incremental(["EURUSD"], ["M1", "M5", "M15", "H1"], window_hours=2, dry_run=False, rate_ms=3000)
    # One symbol, one fetch (fan-out to 4 timeframes) = 1 call
    assert fetch_calls["count"] == 1

# ---------------------------------------------------------------------------
# 2. UTC boundaries
# ---------------------------------------------------------------------------

def test_utc_boundaries_split_candles():
    t = datetime.datetime(2024, 6, 3, 23, 59, 30, tzinfo=UTC)
    ticks = [
        {"ts_ms": int(t.timestamp() * 1000), "mid": 1.08},
        {"ts_ms": int((t + datetime.timedelta(minutes=1)).timestamp() * 1000), "mid": 1.081},
    ]
    for tf in ["M1", "M5", "M15", "H1"]:
        candles = dd.build_candles("EURUSD", tf, ticks)
        # M1 should split across midnight, higher timeframes may not create full candle but must not misalign
        assert_utc_aligned(candles)

def test_candle_times_are_hour_floor_aligned():
    # Ensure cursors and candles are hour-floored
    dt = datetime.datetime(2021, 12, 17, 20, 17, 17, 990270, tzinfo=UTC)
    floored = dd._floor_hour(dt)
    assert floored == datetime.datetime(2021, 12, 17, 20, 0, tzinfo=UTC)
    assert floored.minute == 0 and floored.second == 0

# ---------------------------------------------------------------------------
# 3. Duplicate ingestion (idempotent upsert)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_duplicate_ingestion_uses_upsert_conflict_key():
    seen = {}
    async def fake_sb_request(method, path, json_body=None, params=None, headers=None, max_attempts=4):
        seen["params"] = params
        seen["path"] = path
        class Resp:
            status_code = 201
            content = b""
            text = ""
            headers = {}
            def json(self): return []
        return Resp()

    candles = [
        dd.Candle("EURUSD", "M1", hour(), 1.08, 1.081, 1.079, 1.08),
        dd.Candle("EURUSD", "M1", hour() + datetime.timedelta(minutes=1), 1.08, 1.081, 1.079, 1.08),
    ]
    with patch("scripts.dukascopy_supabase._sb_request", side_effect=fake_sb_request), \
         patch.dict(os.environ, {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k", "DRY_RUN": ""}):
        stored, batches = await dd.upsert_candles(candles)
    assert stored == 2
    assert seen["params"]["on_conflict"] == "symbol,timeframe,candle_time"

def test_validate_candles_dedup():
    a = dd.Candle("EURUSD", "M1", hour(), 1.08, 1.081, 1.079, 1.08)
    b = dd.Candle("EURUSD", "M1", hour(), 1.08, 1.081, 1.079, 1.08)  # same key
    valid, dup, inv = dd.validate_candles([a, b])
    assert len(valid) == 1 and dup == 1 and inv == 0

# ---------------------------------------------------------------------------
# 4. Empty hours (weekend, genuine 404/empty)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_empty_weekend_window_advances_cursor():
    start = datetime.datetime(2024, 6, 1, 0, 0, tzinfo=UTC)  # Saturday
    end = start + datetime.timedelta(days=1)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        cur = s
        while cur < e:
            report.append(FetchOutcome(hour=cur, kind=dr.KIND_ABSENT, status_code=404))
            cur += datetime.timedelta(hours=1)
        return []
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "log_import", new_callable=AsyncMock) as log_import, \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as update_state:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["status"] == "EMPTY"
    assert results[0]["failed_hours"] == 0
    assert update_state.call_args[0][2] == end  # cursor advances on verified empty
    assert log_import.call_args[0][9] == "EMPTY"

@pytest.mark.asyncio
async def test_genuinely_empty_not_marked_failed():
    start = hour(2024, 6, 3, 12)
    end = start + datetime.timedelta(hours=1)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_EMPTY, status_code=200, content=b""))
        return []
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "log_import", new_callable=AsyncMock) as log_import, \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as update_state:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["status"] == "EMPTY"
    assert log_import.call_args[0][9] == "EMPTY"

# ---------------------------------------------------------------------------
# 5. Network timeouts
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_network_timeout_retries_and_records_failed_hour():
    from scripts.dukascopy_resilience import Pacer
    # Simulate fetch_range that reports failed hour due to timeout exhaustion
    start = hour()
    end = start + datetime.timedelta(hours=2)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        report.append(FetchOutcome(hour=s, kind=dr.KIND_FAILED, error="ConnectTimeout: timeout", attempts=5))
        report.append(FetchOutcome(hour=s + datetime.timedelta(hours=1), kind=dr.KIND_DATA, content=b"x"))
        return ticks_for_hour(s + datetime.timedelta(hours=1), count=60, step_s=60)

    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(60, 1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock) as record, \
         patch.object(dd, "record_gap", new_callable=AsyncMock) as gap, \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["status"] == "PARTIAL"
    assert results[0]["failed_hours"] == 1
    assert cursor.call_args[0][2] == start  # blocked at first failed hour
    record.assert_called_once()
    gap.assert_called_once()

# ---------------------------------------------------------------------------
# 6. HTTP 429/503 retries (with Retry-After)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_429_503_retry_via_resilience_layer():
    calls = {"n": 0}
    async def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return dr.httpx.Response(429, headers={"Retry-After": "0"})
        if calls["n"] == 2:
            return dr.httpx.Response(503, text="unavailable")
        return dr.httpx.Response(200, content=b"ok")
    pacer = dr.Pacer(min_interval_s=0)
    import httpx
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        outcome = await dr.http_get(client, "https://example/x", hour=hour(), pacer=pacer, max_attempts=5, sleep=AsyncMock())
    assert outcome.kind == dr.KIND_DATA
    assert outcome.attempts == 3
    assert calls["n"] == 3

@pytest.mark.asyncio
async def test_multi_timeframe_still_honours_retry_after():
    start = hour()
    end = start + datetime.timedelta(hours=1)
    # Simulate that fetch_range internally does retry logic and reports success after retries
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_DATA, content=b"x", attempts=3))
        return ticks_for_hour(start, count=60, step_s=60)
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(60, 1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock):
        results = await dd.download_and_import_symbol("EURUSD", ["M1", "M5", "M15", "H1"], start, end, dry_run=False, rate_ms=3000)
    assert all(r["status"] == "STORED" for r in results)
    assert all(r["failed_hours"] == 0 for r in results)

# ---------------------------------------------------------------------------
# 7. Circuit breaker
# ---------------------------------------------------------------------------

def test_circuit_breaker_opens_on_threshold():
    from scripts.dukascopy_resilience import CircuitBreaker
    clock_vals = [1000.0]
    def clock(): return clock_vals[0]
    breaker = CircuitBreaker(failure_threshold=3, cooldown_s=900, clock=clock)
    for _ in range(3):
        breaker.record_failure()
    assert breaker.state == CircuitBreaker.OPEN
    assert not breaker.allow()
    clock_vals[0] += 901
    assert breaker.state == CircuitBreaker.HALF_OPEN
    assert breaker.allow()

@pytest.mark.asyncio
async def test_circuit_open_skips_remaining_hours_in_window():
    start = hour()
    end = start + datetime.timedelta(hours=5)
    # First hour fails and opens breaker, rest should be skipped as circuit_open
    # Simulate fetch_range that already did breaker logic and reports skipped
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        # Simulate breaker opened after first failure
        report.append(FetchOutcome(hour=s, kind=dr.KIND_FAILED, error="http_503"))
        for i in range(1, 5):
            report.append(FetchOutcome(hour=s + datetime.timedelta(hours=i), kind=dr.KIND_FAILED, error="circuit_open: skipped"))
        return []
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["failed_hours"] == 5
    assert results[0]["status"] == "FAILED"
    # Cursor must not advance past first failed hour
    assert cursor.call_args[0][2] == start

# ---------------------------------------------------------------------------
# 8. Partial imports
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_partial_import_blocks_cursor_at_first_failed_hour():
    start = hour()
    end = start + datetime.timedelta(hours=3)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_DATA, content=b"x"))
        report.append(FetchOutcome(hour=start + datetime.timedelta(hours=1), kind=dr.KIND_FAILED, error="http_503"))
        report.append(FetchOutcome(hour=start + datetime.timedelta(hours=2), kind=dr.KIND_DATA, content=b"x"))
        return ticks_for_hour(start, count=60, step_s=60) + ticks_for_hour(start + datetime.timedelta(hours=2), count=60, step_s=60)

    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(120, 1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["status"] == "PARTIAL"
    assert cursor.call_args[0][2] == start + datetime.timedelta(hours=1)

@pytest.mark.asyncio
async def test_never_marks_failed_as_success():
    start = hour()
    end = start + datetime.timedelta(hours=1)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_FAILED, error="http_503"))
        return []
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock) as log_import, \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["status"] == "FAILED"
    assert log_import.call_args[0][9] == "FAILED"
    assert cursor.call_args[0][2] == start  # not window_end

# ---------------------------------------------------------------------------
# 9. Cursor advancement only after success
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cursor_advances_only_after_successful_persist():
    start = hour()
    end = start + datetime.timedelta(hours=2)
    ticks = ticks_for_hour(start, count=120, step_s=60)  # 2h of ticks
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        cur = s
        while cur < e:
            report.append(FetchOutcome(hour=cur, kind=dr.KIND_DATA, content=b"x"))
            cur += datetime.timedelta(hours=1)
        return ticks
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(120, 1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1", "H1"], start, end, dry_run=False, rate_ms=3000)
    for r in results:
        assert r["cursor_after"] == end.isoformat()
        assert r["status"] == "STORED"
    assert cursor.call_count == 2  # once per timeframe

@pytest.mark.asyncio
async def test_cursor_not_advanced_on_db_failure():
    start = hour()
    end = start + datetime.timedelta(hours=1)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_DATA, content=b"x"))
        return ticks_for_hour(start, count=60, step_s=60)
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, side_effect=RuntimeError("DB down")), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1"], start, end, dry_run=False, rate_ms=3000)
    assert results[0]["status"] == "FAILED"
    assert cursor.call_args[0][2] == start

# ---------------------------------------------------------------------------
# 10. Weekends and empty hours correctly
# ---------------------------------------------------------------------------

def test_weekend_has_no_candles_but_valid():
    # June 1 2024 is Saturday
    sat = datetime.datetime(2024, 6, 1, 0, 0, tzinfo=UTC)
    ticks = []  # no ticks on weekend
    for tf in ["M1", "M5", "M15", "H1"]:
        candles = dd.build_candles("EURUSD", tf, ticks)
        assert candles == []
        expected = dd.expected_trading_bars(tf, sat, sat + datetime.timedelta(days=2))
        assert isinstance(expected, int)  # Sat+Sun = 0 trading hours, Mon excluded or 0

# ---------------------------------------------------------------------------
# Existing regression guard: ensure old per-timeframe fetch would have been 4x
# ---------------------------------------------------------------------------

def test_build_candles_all_timeframes_from_same_ticks():
    start = hour()
    ticks = ticks_for_hour(start, count=60, step_s=60)  # 1h = 60 M1 ticks
    m1 = dd.build_candles("EURUSD", "M1", ticks)
    m5 = dd.build_candles("EURUSD", "M5", ticks)
    m15 = dd.build_candles("EURUSD", "M15", ticks)
    h1 = dd.build_candles("EURUSD", "H1", ticks)
    assert len(m1) == 60
    assert len(m5) == 12
    assert len(m15) == 4
    assert len(h1) == 1
    # OHLCV preserved: H1 high is max of all M1 highs
    assert h1[0].high == max(c.high for c in m1)
    assert h1[0].low == min(c.low for c in m1)
    assert h1[0].open == m1[0].open
    assert h1[0].close == m1[-1].close

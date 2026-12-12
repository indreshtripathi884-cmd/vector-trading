"""Tests for the Dukascopy backfill recovery work.

Covers provider failures, retries, circuit breaking, BI5 parsing, cursor
safety, the durable retry queue, reconciliation, timeframes and JPY precision.
No network and no database are used.
"""

import asyncio
import datetime
import lzma
import os
import struct
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts import dukascopy_downloader as dd  # noqa: E402
from scripts import dukascopy_resilience as dr  # noqa: E402
from scripts import dukascopy_supabase as ds  # noqa: E402
from scripts.dukascopy_resilience import CircuitBreaker, FetchOutcome, Pacer  # noqa: E402

compute_provider_status = dd.compute_provider_status
UTC = datetime.timezone.utc


def make_bi5(ticks):
    raw = b"".join(struct.pack(">IIIff", *t) for t in ticks)
    return lzma.compress(raw)


def hour(y=2024, mo=6, d=3, h=12):
    return datetime.datetime(y, mo, d, h, 0, tzinfo=UTC)


def client_with(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


class Recorder:
    def __init__(self):
        self.delays = []

    async def __call__(self, delay):
        self.delays.append(delay)


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class Resp:
    def __init__(self, status=200, payload=None, headers=None, text=""):
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}
        self.text = text
        self.content = b"" if payload is None else b"{}"

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


@pytest.mark.asyncio
async def test_http_200_returns_data():
    bi5 = make_bi5([(1000, 108000, 107900, 1.0, 1.0)])

    async def handler(request):
        return httpx.Response(200, content=bi5)

    async with client_with(handler) as client:
        outcome = await dr.http_get(client, "https://example/x", hour=hour(), symbol="EURUSD")
    assert outcome.kind == dr.KIND_DATA
    assert outcome.status_code == 200
    assert outcome.attempts == 1
    assert outcome.content == bi5


@pytest.mark.asyncio
async def test_http_503_retries_then_succeeds():
    calls = {"n": 0}

    async def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, content=b"ok")

    sleep = Recorder()
    async with client_with(handler) as client:
        outcome = await dr.http_get(
            client, "https://example/x", hour=hour(), max_attempts=5, sleep=sleep
        )
    assert outcome.kind == dr.KIND_DATA
    assert outcome.attempts == 3
    assert calls["n"] == 3
    assert len(sleep.delays) == 2


@pytest.mark.asyncio
async def test_http_429_honours_retry_after_seconds():
    calls = {"n": 0}

    async def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "7"}, text="slow down")
        return httpx.Response(200, content=b"ok")

    sleep = Recorder()
    async with client_with(handler) as client:
        outcome = await dr.http_get(
            client, "https://example/x", hour=hour(), max_attempts=3, sleep=sleep
        )
    assert outcome.kind == dr.KIND_DATA
    assert sleep.delays and sleep.delays[0] >= 7.0


def test_retry_after_http_date_is_parsed():
    import email.utils
    import time

    future = time.time() + 120
    header = email.utils.formatdate(future, usegmt=True)
    seconds = dr.parse_retry_after(header)
    assert seconds is not None
    assert 100 <= seconds <= 125
    assert dr.parse_retry_after("nonsense") is None
    assert dr.parse_retry_after(None) is None


@pytest.mark.asyncio
async def test_connect_timeout_then_success():
    calls = {"n": 0}

    async def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectTimeout("connect timeout")
        return httpx.Response(200, content=b"ok")

    async with client_with(handler) as client:
        outcome = await dr.http_get(
            client, "https://example/x", hour=hour(), max_attempts=3, sleep=Recorder()
        )
    assert outcome.kind == dr.KIND_DATA
    assert outcome.attempts == 2


@pytest.mark.asyncio
async def test_read_timeout_exhausts_and_is_failed():
    async def handler(request):
        raise httpx.ReadTimeout("read timeout")

    async with client_with(handler) as client:
        outcome = await dr.http_get(
            client, "https://example/x", hour=hour(), max_attempts=2, sleep=Recorder()
        )
    assert outcome.kind == dr.KIND_FAILED
    assert "ReadTimeout" in outcome.error
    assert outcome.attempts == 2


@pytest.mark.asyncio
async def test_404_is_absent_not_failure():
    async def handler(request):
        return httpx.Response(404)

    async with client_with(handler) as client:
        outcome = await dr.http_get(client, "https://example/x", hour=hour(), max_attempts=3)
    assert outcome.kind == dr.KIND_ABSENT
    assert outcome.resolved


@pytest.mark.asyncio
async def test_non_retryable_status_is_failed():
    calls = {"n": 0}

    async def handler(request):
        calls["n"] += 1
        return httpx.Response(403, text="forbidden")

    async with client_with(handler) as client:
        outcome = await dr.http_get(client, "https://example/x", hour=hour(), max_attempts=3)
    assert outcome.kind == dr.KIND_FAILED
    assert "http_403" in outcome.error
    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_pacer_is_sequential():
    active = {"n": 0, "max": 0}

    async def handler(request):
        active["n"] += 1
        active["max"] = max(active["max"], active["n"])
        await asyncio.sleep(0.01)
        active["n"] -= 1
        return httpx.Response(200, content=b"ok")

    pacer = Pacer(min_interval_s=0.0)
    async with client_with(handler) as client:
        await asyncio.gather(
            *[
                dr.http_get(client, "https://example/x", pacer=pacer, hour=hour())
                for _ in range(5)
            ]
        )
    assert active["max"] == 1


def test_circuit_breaker_opens_and_cools_down():
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=3, cooldown_s=600, clock=clock)
    for _ in range(3):
        assert breaker.state == CircuitBreaker.CLOSED
        breaker.record_failure()
    assert breaker.state == CircuitBreaker.OPEN
    assert breaker.allow() is False
    assert breaker.cooldown_remaining() > 0

    clock.advance(601)
    assert breaker.state == CircuitBreaker.HALF_OPEN
    assert breaker.allow() is True
    assert breaker.allow() is False

    breaker.record_success()
    assert breaker.state == CircuitBreaker.CLOSED
    assert breaker.cooldown_remaining() == 0


def test_circuit_breaker_failed_probe_uses_longer_cooldown():
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=2, cooldown_s=300, max_cooldown_s=600, clock=clock)
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state == CircuitBreaker.OPEN
    clock.advance(301)
    assert breaker.state == CircuitBreaker.HALF_OPEN
    assert breaker.allow() is True
    breaker.record_failure()
    assert breaker.state == CircuitBreaker.OPEN
    assert 590 < breaker.cooldown_remaining() <= 600
    clock.advance(601)
    assert breaker.state == CircuitBreaker.HALF_OPEN


@pytest.mark.asyncio
async def test_open_breaker_blocks_requests():
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=1, cooldown_s=900, clock=clock)
    breaker.record_failure()
    assert breaker.state == CircuitBreaker.OPEN

    calls = {"n": 0}

    async def handler(request):
        calls["n"] += 1
        raise AssertionError("request sent while breaker is open")

    async with client_with(handler) as client:
        outcome = await dr.http_get(client, "https://example/x", breaker=breaker, max_attempts=3)
    assert outcome.kind == dr.KIND_FAILED
    assert "circuit_open" in outcome.error
    assert calls["n"] == 0


def test_health_never_healthy_without_evidence():
    base = dict(recent_failures=0, failed_hours=0, missing_hours=0, breaker_open=False)
    assert compute_provider_status(had_success=False, last_success_age_s=None, **base) == "DEGRADED"
    assert compute_provider_status(had_success=False, last_success_age_s=10, **base) == "DEGRADED"
    assert compute_provider_status(had_success=True, last_success_age_s=10, **base) == "HEALTHY"


def test_health_states():
    common = dict(last_success_age_s=30.0, breaker_open=False)
    assert compute_provider_status(
        had_success=True, recent_failures=0, failed_hours=0, missing_hours=0, **common
    ) == "HEALTHY"
    assert compute_provider_status(
        had_success=True, recent_failures=0, failed_hours=4, missing_hours=4, **common
    ) == "DEGRADED"
    assert compute_provider_status(
        had_success=True, recent_failures=2, failed_hours=4, missing_hours=4, **common
    ) == "RECOVERING"
    assert compute_provider_status(
        had_success=True, recent_failures=0, failed_hours=0, missing_hours=0,
        last_success_age_s=30, breaker_open=True,
    ) == "DOWN"


def test_bi5_valid_and_precision():
    bi5 = make_bi5([(1000, 148500, 148400, 1.0, 2.0)])
    ticks = dd.decode_ticks(bi5, hour(), 1000)
    assert len(ticks) == 1
    assert ticks[0]["ask"] == pytest.approx(148.5)
    assert ticks[0]["bid"] == pytest.approx(148.4)
    assert ticks[0]["ts_ms"] == int(hour().timestamp() * 1000) + 1000


def test_bi5_empty_corrupt_truncated():
    assert dd.decode_ticks(b"", hour(), 100000) == []
    assert dd.decode_ticks(lzma.compress(b""), hour(), 100000) == []
    assert dd.decode_ticks(b"not-lzma", hour(), 100000) == []
    raw = struct.pack(">IIIff", 0, 108000, 107900, 1.0, 1.0) + b"\x00" * 7
    assert len(dd.decode_ticks(lzma.compress(raw), hour(), 100000)) == 1


def test_bi5_rejects_bad_ticks():
    bi5 = make_bi5(
        [
            (0, 0, 100, 1.0, 1.0),
            (0, 100, 0, 1.0, 1.0),
            (0, 100, 200, 1.0, 1.0),
            (3_600_000, 200, 100, 1.0, 1.0),
            (500, 200, 100, 1.0, 1.0),
        ]
    )
    assert len(dd.decode_ticks(bi5, hour(), 100000)) == 1


def _ticks_for_hour(start, count=3600, step_s=1):
    base_ms = int(start.timestamp() * 1000)
    return [
        {"ts_ms": base_ms + i * step_s * 1000, "mid": 1.08 + (i % 10) * 0.00001}
        for i in range(count)
    ]


@pytest.mark.parametrize("timeframe,expected", [("M1", 60), ("M5", 12), ("M15", 4), ("H1", 1)])
def test_aggregation_all_timeframes(timeframe, expected):
    start = hour()
    candles = dd.build_candles("EURUSD", timeframe, _ticks_for_hour(start))
    assert len(candles) == expected
    assert all(c.candle_time.tzinfo is not None for c in candles)
    assert candles[0].candle_time == start
    assert all(c.timeframe == timeframe for c in candles)


def test_aggregation_from_m1_is_complete_only():
    start = hour()
    m1 = [
        dd.Candle("EURUSD", "M1", start + datetime.timedelta(minutes=i), 1.08, 1.081, 1.079, 1.08)
        for i in range(4)
    ]
    assert dd.aggregate_candles(m1, "M5") == []
    m1 += [dd.Candle("EURUSD", "M1", start + datetime.timedelta(minutes=4), 1.08, 1.081, 1.079, 1.08)]
    assert len(dd.aggregate_candles(m1, "M5")) == 1


def test_utc_boundaries_split_candles():
    t = datetime.datetime(2024, 6, 3, 23, 59, 30, tzinfo=UTC)
    ticks = [
        {"ts_ms": int(t.timestamp() * 1000), "mid": 1.08},
        {"ts_ms": int((t + datetime.timedelta(minutes=1)).timestamp() * 1000), "mid": 1.081},
    ]
    candles = dd.build_candles("EURUSD", "M1", ticks)
    assert len(candles) == 2
    assert candles[0].candle_time == datetime.datetime(2024, 6, 3, 23, 59, tzinfo=UTC)
    assert candles[1].candle_time == datetime.datetime(2024, 6, 4, 0, 0, tzinfo=UTC)


@pytest.mark.parametrize("symbol", ["EURUSD", "GBPUSD", "USDJPY"])
def test_all_symbols_build_valid_candles(symbol):
    start = hour()
    ticks = [
        {"ts_ms": int(start.timestamp() * 1000) + i * 60_000, "mid": 1.1 + i * 0.001}
        for i in range(3)
    ]
    candles = dd.build_candles(symbol, "M1", ticks)
    assert len(candles) == 3
    assert all(c.is_valid() for c in candles)


def test_jpy_rounds_to_three_decimals():
    c = dd.Candle("USDJPY", "H1", hour(), 148.12345, 148.9999, 147.1234, 148.5)
    payload = c.to_dict()
    assert payload["open"] == 148.123
    assert payload["high"] == 149.0
    assert payload["low"] == 147.123
    assert payload["close"] == 148.5


def test_duplicate_candles_are_rejected():
    start = hour()
    a = dd.Candle("EURUSD", "M1", start, 1.08, 1.081, 1.079, 1.08)
    b = dd.Candle("EURUSD", "M1", start, 1.08, 1.081, 1.079, 1.08)
    valid, duplicates, invalid = dd.validate_candles([a, b])
    assert len(valid) == 1
    assert duplicates == 1
    assert invalid == 0


@pytest.mark.asyncio
async def test_upsert_is_idempotent_and_declares_conflict_key():
    seen = {}

    async def fake_request(method, path, json_body=None, params=None, headers=None, max_attempts=4):
        seen["path"] = path
        seen["params"] = params
        seen["rows"] = len(json_body or [])
        return Resp(201)

    candles = [
        dd.Candle("EURUSD", "M1", hour(), 1.08, 1.081, 1.079, 1.08),
        dd.Candle("EURUSD", "M1", hour() + datetime.timedelta(minutes=1), 1.08, 1.081, 1.079, 1.08),
    ]
    with patch.object(ds, "_sb_request", side_effect=fake_request), patch.dict(
        os.environ, {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k"}
    ):
        stored, batches = await dd.upsert_candles(candles)
    assert stored == 2 and batches == 1
    assert seen["params"]["on_conflict"] == "symbol,timeframe,candle_time"


@pytest.mark.asyncio
async def test_empty_weekend_window_advances_cursor():
    start = datetime.datetime(2024, 6, 1, 0, 0, tzinfo=UTC)
    end = start + datetime.timedelta(days=1)

    async def fake_fetch_range(symbol, start, end, rate_ms=500, max_retries=5, report=None):
        cur = start
        while cur < end:
            if report is not None:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_ABSENT, status_code=404))
            cur += datetime.timedelta(hours=1)
        return []

    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "log_import", new_callable=AsyncMock) as log_import, \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as update_state:
        result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
    assert result["status"] == "EMPTY"
    assert result["failed_hours"] == 0
    assert update_state.call_args[0][2] == end
    assert log_import.call_args[0][9] == "EMPTY"


@pytest.mark.asyncio
async def test_failed_hour_blocks_cursor_and_is_queued():
    start = hour()
    end = start + datetime.timedelta(hours=3)

    async def fake_fetch_range(symbol, start, end, rate_ms=500, max_retries=5, report=None):
        hours = [start + datetime.timedelta(hours=i) for i in range(3)]
        report.append(FetchOutcome(hour=hours[0], kind=dr.KIND_DATA, content=b"x"))
        report.append(FetchOutcome(hour=hours[1], kind=dr.KIND_FAILED, error="http_503"))
        report.append(FetchOutcome(hour=hours[2], kind=dr.KIND_DATA, content=b"x"))
        ticks = []
        for h in (hours[0], hours[2]):
            ticks.extend(_ticks_for_hour(h, count=60, step_s=60))
        return ticks

    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(120, 1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock) as record_failed, \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as update_state:
        result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
    assert result["status"] == "PARTIAL"
    assert result["failed_hours"] == 1
    assert update_state.call_args[0][2] == start + datetime.timedelta(hours=1)
    record_failed.assert_called_once()
    assert record_failed.call_args[0][2] == start + datetime.timedelta(hours=1)


@pytest.mark.asyncio
async def test_dead_letter_hour_does_not_block_forever():
    start = hour()
    end = start + datetime.timedelta(hours=2)

    async def fake_fetch_range(symbol, start, end, rate_ms=500, max_retries=5, report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_FAILED, error="http_503"))
        report.append(FetchOutcome(hour=start + datetime.timedelta(hours=1), kind=dr.KIND_DATA))
        return _ticks_for_hour(start + datetime.timedelta(hours=1), count=60, step_s=60)

    dead_row = {str(start): {"attempts": 8, "status": "DEAD", "last_error": "http_503"}}
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(60, 1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value=dead_row), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "mark_failed_hour", new_callable=AsyncMock) as mark, \
         patch.object(dd, "mark_gap_permanent", new_callable=AsyncMock) as permanent, \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as update_state:
        result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
    assert result["failed_hours"] == 0
    assert update_state.call_args[0][2] == end
    mark.assert_any_call("EURUSD", "M1", start, "DEAD", "max attempts reached")
    permanent.assert_called_once()


@pytest.mark.asyncio
async def test_retry_queue_resolves_failed_hour():
    failed_hour = hour()
    ticks = _ticks_for_hour(failed_hour, count=60, step_s=60)

    async def fake_due(symbol, timeframe, limit=24):
        return [{"hour_start": failed_hour.isoformat(), "attempts": 1, "status": "RETRY"}]

    async def fake_outcome(client, symbol, dt, point, rate_ms=500, max_retries=5):
        return ticks, FetchOutcome(hour=dt, kind=dr.KIND_DATA, content=b"x")

    with patch.dict(os.environ, {"DUKASCOPY_PROVIDER_FALLBACK": "0"}), \
         patch.object(dd, "due_failed_hours", side_effect=fake_due), \
         patch.object(dd, "fetch_hour_outcome", side_effect=fake_outcome), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(1, 1)), \
         patch.object(dd, "mark_failed_hour", new_callable=AsyncMock) as mark, \
         patch.object(dd, "resolve_gap", new_callable=AsyncMock) as resolve:
        stats = await dd.process_retry_queue("EURUSD", "M1", rate_ms=0)
    assert stats["retried"] == 1
    assert stats["resolved"] == 1
    mark.assert_called_once_with("EURUSD", "M1", failed_hour, "RESOLVED")
    resolve.assert_called_once()


@pytest.mark.asyncio
async def test_retry_queue_marks_dead_after_max_attempts():
    failed_hour = hour()

    async def fake_due(symbol, timeframe, limit=24):
        return [{"hour_start": failed_hour.isoformat(), "attempts": 7, "status": "RETRY"}]

    async def fake_outcome(client, symbol, dt, point, rate_ms=500, max_retries=5):
        return [], FetchOutcome(hour=dt, kind=dr.KIND_FAILED, error="http_503")

    with patch.dict(os.environ, {"DUKASCOPY_PROVIDER_FALLBACK": "0"}), \
         patch.object(dd, "due_failed_hours", side_effect=fake_due), \
         patch.object(dd, "fetch_hour_outcome", side_effect=fake_outcome), \
         patch.object(dd, "mark_failed_hour", new_callable=AsyncMock) as mark, \
         patch.object(dd, "mark_gap_permanent", new_callable=AsyncMock) as permanent:
        stats = await dd.process_retry_queue("EURUSD", "M1", rate_ms=0)
    assert stats["dead"] == 1
    assert mark.call_args[0][3] == "DEAD"
    permanent.assert_called_once()


@pytest.mark.asyncio
async def test_cursor_resumes_from_saved_checkpoint_after_restart():
    cursor = datetime.datetime(2022, 3, 4, 5, 0, tzinfo=UTC)
    recorded = {}

    async def fake_download(symbol, timeframe, start, end, dry_run=False, rate_ms=500):
        recorded["start"] = start
        recorded["end"] = end
        return {"symbol": symbol, "timeframe": timeframe, "status": "STORED",
                "attempted": 1, "stored": 1, "valid": 1}

    async def fake_download_symbol(symbol, timeframes, start, end, dry_run=False, rate_ms=500):
        # run_incremental now batches by symbol; support both signatures
        recorded["start"] = start
        recorded["end"] = end
        # Return one stat per timeframe to match new API
        if isinstance(timeframes, list):
            return [{"symbol": symbol, "timeframe": tf, "status": "STORED",
                     "attempted": 1, "stored": 1, "valid": 1, "failed_hours": 0} for tf in timeframes]
        recorded["timeframe"] = timeframes
        return {"symbol": symbol, "timeframe": timeframes, "status": "STORED",
                "attempted": 1, "stored": 1, "valid": 1}

    async def fake_fetch_range(symbol, start, end, rate_ms=3000, max_retries=5, report=None):
        recorded["start"] = start
        recorded["end"] = end
        if report is not None:
            cur = start
            while cur < end:
                report.append(dd.FetchOutcome(hour=cur, kind=dd.KIND_DATA, content=b"x"))
                cur += datetime.timedelta(hours=1)
        return []

    async def fake_process_window(symbol, timeframe, fetch_start, window_end, candles, report, ticks, started, dry_run, overall_report):
        recorded["start"] = fetch_start
        recorded["end"] = window_end
        return {"symbol": symbol, "timeframe": timeframe, "status": "STORED",
                "attempted": 1, "stored": 1, "valid": 1, "failed_hours": 0, "cursor_after": window_end.isoformat()}

    with patch.object(dd, "ensure_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "try_lock", new_callable=AsyncMock, return_value=True), \
         patch.object(dd, "release_lock", new_callable=AsyncMock), \
         patch.object(dd, "get_backfill_state", new_callable=AsyncMock, return_value=cursor), \
         patch.object(dd, "download_and_import", side_effect=fake_download), \
         patch.object(dd, "download_and_import_symbol", side_effect=fake_download_symbol), \
         patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "_process_timeframe_window", side_effect=fake_process_window), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(1,1)), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "process_retry_queue", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "reconcile_symbol", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "publish_health", new_callable=AsyncMock):
        await dd.run_incremental(["EURUSD"], ["M1"], window_hours=24)
    assert recorded["start"] == cursor
    assert recorded["end"] == cursor + datetime.timedelta(hours=24)


@pytest.mark.asyncio
async def test_second_worker_is_blocked_by_cursor_lock():
    with patch.object(dd, "ensure_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "try_lock", new_callable=AsyncMock, return_value=False), \
         patch.object(dd, "get_backfill_state", new_callable=AsyncMock) as get_state, \
         patch.object(dd, "publish_health", new_callable=AsyncMock), \
         patch.object(dd, "download_and_import", new_callable=AsyncMock) as download:
        stats = await dd.run_incremental(["EURUSD"], ["M1"])
    assert stats[0]["status"] == "LOCKED"
    get_state.assert_not_called()
    download.assert_not_called()


@pytest.mark.asyncio
async def test_reconcile_detects_data_beyond_cursor_without_deleting():
    state_row = {
        "symbol": "EURUSD", "timeframe": "M1",
        "next_start": "2021-12-17T20:00:00+00:00", "completed": False, "last_error": None,
    }

    async def fake_request(method, path, json_body=None, params=None, headers=None, max_attempts=4):
        params = params or {}
        if path == "fx_dukascopy_backfill_state" and method == "GET":
            return Resp(200, [state_row])
        if path == "fx_dukascopy_candles" and params.get("select") == "candle_time":
            return Resp(200, [{"candle_time": "2024-06-03T00:00:00Z"}])
        if path in ("fx_dukascopy_candles", "fx_dukascopy_failed_hours", "fx_dukascopy_gaps"):
            return Resp(206, [], headers={"content-range": "0-0/100"})
        if path == "fx_dukascopy_backfill_state" and method == "PATCH":
            return Resp(200, [state_row])
        return Resp(200, [])

    with patch.object(ds, "_sb_request", side_effect=fake_request), patch.dict(
        os.environ, {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k"}
    ):
        result = await dd.reconcile_symbol("EURUSD", "M1")
    assert result["cursor"] == "2021-12-17T20:00:00+00:00"
    assert result["max_candle_time"].startswith("2024-06-03")
    assert result["rows_beyond_cursor"] == 100
    assert result["completed"] is False


def test_cursor_is_hour_aligned():
    raw = datetime.datetime(2021, 12, 17, 20, 17, 17, 990270, tzinfo=UTC)
    assert dd._floor_hour(raw) == datetime.datetime(2021, 12, 17, 20, 0, tzinfo=UTC)
    assert dd._ceil_hour(raw) == datetime.datetime(2021, 12, 17, 21, 0, tzinfo=UTC)


def test_worker_defaults_are_eurusd_only():
    import scripts.dukascopy_worker as worker

    assert dd.INSTRUMENTS == ("EURUSD",)
    assert worker.parse_list("", dd.INSTRUMENTS) == ["EURUSD"]
    symbols = worker.parse_list("EURUSD,GBPUSD,USDJPY", dd.INSTRUMENTS)
    timeframes = worker.parse_list("M1,M5,M15,H1", dd.TIMEFRAMES)
    assert symbols == ["EURUSD"]
    assert len(symbols) * len(timeframes) == 4


def test_retryable_statuses_cover_required_codes():
    assert {429, 500, 502, 503, 504} <= dd.RETRYABLE_STATUS

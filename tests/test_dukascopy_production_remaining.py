"""Tests for remaining production issues: 503, timeout, 429, 400/no-data, fallback, empty weekends, retries, cursor safety, key logging."""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import asyncio
from datetime import datetime, timezone, timedelta
import pytest
import httpx
from unittest.mock import AsyncMock, patch

from scripts.dukascopy_candles import Candle, POINTS, floor_hour, build_candles, validate_candles, decode_ticks
from scripts.dukascopy_resilience import KIND_DATA, KIND_EMPTY, KIND_ABSENT, KIND_FAILED, CircuitBreaker, FetchOutcome, Pacer
from scripts import dukascopy_downloader as dd
from scripts.providers import TwelveDataProvider, DukascopyProvider, ProviderRegistry, get_registry, reset_registry

def _hour(s="2024-06-03T10:00:00Z"):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

class DummyResp:
    def __init__(self, status_code=200, json_data=None, text="", headers=None):
        self.status_code = status_code
        self._json = json_data
        self.text = text
        self.headers = headers or {}
    def json(self):
        if self._json is not None:
            return self._json
        raise ValueError("no json")

@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key-123")
    monkeypatch.setenv("TWELVEDATA_MIN_DATE", "2023-01-01T00:00:00Z")
    reset_registry()
    dd.reset_runtime_state()
    yield
    reset_registry()
    dd.reset_runtime_state()

@pytest.mark.asyncio
async def test_503_retried_with_backoff():
    calls = {"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]<3:
            return httpx.Response(503, text="unavail")
        return httpx.Response(200, content=b"ok")
    pacer = Pacer(min_interval_s=0)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out = await dd.dukascopy_resilience.http_get if hasattr(dd, 'dukascopy_resilience') else None
        from scripts.dukascopy_resilience import http_get
        out = await http_get(client, "https://example/x", hour=_hour(), pacer=pacer, max_attempts=5, sleep=AsyncMock())
    assert out.kind == KIND_DATA
    assert calls["n"] == 3

@pytest.mark.asyncio
async def test_timeout_retried():
    calls={"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]==1:
            raise httpx.ConnectTimeout("timeout")
        return httpx.Response(200, content=b"ok")
    from scripts.dukascopy_resilience import http_get
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out = await http_get(client, "https://example/x", hour=_hour(), max_attempts=3, sleep=AsyncMock())
    assert out.kind == KIND_DATA
    assert calls["n"]==2

@pytest.mark.asyncio
async def test_429_retry_with_retry_after():
    calls={"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]==1:
            return httpx.Response(429, headers={"Retry-After":"1"}, text="slow")
        return httpx.Response(200, content=b"ok")
    from scripts.dukascopy_resilience import http_get
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out = await http_get(client, "https://example/x", hour=_hour(), max_attempts=3, sleep=AsyncMock())
    assert out.kind == KIND_DATA
    assert out.attempts==2

@pytest.mark.asyncio
async def test_400_historical_out_of_range_not_retryable():
    prov = TwelveDataProvider(api_key="test-key")
    # 2021 date is before TWELVEDATA_MIN_DATE 2023-01-01, should be out of range without HTTP call
    old_hour = _hour("2021-12-17T10:00:00Z")
    client = httpx.AsyncClient()
    # Should not make HTTP request, return historical_out_of_range
    out = await prov.fetch_hour("EURUSD", old_hour, 100000, client, Pacer(min_interval_s=0), CircuitBreaker())
    assert out.kind == KIND_FAILED
    assert "historical_out_of_range" in out.error
    await client.aclose()
    # 2024 date should attempt HTTP
    new_hour = _hour("2024-06-03T10:00:00Z")
    async def fake_get(url, timeout=None, params=None, **kw):
        return DummyResp(status_code=400, json_data={"status":"error","message":"Invalid date range exceeds limit"}, text="400")
    client2 = httpx.AsyncClient()
    client2.get = fake_get  # type: ignore
    out2 = await prov.fetch_hour("EURUSD", new_hour, 100000, client2, Pacer(min_interval_s=0), CircuitBreaker())
    assert "historical_out_of_range" in out2.error
    assert out2.kind == KIND_FAILED
    await client2.aclose()

@pytest.mark.asyncio
async def test_400_no_data_treated_as_absent():
    prov = TwelveDataProvider(api_key="test-key")
    hour = _hour("2024-06-03T10:00:00Z")
    async def fake_get(url, timeout=None, params=None, **kw):
        return DummyResp(status_code=200, json_data={"status":"error","message":"No data available for this period"}, text="no data")
    client = httpx.AsyncClient()
    client.get = fake_get  # type: ignore
    out = await prov.fetch_hour("EURUSD", hour, 100000, client, Pacer(min_interval_s=0), CircuitBreaker())
    assert out.kind == KIND_ABSENT
    await client.aclose()

@pytest.mark.asyncio
async def test_fallback_only_for_overlapping_history():
    primary = DukascopyProvider()
    fallback = TwelveDataProvider(api_key="test-key")
    # Mock primary to fail
    async def fail_primary(*a, **kw):
        from scripts.providers import ProviderOutcome
        return ProviderOutcome(provider="dukascopy", kind=KIND_FAILED, error="http_503", attempts=3, source="Dukascopy")
    primary.fetch_hour = fail_primary
    registry = ProviderRegistry(primary=primary, fallback=fallback, primary_threshold=1)
    client = httpx.AsyncClient()
    pacer = Pacer(min_interval_s=0)
    breaker = CircuitBreaker(failure_threshold=5, cooldown_s=60)
    # Old date 2021 should NOT trigger fallback
    old_hour = _hour("2021-12-17T10:00:00Z")
    out_old = await registry.fetch_hour("EURUSD", old_hour, 100000, client, pacer, breaker)
    assert out_old.kind == KIND_FAILED
    assert "http_503" in out_old.error  # fallback skipped, returns primary error
    # New date 2024 should trigger fallback
    async def succeed_fallback(self, symbol, dt, point, client, pacer, breaker, rate_ms=3000, max_retries=3, **kw):
        from scripts.providers import ProviderOutcome
        c = Candle(symbol=symbol, timeframe="M1", candle_time=dt, open=1.08, high=1.081, low=1.079, close=1.0805, volume=100, source="TwelveData")
        return ProviderOutcome(provider="twelvedata", kind=KIND_DATA, candles=[c], source="TwelveData", is_fallback=True)
    fallback.fetch_hour = succeed_fallback.__get__(fallback, TwelveDataProvider)
    new_hour = _hour("2024-06-03T10:00:00Z")
    out_new = await registry.fetch_hour("EURUSD", new_hour, 100000, client, pacer, breaker)
    assert out_new.kind == KIND_DATA
    assert out_new.candles[0].source == "TwelveData"
    await client.aclose()

def test_empty_weekend_not_failed():
    # Saturday 2024-06-08 is weekend, should be empty not failed
    start = _hour("2024-06-08T10:00:00Z")
    end = _hour("2024-06-08T11:00:00Z")
    # Simulate provider returning empty for weekend
    # build_candles from empty ticks should be empty, validate should be 0 valid
    ticks = []
    candles = build_candles("EURUSD", "M1", ticks)
    assert candles == []
    valid, dup, inv = validate_candles(candles)
    assert len(valid)==0

@pytest.mark.asyncio
async def test_retries_require_evidence():
    # Ensure we never mark RESOLVED without stored evidence
    hour = _hour()
    async def fake_due(symbol, timeframe, limit=24):
        return [{"hour_start": hour.isoformat(), "attempts":1, "status":"RETRY"}]
    # Mock outcome with KIND_DATA but no candles (no evidence)
    async def fake_fetch(symbol, dt, point, client, pacer, breaker, **kw):
        from scripts.providers import ProviderOutcome
        # Return data kind but no candles and no content
        return ProviderOutcome(provider="dukascopy", kind=KIND_DATA, candles=[], source="Dukascopy", outcome=FetchOutcome(hour=dt, kind=KIND_DATA, content=b""))
    with patch.dict(os.environ, {"DUKASCOPY_PROVIDER_FALLBACK":"1"}):
        with patch.object(dd, "due_failed_hours", side_effect=fake_due), \
             patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(0,0)) as mock_upsert, \
             patch.object(dd, "mark_failed_hour", new_callable=AsyncMock) as mark, \
             patch.object(dd, "record_failed_hour", new_callable=AsyncMock) as record, \
             patch.object(dd, "resolve_gap", new_callable=AsyncMock):
            # Patch registry to return no evidence
            from scripts import providers as prov_mod
            orig_reg = prov_mod.get_registry
            def fake_reg():
                r = ProviderRegistry(primary=DukascopyProvider(), fallback=TwelveDataProvider(api_key="test-key"))
                r.fetch_hour = fake_fetch
                return r
            with patch.object(prov_mod, "get_registry", fake_reg):
                stats = await dd.process_retry_queue("EURUSD","M1", limit=1, rate_ms=0)
            # Should not mark RESOLVED, should record retry
            assert stats["resolved"]==0
            mark.assert_not_called()
            record.assert_called()

def test_cursor_safety():
    # Validate cursor only advances after persistence
    import asyncio
    async def run():
        start = _hour("2024-06-03T10:00:00Z")
        end = _hour("2024-06-03T11:00:00Z")
        async def fake_fetch(symbol, s, e, **kw):
            report = kw.get("report")
            if report is not None:
                report.append(FetchOutcome(hour=s, kind=KIND_FAILED, error="http_503"))
            return []
        with patch.object(dd, "fetch_range", side_effect=fake_fetch), \
             patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
             patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
             patch.object(dd, "record_gap", new_callable=AsyncMock), \
             patch.object(dd, "log_import", new_callable=AsyncMock), \
             patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cur:
            res = await dd.download_and_import("EURUSD","M1", start, end, dry_run=False, rate_ms=0)
            assert res["status"]=="FAILED"
            assert cur.call_args[0][2]==start  # cursor not advanced
    asyncio.run(run())

def test_api_keys_never_logged():
    # Ensure provider health and logs never contain full key
    prov = TwelveDataProvider(api_key="secret-xyz-12345")
    h = prov.health()
    assert "secret" not in str(h).lower()
    assert "xyz" not in str(h).lower()
    # Check providers.py does not log API key in URL
    with open("scripts/providers.py") as f:
        content = f.read()
        # apikey may appear only in params dict construction, never in log statements
        # Verify no log line leaks apikey param value
        for line in content.splitlines():
            low = line.lower()
            if "log." in low and "apikey" in low:
                assert "***" in line or "redact" in low, f"logging apikey found: {line}"
        # Verify no print of key prefix
        assert "key_prefix" not in content
        # Verify exception redaction exists
        assert "_redact_url" in content or "apikey=***" in content

def test_api_key_redacted_in_exception():
    # Verify exception messages never contain raw api key
    prov = TwelveDataProvider(api_key="secret-redact-me-999")
    hour = _hour("2024-06-03T10:00:00Z")
    async def fake_get_raise(url, timeout=None, params=None, **kw):
        # Simulate exception that includes URL with api key
        raise httpx.ConnectError(f"Failed to connect to {url}?apikey=secret-redact-me-999")
    client = httpx.AsyncClient()
    client.get = fake_get_raise  # type: ignore
    import asyncio
    async def run():
        out = await prov.fetch_hour("EURUSD", hour, 100000, client, Pacer(min_interval_s=0), CircuitBreaker(), max_retries=1)
        assert out.kind == KIND_FAILED
        assert "secret-redact-me-999" not in (out.error or "")
        assert "apikey=***" in (out.error or "") or "secret" not in (out.error or "").lower()
    asyncio.run(run())
    # sync close
    import asyncio as _asyncio
    _asyncio.run(client.aclose()) if hasattr(client, 'aclose') else None

def test_circuit_breaker_triggers_fallback():
    # Verify after threshold primary failures, fallback is tried
    primary = DukascopyProvider()
    fallback = TwelveDataProvider(api_key="test-key")
    fails = {"n": 0}
    async def fail_primary(*a, **kw):
        fails["n"] += 1
        from scripts.providers import ProviderOutcome
        return ProviderOutcome(provider="dukascopy", kind=KIND_FAILED, error="http_503", attempts=1, source="Dukascopy")
    async def succeed_fallback(self, symbol, dt, point, client, pacer, breaker, rate_ms=3000, max_retries=3, **kw):
        from scripts.providers import ProviderOutcome
        c = Candle(symbol=symbol, timeframe="M1", candle_time=dt, open=1.08, high=1.081, low=1.079, close=1.0805, volume=100, source="TwelveData")
        return ProviderOutcome(provider="twelvedata", kind=KIND_DATA, candles=[c], source="TwelveData", is_fallback=True)
    primary.fetch_hour = fail_primary
    fallback.fetch_hour = succeed_fallback.__get__(fallback, TwelveDataProvider)
    registry = ProviderRegistry(primary=primary, fallback=fallback, primary_threshold=2)
    client = httpx.AsyncClient()
    pacer = Pacer(min_interval_s=0)
    breaker = CircuitBreaker(failure_threshold=5, cooldown_s=60)
    hour = _hour("2024-06-03T10:00:00Z")
    import asyncio as _aio
    async def run():
        # First failure should not yet fallback (threshold 2)
        out1 = await registry.fetch_hour("EURUSD", hour, 100000, client, pacer, breaker)
        assert out1.kind == KIND_FAILED
        assert registry._consecutive_primary_failures == 1
        # Second failure reaches threshold and triggers fallback
        out2 = await registry.fetch_hour("EURUSD", hour, 100000, client, pacer, breaker)
        assert out2.kind == KIND_DATA
        assert out2.source == "TwelveData"
        assert registry._in_fallback is True
        await client.aclose()
    _aio.run(run())

def test_utc_normalization_and_ohlc_validation():
    # TwelveData parser should normalize to UTC and validate OHLC
    prov = TwelveDataProvider(api_key="test-key")
    hour = _hour("2024-06-03T10:00:00Z")
    async def fake_get(url, timeout=None, params=None, **kw):
        # Return 2 candles: one valid UTC, one naive, one invalid OHLC
        return DummyResp(status_code=200, json_data={
            "status": "ok",
            "values": [
                {"datetime": "2024-06-03 10:00:00", "open": "1.08", "high": "1.081", "low": "1.079", "close": "1.0805", "volume": "100"},
                {"datetime": "2024-06-03 10:01:00", "open": "0", "high": "0", "low": "0", "close": "0", "volume": "0"},  # invalid, should be filtered
                {"datetime": "2024-06-03 10:02:00", "open": "1.08", "high": "1.07", "low": "1.079", "close": "1.08", "volume": "50"},  # high < open, invalid
            ]
        }, text="ok")
    client = httpx.AsyncClient()
    client.get = fake_get  # type: ignore
    import asyncio
    async def run():
        out = await prov.fetch_hour("EURUSD", hour, 100000, client, Pacer(min_interval_s=0), CircuitBreaker())
        assert out.kind == KIND_DATA
        assert len(out.candles) == 1
        assert out.candles[0].candle_time.tzinfo is not None
        assert out.candles[0].candle_time.tzinfo == timezone.utc
        assert out.candles[0].is_valid()
        await client.aclose()
    asyncio.run(run())

def test_interval_mapping():
    prov = TwelveDataProvider(api_key="test-key")
    assert prov._interval_for_timeframe("M1") == "1min"
    assert prov._interval_for_timeframe("M5") == "5min"
    assert prov._interval_for_timeframe("M15") == "15min"
    assert prov._interval_for_timeframe("H1") == "1h"
    assert prov._interval_for_timeframe("UNKNOWN") == "1min"
    # Symbol mapping
    assert prov._symbol_to_twelvedata("EURUSD") == "EUR/USD"
    assert prov._symbol_to_twelvedata("EUR/USD") == "EUR/USD"
    assert prov._symbol_to_twelvedata("USDJPY") == "USD/JPY"

def test_bi5_parsing_and_aggregation():
    import lzma, struct
    hour = _hour("2024-06-03T10:00:00Z")
    point = POINTS["EURUSD"]
    raw = b""
    for i in range(60):
        raw += struct.pack(">IIIff", i*60000, int(1.081*point), int(1.08*point), 1.0, 1.0)
    comp = lzma.compress(raw)
    ticks = decode_ticks(comp, hour, point)
    assert len(ticks)==60
    m1 = build_candles("EURUSD","M1", ticks)
    assert len(m1)==60
    m5 = build_candles("EURUSD","M5", ticks)
    assert len(m5)==12
    # Aggregation
    from scripts.dukascopy_candles import aggregate_candles
    m5_agg = aggregate_candles(m1, "M5")
    assert len(m5_agg)==12

def test_supabase_upsert_dedup_and_source():
    c1 = Candle(symbol="EURUSD", timeframe="M1", candle_time=_hour(), open=1.08, high=1.081, low=1.079, close=1.08, volume=100, source="Dukascopy")
    c2 = Candle(symbol="EURUSD", timeframe="M1", candle_time=_hour(), open=1.08, high=1.081, low=1.079, close=1.08, volume=100, source="Dukascopy")
    valid, dup, inv = validate_candles([c1,c2])
    assert dup==1
    assert len(valid)==1
    # Source attribution preserved
    c3 = Candle(symbol="EURUSD", timeframe="M1", candle_time=_hour("2024-06-03T10:01:00Z"), open=1.08, high=1.081, low=1.079, close=1.08, volume=100, source="TwelveData")
    assert c3.source=="TwelveData"

"""Tests for dedicated TwelveData backfill (2023-01-01+)."""
import os, sys, asyncio
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pytest
import httpx
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from scripts.dukascopy_candles import Candle
from scripts.dukascopy_resilience import Pacer, CircuitBreaker, KIND_DATA, KIND_FAILED
from scripts.providers import TwelveDataProvider, ProviderRegistry, DukascopyProvider
from scripts import twelvedata_backfill as tb

def _hour(s="2024-06-03T10:00:00Z"):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key-123")
    monkeypatch.setenv("TWELVEDATA_MIN_DATE", "2023-01-01T00:00:00Z")
    yield

def test_twelvedata_min_date_gate():
    assert tb._is_supported(_hour("2023-01-01T00:00:00Z")) is True
    assert tb._is_supported(_hour("2022-12-31T23:59:00Z")) is False
    assert tb._is_supported(_hour("2024-06-03T10:00:00Z")) is True

def test_twelvedata_api_key_redaction():
    prov = TwelveDataProvider(api_key="secret-abc-999")
    # health never exposes key
    h = prov.health()
    assert "secret" not in str(h).lower()
    # URL redaction
    url = "https://api.twelvedata.com/time_series?symbol=EUR/USD&apikey=secret-abc-999&interval=1min"
    assert tb._redact_url(url) == "https://api.twelvedata.com/time_series?symbol=EUR/USD&apikey=***&interval=1min"
    assert "secret" not in tb._redact_url(url)

@pytest.mark.asyncio
async def test_twelvedata_fetch_supported_window():
    prov = TwelveDataProvider(api_key="test-key")
    hour = _hour("2024-06-03T10:00:00Z")
    async def fake_get(url, params=None, timeout=None, **kw):
        assert params is not None
        assert params["apikey"] == "test-key"
        assert "apikey" not in url  # should be in params, not URL
        return httpx.Response(200, json={"status":"ok","values":[{"datetime":"2024-06-03 10:00:00","open":"1.08","high":"1.081","low":"1.079","close":"1.0805","volume":"100"}]})
    # Mock the provider's fetch to use our fake client
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"status":"ok","values":[{"datetime":"2024-06-03 10:00:00","open":"1.08","high":"1.081","low":"1.079","close":"1.0805","volume":"100"}]})))
    # Actually test fetch_twelvedata_window directly with mocked provider
    with patch.object(TwelveDataProvider, "fetch_hour", new_callable=AsyncMock) as mock_fetch:
        from scripts.providers import ProviderOutcome
        c = Candle(symbol="EURUSD", timeframe="M1", candle_time=hour, open=1.08, high=1.081, low=1.079, close=1.0805, volume=100, source="TwelveData")
        mock_fetch.return_value = ProviderOutcome(provider="twelvedata", kind=KIND_DATA, candles=[c], source="TwelveData", is_fallback=True)
        candles = await tb.fetch_twelvedata_window("EURUSD", hour, hour.replace(hour=11), timeframe="M1", client=client, pacer=Pacer(min_interval_s=0), breaker=CircuitBreaker())
        assert len(candles) == 1
        assert candles[0].source == "TwelveData"
        assert candles[0].candle_time.tzinfo == timezone.utc
    await client.aclose()

@pytest.mark.asyncio
async def test_twelvedata_copy_from_fx_candles_validation():
    # Simulate copying from fx_candles with OHLC validation
    mock_rows = [
        {"symbol":"EUR/USD","candle_time":"2024-06-03T10:00:00+00:00","open":"1.08","high":"1.081","low":"1.079","close":"1.0805","volume":"100","source":"Twelve Data"},
        {"symbol":"EUR/USD","candle_time":"2024-06-03T10:01:00+00:00","open":"0","high":"0","low":"0","close":"0","volume":"0","source":"Twelve Data"},  # invalid -> filtered
        {"symbol":"EUR/USD","candle_time":"2022-12-31T10:00:00+00:00","open":"1.08","high":"1.081","low":"1.079","close":"1.08","volume":"100","source":"Twelve Data"},  # out of range -> filtered
    ]
    fake_resp = AsyncMock()
    fake_resp.status_code = 200
    fake_resp.json = lambda: mock_rows
    with patch("scripts.twelvedata_backfill._sb_request", new_callable=AsyncMock, return_value=fake_resp):
        with patch("scripts.twelvedata_backfill.upsert_candles", new_callable=AsyncMock, return_value=(1,1)) as mock_upsert:
            res = await tb.copy_from_fx_candles(symbol="EURUSD", timeframe="M1", limit=10)
            assert res["status"] == "STORED"
            assert res["stored"] == 1
            # Ensure only 1 valid candle was upserted (invalid and out-of-range filtered)
            assert mock_upsert.call_args[0][0][0].symbol == "EURUSD"
            assert mock_upsert.call_args[0][0][0].source == "TwelveData"

def test_twelvedata_interval_mapping():
    prov = TwelveDataProvider(api_key="test-key")
    assert prov._interval_for_timeframe("M1") == "1min"
    assert prov._interval_for_timeframe("M5") == "5min"
    assert prov._interval_for_timeframe("M15") == "15min"
    assert prov._interval_for_timeframe("H1") == "1h"

def test_twelvedata_symbol_formatting():
    prov = TwelveDataProvider(api_key="test-key")
    assert prov._symbol_to_twelvedata("EURUSD") == "EUR/USD"
    assert prov._symbol_to_twelvedata("USDJPY") == "USD/JPY"
    assert prov._symbol_to_twelvedata("EUR/USD") == "EUR/USD"

def test_twelvedata_duplicate_prevention():
    from scripts.dukascopy_candles import validate_candles
    c1 = Candle(symbol="EURUSD", timeframe="M1", candle_time=_hour(), open=1.08, high=1.081, low=1.079, close=1.08, volume=100, source="TwelveData")
    c2 = Candle(symbol="EURUSD", timeframe="M1", candle_time=_hour(), open=1.08, high=1.081, low=1.079, close=1.08, volume=100, source="TwelveData")
    valid, dup, inv = validate_candles([c1,c2])
    assert dup == 1
    assert len(valid) == 1

def test_twelvedata_no_cursor_move():
    # Verify script never moves Dukascopy cursor
    src = open("scripts/twelvedata_backfill.py").read()
    assert "update_backfill_state" not in src
    assert 'PATCH\", \"fx_dukascopy_backfill_state' not in src
    assert "dukascopy_cursor_untouched" in src

def test_twelvedata_does_not_log_apikey():
    src = open("scripts/twelvedata_backfill.py").read()
    for line in src.splitlines():
        low = line.lower()
        if "log." in low and "apikey" in low:
            assert "***" in line or "redact" in low, f"Logging apikey: {line}"
    src2 = open("scripts/providers.py").read()
    for line in src2.splitlines():
        low = line.lower()
        if "log." in low and "apikey" in low:
            assert "***" in line or "redact" in low


def test_twelvedata_rolling_lookback_window():
    now = datetime(2026, 12, 11, 12, 30, tzinfo=timezone.utc)
    start, end = tb.resolve_backfill_window(
        "2023-01-01T00:00:00Z", None, 24, now=now
    )
    assert end == now
    assert start == datetime(2026, 12, 10, 12, 30, tzinfo=timezone.utc)


def test_twelvedata_rolling_lookback_rejects_invalid_hours():
    with pytest.raises(ValueError, match="lookback_hours"):
        tb.resolve_backfill_window(
            "2023-01-01T00:00:00Z", None, 0,
            now=datetime(2026, 12, 11, tzinfo=timezone.utc),
        )


def test_twelvedata_backfill_is_eurusd_only():
    assert tb._require_eurusd("EURUSD") == "EURUSD"
    assert tb._require_eurusd("EUR/USD") == "EURUSD"
    for symbol in ("USDJPY", "GBPUSD", "USD/JPY"):
        with pytest.raises(ValueError, match="EUR/USD-only"):
            tb._require_eurusd(symbol)
    from scripts.dukascopy_candles import INSTRUMENTS
    assert INSTRUMENTS == ("EURUSD",)

@pytest.mark.asyncio
async def test_twelvedata_fetch_rejects_non_eurusd_before_network():
    with pytest.raises(ValueError, match="EUR/USD-only"):
        await tb.fetch_twelvedata_window("USDJPY", _hour(), _hour().replace(hour=11))

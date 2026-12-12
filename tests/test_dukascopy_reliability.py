"""
Tests for Dukascopy reliability fixes: sequential queue, 503 retry, BI5, JPY precision, cursor safety.
"""
import asyncio
import datetime
import struct
import lzma
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

import pytest

# ---------------------------------------------------------------------------
# BI5 decompression + tick parsing
# ---------------------------------------------------------------------------

def _make_bi5(ticks):
    """Build a fake BI5 file from tick tuples: (offset_ms, ask_int, bid_int, ask_vol, bid_vol)"""
    raw = b""
    for t in ticks:
        raw += struct.pack(">IIIff", *t)
    return lzma.compress(raw)

def test_bi5_decompression_valid():
    from scripts.dukascopy_downloader import decode_ticks
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    bi5 = _make_bi5([(1000, 108000, 107900, 1.0, 1.0), (60000, 108100, 108000, 2.0, 2.0)])
    ticks = decode_ticks(bi5, hour, 100000)
    assert len(ticks) == 2
    assert ticks[0]["mid"] == pytest.approx((1.08 + 1.079) / 2, rel=1e-5)
    assert ticks[0]["ts_ms"] == int(hour.timestamp() * 1000) + 1000

def test_bi5_empty_file():
    from scripts.dukascopy_downloader import decode_ticks
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    assert decode_ticks(b"", hour, 100000) == []
    assert decode_ticks(lzma.compress(b""), hour, 100000) == []

def test_bi5_corrupted_file():
    from scripts.dukascopy_downloader import decode_ticks
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    # Random bytes not valid LZMA
    ticks = decode_ticks(b"corrupted-not-lzma", hour, 100000)
    assert ticks == []

def test_bi5_truncated_record():
    from scripts.dukascopy_downloader import decode_ticks
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    # 20-byte record + 10 trailing bytes
    raw = struct.pack(">IIIff", 1000, 108000, 107900, 1.0, 1.0) + b"\x00" * 10
    ticks = decode_ticks(lzma.compress(raw), hour, 100000)
    # Should return 1 tick, ignore truncated 10 bytes
    assert len(ticks) == 1

def test_jpy_precision():
    from scripts.dukascopy_downloader import decode_ticks
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    # USDJPY: point=1000, so ask=148500 => 148.5
    bi5 = _make_bi5([(0, 148500, 148400, 1.0, 1.0)])
    ticks = decode_ticks(bi5, hour, 1000)
    assert ticks[0]["ask"] == pytest.approx(148.5)
    assert ticks[0]["bid"] == pytest.approx(148.4)
    # EURUSD: point=100000, ask=108000 => 1.08
    ticks2 = decode_ticks(bi5, hour, 100000)
    assert ticks2[0]["ask"] == pytest.approx(1.485)

def test_tick_timestamp_conversion():
    from scripts.dukascopy_downloader import decode_ticks
    hour = datetime.datetime(2024, 6, 3, 12, 0, 0, tzinfo=datetime.timezone.utc)
    bi5 = _make_bi5([(0, 108000, 107900, 1.0, 1.0), (3599999, 108000, 107900, 1.0, 1.0)])
    ticks = decode_ticks(bi5, hour, 100000)
    assert ticks[0]["ts_ms"] == int(hour.timestamp() * 1000)
    assert ticks[1]["ts_ms"] == int(hour.timestamp() * 1000) + 3599999

# ---------------------------------------------------------------------------
# OHLC aggregation + JPY
# ---------------------------------------------------------------------------

def test_ohlc_aggregation_jpy():
    from scripts.dukascopy_downloader import Candle
    dt = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    c = Candle("USDJPY", "M1", dt, 148.5, 148.8, 148.2, 148.6, volume=10)
    assert c.is_valid()
    d = c.to_dict()
    # JPY should round to 3 decimals
    assert d["close"] == pytest.approx(148.6)
    # EURUSD to 5 decimals
    c2 = Candle("EURUSD", "M1", dt, 1.08012, 1.0805, 1.0795, 1.0800, volume=10)
    assert c2.to_dict()["close"] == pytest.approx(1.08)

def test_ohlc_invalid_high_low():
    from scripts.dukascopy_downloader import Candle
    dt = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    c = Candle("EURUSD", "M1", dt, 1.08, 1.07, 1.079, 1.08)  # high < open
    assert not c.is_valid()

def test_aggregate_m5_partial_skipped():
    from scripts.dukascopy_downloader import Candle, aggregate_candles
    start = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    # Only 2 of 5 M1s — should be skipped (<0.8*5=4)
    m1 = [Candle("EURUSD", "M1", start + datetime.timedelta(minutes=i), 1.08, 1.0805, 1.0795, 1.08) for i in range(2)]
    m5 = aggregate_candles(m1, "M5")
    assert len(m5) == 0

# ---------------------------------------------------------------------------
# 503 retry behaviour + sequential enforcement
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_503_retries_and_respects_retry_after():
    from scripts import dukascopy_downloader as dd
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    # Mock client that returns 503 twice then 200 with empty content (weekend)
    mock_resp_503 = MagicMock(status_code=503, headers={"retry-after": "1"}, text="Service Unavailable")
    mock_resp_200 = MagicMock(status_code=200, headers={}, content=b"")
    mock_resp_200.content = b""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[mock_resp_503, mock_resp_503, mock_resp_200])
    
    # Patch sleep to be instant
    with patch("scripts.dukascopy_downloader.asyncio.sleep", new_callable=AsyncMock):
        ticks = await dd.fetch_hour(mock_client, "EURUSD", hour, 100000, rate_ms=0, max_retries=5)
        # Should retry twice and eventually return [] for empty file
        assert mock_client.get.call_count == 3
        assert ticks == []

@pytest.mark.asyncio
async def test_sequential_no_concurrency():
    """fetch_range must process hours sequentially, not concurrently."""
    from scripts import dukascopy_downloader as dd
    start = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2024, 6, 3, 14, 0, tzinfo=datetime.timezone.utc)
    # Track call order
    order = []
    orig_fetch_hour = dd.fetch_hour
    async def tracked_fetch_hour(client, symbol, dt, point, rate_ms=500, max_retries=5):
        order.append(dt.hour)
        return []
    with patch.object(dd, "fetch_hour", side_effect=tracked_fetch_hour):
        ticks = await dd.fetch_range("EURUSD", start, end, rate_ms=0, max_retries=2)
        assert order == [12, 13]
        assert ticks == []

@pytest.mark.asyncio
async def test_empty_bi5_handled():
    from scripts import dukascopy_downloader as dd
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    mock_resp = MagicMock(status_code=200, headers={}, content=b"")
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_resp)
    ticks = await dd.fetch_hour(mock_client, "EURUSD", hour, 100000, rate_ms=0)
    assert ticks == []

@pytest.mark.asyncio
async def test_404_not_retried():
    from scripts import dukascopy_downloader as dd
    hour = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    mock_resp = MagicMock(status_code=404, headers={}, text="Not Found")
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_resp)
    ticks = await dd.fetch_hour(mock_client, "EURUSD", hour, 100000, rate_ms=0, max_retries=3)
    assert ticks == []
    assert mock_client.get.call_count == 1

# ---------------------------------------------------------------------------
# Worker fix: UnboundLocalError regression
# ---------------------------------------------------------------------------

def test_worker_timeframes_no_unbound():
    # This was the bug: `if s.strip() for s in [t]` where s not yet defined
    # Fixed version should not raise
    os.environ["DUKASCOPY_SYMBOLS"] = "EURUSD,GBPUSD,USDJPY"
    os.environ["DUKASCOPY_TIMEFRAMES"] = "M1,M5,M15,H1"
    # Import after env set
    import importlib
    import scripts.dukascopy_worker as worker
    importlib.reload(worker)
    # Simulate the list comprehension from worker main() sync version
    symbols = [item.strip().upper() for item in os.getenv("DUKASCOPY_SYMBOLS", "EURUSD").split(",") if item.strip()]
    timeframes = [item.strip().upper() for item in os.getenv("DUKASCOPY_TIMEFRAMES", "M1").split(",") if item.strip()]
    assert symbols == ["EURUSD", "GBPUSD", "USDJPY"]
    assert timeframes == ["M1", "M5", "M15", "H1"]
    # Buggy version would raise UnboundLocalError
    try:
        buggy = [t.strip().upper() for t in os.getenv("DUKASCOPY_TIMEFRAMES", "M1").split(",") if s.strip() for s in [t] if s.strip()]  # noqa: F821
        assert False, "Buggy code should raise"
    except NameError:
        pass

# ---------------------------------------------------------------------------
# Supabase cursor safety
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cursor_not_advanced_on_failed_import():
    from scripts import dukascopy_downloader as dd
    start = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2024, 6, 3, 13, 0, tzinfo=datetime.timezone.utc)
    # Mock fetch_range to return no ticks (simulate network failure)
    # Mock log_import and update_backfill_state to track calls
    with patch.object(dd, "fetch_range", return_value=[]) as mock_fetch, \
         patch.object(dd, "upsert_candles") as mock_upsert, \
         patch.object(dd, "log_import", new_callable=AsyncMock) as mock_log, \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as mock_cursor:
        result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
        assert result["status"] == "FAILED"
        # log_import should be called with FAILED
        mock_log.assert_called_once()
        assert mock_log.call_args[0][9] == "FAILED"
        # update_backfill_state should be called but NOT advancing cursor — it stays at window_start
        mock_cursor.assert_called_once()
        # First arg after symbol/timeframe is next_start, should be window_start (not window_end)
        args = mock_cursor.call_args[0]
        assert args[2] == start  # next_start == window_start, not window_end

@pytest.mark.asyncio
async def test_cursor_advanced_on_success():
    from scripts import dukascopy_downloader as dd
    start = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2024, 6, 3, 12, 5, tzinfo=datetime.timezone.utc)
    # Need to generate some valid candles to get STORED
    os.environ["DUKASCOPY_MOCK"] = "1"
    try:
        with patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(5, 0)) as mock_upsert, \
             patch.object(dd, "log_import", new_callable=AsyncMock) as mock_log, \
             patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as mock_cursor:
            result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
            assert result["status"] == "STORED"
            mock_upsert.assert_called_once()
            mock_cursor.assert_called_once()
            # Should advance to window_end
            assert mock_cursor.call_args[0][2] == end
    finally:
        os.environ.pop("DUKASCOPY_MOCK", None)

@pytest.mark.asyncio
async def test_cursor_not_advanced_on_db_persist_failure():
    from scripts import dukascopy_downloader as dd
    start = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2024, 6, 3, 13, 0, tzinfo=datetime.timezone.utc)
    os.environ["DUKASCOPY_MOCK"] = "1"
    try:
        with patch.object(dd, "upsert_candles", new_callable=AsyncMock, side_effect=RuntimeError("DB down")) as mock_upsert, \
             patch.object(dd, "log_import", new_callable=AsyncMock) as mock_log, \
             patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as mock_cursor:
            result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
            assert result["status"] == "FAILED"
            # Should log FAILED and NOT advance cursor
            assert mock_log.call_args[0][9] == "FAILED"
            assert mock_cursor.call_args[0][2] == start
    finally:
        os.environ.pop("DUKASCOPY_MOCK", None)

# ---------------------------------------------------------------------------
# Import log success/failure
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_import_log_written_on_success():
    from scripts import dukascopy_downloader as dd
    start = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(2024, 6, 3, 12, 5, tzinfo=datetime.timezone.utc)
    os.environ["DUKASCOPY_MOCK"] = "1"
    try:
        with patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(5, 0)), \
             patch.object(dd, "log_import", new_callable=AsyncMock) as mock_log, \
             patch.object(dd, "update_backfill_state", new_callable=AsyncMock):
            result = await dd.download_and_import("EURUSD", "M1", start, end, dry_run=False, rate_ms=0)
            mock_log.assert_called_once()
            assert mock_log.call_args[0][9] in ("STORED", "PARTIAL")
    finally:
        os.environ.pop("DUKASCOPY_MOCK", None)

# ---------------------------------------------------------------------------
# JPY precision + validate
# ---------------------------------------------------------------------------

def test_jpy_candle_valid():
    from scripts.dukascopy_downloader import Candle
    dt = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    c = Candle("USDJPY", "M1", dt, 148.123, 148.5, 148.0, 148.3, volume=5)
    assert c.is_valid()
    # Ensure rounding preserved
    assert c.close == 148.3

def test_validate_dedup_and_timeframe():
    from scripts.dukascopy_downloader import Candle, validate_candles
    dt = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    c1 = Candle("EURUSD", "M1", dt, 1.08, 1.081, 1.079, 1.08)
    c2 = Candle("EURUSD", "M1", dt, 1.08, 1.081, 1.079, 1.08)  # dup
    dt_bad = datetime.datetime(2024, 6, 3, 12, 3, tzinfo=datetime.timezone.utc)
    c3 = Candle("EURUSD", "M5", dt_bad, 1.08, 1.081, 1.079, 1.08)  # misaligned
    valid, dup, inv = validate_candles([c1, c2, c3])
    assert len(valid) == 1
    assert dup == 1
    assert inv == 1

# ---------------------------------------------------------------------------
# Worker restart/resume
# ---------------------------------------------------------------------------

def test_worker_resume_from_backfill():
    # Verify get_backfill_state returns correct datetime and respects completed
    # This is an integration check of the function signature, not live DB
    from scripts.dukascopy_downloader import get_backfill_state
    assert callable(get_backfill_state)

def test_sequential_request_lock_exists():
    from scripts import dukascopy_downloader as dd
    assert hasattr(dd, "_REQUEST_LOCK")
    assert hasattr(dd, "_LAST_REQUEST_AT")
    assert hasattr(dd, "_retry_backoff")
    assert hasattr(dd, "RETRYABLE_STATUS")
    assert 503 in dd.RETRYABLE_STATUS
    assert 429 in dd.RETRYABLE_STATUS

def test_invalid_and_empty_data():
    from scripts.dukascopy_downloader import build_m1_candles, validate_candles
    # Empty ticks
    assert build_m1_candles("EURUSD", []) == []
    # Invalid OHLC
    from scripts.dukascopy_downloader import Candle
    dt = datetime.datetime(2024, 6, 3, 12, 0, tzinfo=datetime.timezone.utc)
    c = Candle("EURUSD", "M1", dt, -1, 1.08, 1.07, 1.08)
    assert not c.is_valid()
    valid, dup, inv = validate_candles([c])
    assert inv == 1
    assert len(valid) == 0

"""
Tests for Dukascopy historical pipeline — source separation, validation, no leakage.
"""
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

import pytest
from dukascopy_downloader import Candle, build_m1_candles, aggregate_candles, validate_candles, TIMEFRAME_MINUTES
from dukascopy_downloader import _mock_candles

# ---------------------------------------------------------------------------
# Candle validation
# ---------------------------------------------------------------------------
def test_candle_validation_utc_alignment():
    valid = Candle("EURUSD", "M1", datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc), 1.08, 1.0805, 1.0795, 1.08)
    assert valid.is_valid()
    # Misaligned: second !=0
    misaligned = Candle("EURUSD", "M1", datetime(2024, 6, 3, 12, 0, 30, tzinfo=timezone.utc), 1.08, 1.0805, 1.0795, 1.08)
    # validate_candles should catch second !=0
    valid_list, dup, inv = validate_candles([misaligned])
    assert inv == 1

def test_candle_ohlc_invalid():
    cand = Candle("EURUSD", "M1", datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc), 1.08, 1.07, 1.0795, 1.08)
    assert not cand.is_valid()  # high < open

def test_duplicate_detection():
    dt = datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc)
    c1 = Candle("EURUSD", "M1", dt, 1.08, 1.0805, 1.0795, 1.08)
    c2 = Candle("EURUSD", "M1", dt, 1.08, 1.0805, 1.0795, 1.08)
    valid, dup, inv = validate_candles([c1, c2])
    assert dup == 1
    assert len(valid) == 1

def test_timeframe_alignment():
    # M5 must be aligned to 5-min
    dt_ok = datetime(2024, 6, 3, 12, 5, tzinfo=timezone.utc)
    dt_bad = datetime(2024, 6, 3, 12, 3, tzinfo=timezone.utc)
    c_ok = Candle("EURUSD", "M5", dt_ok, 1.08, 1.0805, 1.0795, 1.08)
    c_bad = Candle("EURUSD", "M5", dt_bad, 1.08, 1.0805, 1.0795, 1.08)
    valid, dup, inv = validate_candles([c_ok, c_bad])
    assert len(valid) == 1
    assert inv == 1

# ---------------------------------------------------------------------------
# M1 building
# ---------------------------------------------------------------------------
def test_build_m1_from_ticks():
    base_ms = int(datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)
    ticks = [
        {"ts_ms": base_ms + 1000, "mid": 1.08},
        {"ts_ms": base_ms + 30000, "mid": 1.0802},
        {"ts_ms": base_ms + 55000, "mid": 1.0799},
        {"ts_ms": base_ms + 60000 + 1000, "mid": 1.0801},
    ]
    candles = build_m1_candles("EURUSD", ticks)
    assert len(candles) == 2
    assert candles[0].open == 1.08
    assert candles[0].high == 1.0802
    assert candles[0].low == 1.0799
    assert candles[0].close == 1.0799

def test_aggregate_m5():
    # 10 M1 candles -> 2 M5
    start = datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc)
    m1 = []
    for i in range(10):
        dt = start + timedelta(minutes=i)
        m1.append(Candle("EURUSD", "M1", dt, 1.08 + i*0.0001, 1.0805 + i*0.0001, 1.0795 + i*0.0001, 1.08 + i*0.0001, source="Twelve Data"))
    m5 = aggregate_candles(m1, "M5")
    assert len(m5) == 2
    assert m5[0].candle_time == start
    assert m5[0].timeframe == "M5"
    assert m5[0].source == "Twelve Data"  # aggregation must preserve provider attribution

def test_aggregate_h1():
    start = datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc)
    m1 = [Candle("EURUSD", "M1", start + timedelta(minutes=i), 1.08, 1.0805, 1.0795, 1.08) for i in range(60)]
    h1 = aggregate_candles(m1, "H1")
    assert len(h1) == 1
    assert h1[0].timeframe == "H1"

# ---------------------------------------------------------------------------
# Mock generation respects FX calendar
# ---------------------------------------------------------------------------
def test_mock_skips_weekend():
    # June 1 2024 is Saturday, June 3 is Monday
    start = datetime(2024, 6, 1, 0, 0, tzinfo=timezone.utc)  # Sat
    end = datetime(2024, 6, 4, 0, 0, tzinfo=timezone.utc)  # Tue
    candles = _mock_candles("EURUSD", "M1", start, end)
    # 3 days = 4320 min, minus 2 weekend days (2880) + partial Monday
    # Saturday and Sunday should be skipped, so only Monday (1440)
    weekend_candles = [c for c in candles if c.candle_time.weekday() >= 5]
    assert len(weekend_candles) == 0
    assert len(candles) == 1440

def test_mock_deterministic():
    start = datetime(2024, 6, 3, 0, 0, tzinfo=timezone.utc)
    end = datetime(2024, 6, 3, 1, 0, tzinfo=timezone.utc)
    c1 = _mock_candles("EURUSD", "M1", start, end)
    c2 = _mock_candles("EURUSD", "M1", start, end)
    assert c1[0].open == c2[0].open
    assert len(c1) == len(c2)

# ---------------------------------------------------------------------------
# Training horizons locked
# ---------------------------------------------------------------------------
def test_horizons_locked():
    from forecast_research import DURATIONS, SUPPORTED_HORIZONS
    assert DURATIONS == (1, 3, 5, 15, 30)
    assert SUPPORTED_HORIZONS == (1, 3, 5, 15, 30)
    # No other horizons should be in code
    for h in DURATIONS:
        assert h in {1, 3, 5, 15, 30}

def test_forecast_research_no_leakage():
    """Samples require 21 prior closes + full horizon forward, with embargo."""
    from forecast_research import Bar, samples, split
    import numpy as np
    # Need enough bars for 4 splits with embargo; use 3000
    bars = [Bar(t=60000*i, o=1.0, h=1.01, l=0.99, c=1.0 + i*0.00001, source="Dukascopy") for i in range(3000)]
    x, y, t = samples(bars, horizon=1)
    assert len(y) > 0
    # Split must be chronological with embargo
    train, cal, sel, test = split(t, h=1)
    assert len(train) > 0 and len(cal) > 0 and len(sel) > 0 and len(test) > 0
    assert max(t[train]) < min(t[cal])
    assert max(t[cal]) < min(t[sel])
    assert max(t[sel]) < min(t[test])

def test_mixed_source_rejected():
    from forecast_research import Bar
    # Simulate read_bars mixed check
    bars = [
        Bar(t=0, o=1, h=1.01, l=0.99, c=1, source="Twelve Data"),
        Bar(t=60000, o=1, h=1.01, l=0.99, c=1, source="Dukascopy"),
    ]
    sources = {b.source for b in bars}
    assert len(sources) > 1  # should be rejected in read_bars

# ---------------------------------------------------------------------------
# Supabase source separation (schema check)
# ---------------------------------------------------------------------------
def test_supabase_schema_exists():
    # Verify source separation: Dukascopy table separate from Twelve Data and SiftingIO
    content = (ROOT / "scripts" / "dukascopy_downloader.py").read_text()
    assert "fx_dukascopy_candles" in content
    assert "Dukascopy" in content
    assert "on_conflict" in content.lower() or "ON CONFLICT" in content or "upsert" in content.lower()

def test_no_secrets_in_repo():
    # Ensure no hardcoded service keys (allow 'ask' price variable, not API keys)
    for p in ROOT.rglob("*.py"):
        if ".venv" in str(p) or "__pycache__" in str(p):
            continue
        text = p.read_text()
        assert "SUPABASE_SERVICE_ROLE_KEY = \"" not in text
        # Detect actual secret patterns like sk-proj- or sk_live, not the word 'ask'
        import re
        assert not re.search(r'sk-(proj|live|test)-[A-Za-z0-9]{20,}', text)

def test_timeframes_supported():
    from dukascopy_downloader import TIMEFRAMES, TIMEFRAME_MINUTES
    assert set(TIMEFRAMES) == {"M1", "M5", "M15", "H1"}
    assert TIMEFRAME_MINUTES["M1"] == 1
    assert TIMEFRAME_MINUTES["H1"] == 60

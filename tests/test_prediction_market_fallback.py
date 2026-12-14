import pytest

from backend import supabase_app


@pytest.mark.asyncio
async def test_candles_falls_back_to_compact_m1_ingestion_table(monkeypatch):
    calls = []

    async def fake_db_get(table, params):
        calls.append((table, params))
        if table == "fx_candles":
            return []
        if table in ("vektor_private_tick_bars", "vektor_private_siftingio_history_bars"):
            return []
        if table == "fx_dukascopy_candles":
            return [
                {
                    "symbol": "EURUSD",
                    "candle_time": "2026-12-11T09:01:00+00:00",
                    "open": 1.27,
                    "high": 1.271,
                    "low": 1.269,
                    "close": 1.2705,
                    "volume": 10,
                    "source": "TwelveData",
                },
                {
                    "symbol": "EURUSD",
                    "candle_time": "2026-12-11T09:00:00+00:00",
                    "open": 1.269,
                    "high": 1.271,
                    "low": 1.268,
                    "close": 1.27,
                    "volume": 12,
                    "source": "TwelveData",
                },
            ]
        raise AssertionError(f"Unexpected table: {table}")

    monkeypatch.setattr(supabase_app, "db_get", fake_db_get)
    rows = await supabase_app.candles("EUR/USD", 20)

    assert [row["candle_time"] for row in rows] == [
        "2026-12-11T09:00:00+00:00",
        "2026-12-11T09:01:00+00:00",
    ]
    assert rows[-1]["source"] == "TwelveData"
    assert calls[0][0] == "fx_candles"
    assert calls[1][0] == "fx_dukascopy_candles"
    assert calls[1][1]["symbol"] == "eq.EURUSD"
    assert calls[1][1]["timeframe"] == "eq.M1"


@pytest.mark.asyncio
async def test_candles_keeps_canonical_rows_when_sufficient(monkeypatch):
    canonical = [
        {
            "symbol": "EUR/USD",
            "candle_time": f"2026-12-11T09:{i:02d}:00+00:00",
            "open": 1.1,
            "high": 1.101,
            "low": 1.099,
            "close": 1.1,
            "volume": 1,
            "source": "Twelve Data",
        }
        for i in range(25)
    ]
    calls = []

    async def fake_db_get(table, params):
        calls.append(table)
        if table == "fx_candles":
            return canonical
        if table == "vektor_private_tick_bars":
            return []
        return []

    monkeypatch.setattr(supabase_app, "db_get", fake_db_get)
    rows = await supabase_app.candles("EUR/USD", 20)

    assert len(rows) == 25
    assert calls == ["fx_candles", "fx_dukascopy_candles", "vektor_private_tick_bars", "vektor_private_siftingio_history_bars"]


@pytest.mark.asyncio
async def test_candles_rejects_unsupported_pair():
    with pytest.raises(supabase_app.HTTPException) as exc:
        await supabase_app.candles("AUD/CHF", 20)
    assert exc.value.status_code == 422



@pytest.mark.asyncio
async def test_candles_prefers_newer_live_tick_bars(monkeypatch):
    import pandas as pd
    calls = []

    async def fake_db_get(table, params):
        calls.append(table)
        if table == "fx_dukascopy_candles":
            return []
        if table == "fx_candles":
            return [{
                "symbol": "EUR/USD", "candle_time": f"2026-12-11T09:{i:02d}:00+00:00",
                "open": 1.1, "high": 1.101, "low": 1.099, "close": 1.1,
                "volume": 1, "source": "Twelve Data"
            } for i in range(25)]
        if table == "vektor_private_tick_bars":
            return [{
                "symbol": "EURUSD", "minute_ms": int(pd.Timestamp(f"2026-12-11T10:{i:02d}:00Z").timestamp() * 1000),
                "o": 1.2, "h": 1.201, "l": 1.199, "c": 1.2005,
                "tick_count": 12, "source": "SiftingIO tick mid"
            } for i in range(25)]
        if table == "vektor_private_siftingio_history_bars":
            return []
        raise AssertionError(table)

    monkeypatch.setattr(supabase_app, "db_get", fake_db_get)
    rows = await supabase_app.candles("EUR/USD", 20)
    # The API limit is a hard cap even when a mocked provider returns more rows.
    assert len(rows) == 20
    assert rows[0]["candle_time"] == "2026-12-11T10:05:00+00:00"
    assert rows[-1]["candle_time"] == "2026-12-11T10:24:00+00:00"
    assert rows[-1]["source"] == "SiftingIO tick mid"
    assert rows[-1]["close"] == 1.2005
    assert "vektor_private_tick_bars" in calls

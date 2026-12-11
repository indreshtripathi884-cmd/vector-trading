import pytest

from backend import supabase_app


@pytest.mark.asyncio
async def test_candles_falls_back_to_compact_m1_ingestion_table(monkeypatch):
    calls = []

    async def fake_db_get(table, params):
        calls.append((table, params))
        if table == "fx_candles":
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
        return canonical if table == "fx_candles" else []

    monkeypatch.setattr(supabase_app, "db_get", fake_db_get)
    rows = await supabase_app.candles("EUR/USD", 20)

    assert len(rows) == 25
    assert calls == ["fx_candles"]


@pytest.mark.asyncio
async def test_candles_rejects_non_eurusd_pair():
    with pytest.raises(supabase_app.HTTPException) as exc:
        await supabase_app.candles("GBP/USD", 20)
    assert exc.value.status_code == 422

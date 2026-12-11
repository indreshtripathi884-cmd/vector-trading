"""Production fixes verification: cursor, retry queue, network reliability."""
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
from scripts.dukascopy_resilience import FetchOutcome, CircuitBreaker, Pacer

UTC = datetime.timezone.utc
def hour(y=2024, mo=6, d=3, h=12):
    return datetime.datetime(y, mo, d, h, 0, tzinfo=UTC)

def ticks_for_hour(start, count=60, step_s=60):
    base = int(start.timestamp()*1000)
    return [{"ts_ms": base + i*step_s*1000, "mid": 1.08} for i in range(count)]

# 1. One fetch per symbol-hour for all four timeframes
@pytest.mark.asyncio
async def test_one_fetch_per_symbol_hour_all_four_timeframes():
    start = hour(2024,6,3,12)
    end = start + datetime.timedelta(hours=4)
    fetch_calls = {"count":0}
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        fetch_calls["count"]+=1
        if report is not None:
            cur=s
            while cur<e:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_DATA, content=b"x"))
                cur+=datetime.timedelta(hours=1)
        # return ticks covering union
        all_ticks=[]
        cur=s
        while cur<e:
            all_ticks.extend(ticks_for_hour(cur,60,60))
            cur+=datetime.timedelta(hours=1)
        return all_ticks
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(240,1)), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock):
        results = await dd.download_and_import_symbol("EURUSD", ["M1","M5","M15","H1"], start, end, dry_run=False, rate_ms=3000)
    assert fetch_calls["count"]==1, "must fetch each hour once, not per timeframe"
    assert len(results)==4
    assert all(r["status"]=="STORED" for r in results)

# 2. All four cursors advance only after their own persistence succeeds
@pytest.mark.asyncio
async def test_all_cursors_advance_only_after_persistence():
    start = hour()
    end = start + datetime.timedelta(hours=2)
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        if report is not None:
            cur=s
            while cur<e:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_DATA, content=b"x"))
                cur+=datetime.timedelta(hours=1)
        return ticks_for_hour(s,120,60)
    # Simulate M1 persistence fails, others succeed
    async def fake_upsert(candles):
        # candles contain timeframe info via first candle
        if candles and candles[0].timeframe=="M1":
            raise RuntimeError("DB down for M1")
        return (len(candles),1)
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", side_effect=fake_upsert), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as mock_cursor, \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock):
        results = await dd.download_and_import_symbol("EURUSD", ["M1","M5","M15","H1"], start, end, dry_run=False, rate_ms=3000)
    by_tf={r["timeframe"]:r for r in results}
    assert by_tf["M1"]["status"]=="FAILED"
    assert by_tf["M1"]["cursor_after"]==start.isoformat()
    assert by_tf["M5"]["status"]=="STORED"
    assert by_tf["M5"]["cursor_after"]==end.isoformat()
    assert by_tf["H1"]["cursor_after"]==end.isoformat()
    # Ensure cursor updates were per-timeframe
    assert mock_cursor.call_count==4
    calls={c.args[1]:c.args[2] for c in mock_cursor.call_args_list} # timeframe -> next_start
    assert calls["M1"]==start
    assert calls["M5"]==end

# 3. Failed hours block only relevant cursor
@pytest.mark.asyncio
async def test_failed_hours_block_only_relevant_cursor():
    start = hour()
    end = start+datetime.timedelta(hours=3)
    # Simulate hour 1 fails, others succeed
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        # report per hour
        report.append(FetchOutcome(hour=start, kind=dr.KIND_DATA, content=b"x"))
        report.append(FetchOutcome(hour=start+datetime.timedelta(hours=1), kind=dr.KIND_FAILED, error="http_503"))
        report.append(FetchOutcome(hour=start+datetime.timedelta(hours=2), kind=dr.KIND_DATA, content=b"x"))
        # ticks for successful hours only
        return ticks_for_hour(start,60,60)+ticks_for_hour(start+datetime.timedelta(hours=2),60,60)
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(120,1)), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as mock_cursor:
        results = await dd.download_and_import_symbol("EURUSD", ["M1","M5"], start, end, dry_run=False, rate_ms=3000)
    for r in results:
        assert r["status"]=="PARTIAL"
        assert r["cursor_after"]==(start+datetime.timedelta(hours=1)).isoformat(), "must block at first failed hour"
    # Check per-TF cursor separately via run_incremental with 2 symbols diverging?
    # Here both TFs share same window, so both blocked at same hour - correct
    # For relevance test, we need per-symbol blocking, covered in next test

# 4. Circuit breaker recovers after cooldown
def test_circuit_breaker_recovers_after_cooldown():
    clock_val=[1000.0]
    def clock(): return clock_val[0]
    breaker=CircuitBreaker(failure_threshold=2, cooldown_s=60, max_cooldown_s=300, clock=clock)
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state==CircuitBreaker.OPEN
    assert not breaker.allow()
    # Advance past cooldown
    clock_val[0]+=61
    assert breaker.state==CircuitBreaker.HALF_OPEN
    assert breaker.allow()  # probe allowed
    assert not breaker.allow()  # only one probe at a time
    # Simulate success
    breaker.record_success()
    assert breaker.state==CircuitBreaker.CLOSED
    assert breaker.allow()
    # Simulate probe failure -> re-open with longer cooldown
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state==CircuitBreaker.OPEN
    clock_val[0]+=61
    assert breaker.state==CircuitBreaker.HALF_OPEN
    assert breaker.allow()
    breaker.record_failure() # probe fails
    assert breaker.state==CircuitBreaker.OPEN
    assert breaker.cooldown_remaining()>60  # doubled

@pytest.mark.asyncio
async def test_circuit_breaker_half_open_probe_via_http_get():
    clock_val=[1000.0]
    def clock(): return clock_val[0]
    breaker=CircuitBreaker(failure_threshold=1, cooldown_s=10, clock=clock)
    breaker.record_failure()
    assert breaker.state==CircuitBreaker.OPEN
    # Try http_get while open -> skipped, no network call
    async def handler(req):
        assert False, "should not hit network while open"
    import httpx
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out=await dr.http_get(client, "https://example/x", hour=hour(), breaker=breaker, max_attempts=2, sleep=AsyncMock())
    assert "circuit_open" in out.error
    # Advance clock to half-open
    clock_val[0]+=11
    assert breaker.state==CircuitBreaker.HALF_OPEN
    calls={"n":0}
    async def handler2(req):
        calls["n"]+=1
        return httpx.Response(200, content=b"ok")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler2)) as client:
        out=await dr.http_get(client, "https://example/x", hour=hour(), breaker=breaker, max_attempts=2, sleep=AsyncMock())
    assert out.kind==dr.KIND_DATA
    assert breaker.state==CircuitBreaker.CLOSED
    assert calls["n"]==1

# 5. Retry queue drains after provider recovery
@pytest.mark.asyncio
async def test_retry_queue_drains_after_provider_recovery():
    failed_hour=hour()
    ticks=ticks_for_hour(failed_hour,60,60)
    async def fake_due(symbol, timeframe, limit=24):
        return [{"hour_start": failed_hour.isoformat(), "attempts":1, "status":"RETRY"}]
    async def fake_outcome(client, symbol, dt, point, rate_ms=3000, max_retries=5):
        return ticks, FetchOutcome(hour=dt, kind=dr.KIND_DATA, content=b"x")
    with patch.dict(os.environ, {"DUKASCOPY_PROVIDER_FALLBACK": "0"}), \
         patch.object(dd, "due_failed_hours", side_effect=fake_due), \
         patch.object(dd, "fetch_hour_outcome", side_effect=fake_outcome), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(60,1)), \
         patch.object(dd, "mark_failed_hour", new_callable=AsyncMock) as mark, \
         patch.object(dd, "resolve_gap", new_callable=AsyncMock) as resolve:
        stats=await dd.process_retry_queue("EURUSD","M1", rate_ms=3000)
    assert stats["retried"]==1
    assert stats["resolved"]==1
    assert stats["dead"]==0
    mark.assert_called_once_with("EURUSD","M1",failed_hour,"RESOLVED")
    resolve.assert_called_once()

@pytest.mark.asyncio
async def test_retry_queue_not_resolved_on_persistent_failure():
    failed_hour=hour()
    async def fake_due(symbol, timeframe, limit=24):
        return [{"hour_start": failed_hour.isoformat(), "attempts":1, "status":"RETRY"}]
    async def fake_outcome(client, symbol, dt, point, rate_ms=3000, max_retries=5):
        return [], FetchOutcome(hour=dt, kind=dr.KIND_FAILED, error="http_503")
    with patch.dict(os.environ, {"DUKASCOPY_PROVIDER_FALLBACK": "0"}), \
         patch.object(dd, "due_failed_hours", side_effect=fake_due), \
         patch.object(dd, "fetch_hour_outcome", side_effect=fake_outcome), \
         patch.object(dd, "mark_failed_hour", new_callable=AsyncMock) as mark, \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock) as record:
        stats=await dd.process_retry_queue("EURUSD","M1", rate_ms=3000)
    assert stats["resolved"]==0
    # Should have incremented retry count, not resolved
    record.assert_called_once()
    mark.assert_not_called()

# 6. 429,503, ConnectTimeout, ConnectError retries
@pytest.mark.asyncio
async def test_429_retried_with_retry_after():
    clock=[1000.0]
    import httpx, asyncio
    calls={"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]==1:
            return httpx.Response(429, headers={"Retry-After":"1"}, text="slow")
        return httpx.Response(200, content=b"ok")
    pacer=Pacer(min_interval_s=0)
    sleep=AsyncMock()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out=await dr.http_get(client, "https://example/x", hour=hour(), pacer=pacer, max_attempts=3, sleep=sleep)
    assert out.kind==dr.KIND_DATA
    assert out.attempts==2
    assert sleep.call_count==1

@pytest.mark.asyncio
async def test_503_retried():
    calls={"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]<3:
            return httpx.Response(503, text="unavail")
        return httpx.Response(200, content=b"ok")
    import httpx
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out=await dr.http_get(client, "https://example/x", hour=hour(), max_attempts=5, sleep=AsyncMock())
    assert out.kind==dr.KIND_DATA
    assert calls["n"]==3

@pytest.mark.asyncio
async def test_connect_timeout_retried():
    calls={"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]==1:
            raise dr.httpx.ConnectTimeout("timeout")
        return dr.httpx.Response(200, content=b"ok")
    import httpx
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out=await dr.http_get(client, "https://example/x", hour=hour(), max_attempts=3, sleep=AsyncMock())
    assert out.kind==dr.KIND_DATA
    assert calls["n"]==2

@pytest.mark.asyncio
async def test_connect_error_retried():
    calls={"n":0}
    async def handler(req):
        calls["n"]+=1
        if calls["n"]==1:
            raise dr.httpx.ConnectError("dns fail")
        return dr.httpx.Response(200, content=b"ok")
    import httpx
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        out=await dr.http_get(client, "https://example/x", hour=hour(), max_attempts=3, sleep=AsyncMock())
    assert out.kind==dr.KIND_DATA
    assert calls["n"]==2

# 7. No duplicate candles or false successful imports
def test_no_duplicate_candles():
    start=hour()
    c1=dd.Candle("EURUSD","M1",start,1.08,1.081,1.079,1.08)
    c2=dd.Candle("EURUSD","M1",start,1.08,1.081,1.079,1.08)
    valid,dup,inv=dd.validate_candles([c1,c2])
    assert len(valid)==1 and dup==1
    # Upsert must use on_conflict
    import asyncio
    async def fake_req(method, path, json_body=None, params=None, headers=None, max_attempts=4):
        assert params["on_conflict"]=="symbol,timeframe,candle_time"
        class R: status_code=201
        def json(self): return []
        text=""; content=b""; headers={}
        return R()
    async def run():
        with patch("scripts.dukascopy_supabase._sb_request", side_effect=fake_req), \
             patch.dict(os.environ, {"SUPABASE_URL":"https://x.co","SUPABASE_SERVICE_ROLE_KEY":"k","DRY_RUN":""}):
            await dd.upsert_candles([c1,c2])
    import asyncio
    asyncio.run(run())

@pytest.mark.asyncio
async def test_no_false_successful_import():
    start=hour()
    end=start+datetime.timedelta(hours=1)
    async def fake_fetch_range(symbol,s,e,rate_ms=3000,max_retries=5,report=None):
        report.append(FetchOutcome(hour=start, kind=dr.KIND_FAILED, error="http_503"))
        return []
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock) as log_imp, \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock) as cur:
        res=await dd.download_and_import_symbol("EURUSD",["M1"],start,end, dry_run=False)
    assert res[0]["status"]=="FAILED"
    assert log_imp.call_args[0][9]=="FAILED"
    assert cur.call_args[0][2]==start

# 8. One symbol failure does not block other symbols
@pytest.mark.asyncio
async def test_one_symbol_failure_does_not_block_other_symbols():
    # Simulate run_incremental with 2 symbols, EURUSD fails, GBPUSD succeeds
    cursors={
        ("EURUSD","M1"): hour(2024,6,3,12),
        ("GBPUSD","M1"): hour(2024,6,3,12),
    }
    def get_cursor(symbol, tf):
        return cursors[(symbol,tf)]
    async def fake_fetch_range(symbol, s, e, rate_ms=3000, max_retries=5, report=None):
        if symbol=="EURUSD":
            # All hours fail
            cur=s
            while cur<e:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_FAILED, error="http_503"))
                cur+=datetime.timedelta(hours=1)
            return []
        else:
            cur=s
            while cur<e:
                report.append(FetchOutcome(hour=cur, kind=dr.KIND_DATA, content=b"x"))
                cur+=datetime.timedelta(hours=1)
            # return ticks for GBPUSD
            return ticks_for_hour(s,120,60)

    with patch.object(dd, "ensure_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "try_lock", new_callable=AsyncMock, return_value=True), \
         patch.object(dd, "release_lock", new_callable=AsyncMock), \
         patch.object(dd, "get_backfill_state", side_effect=lambda s,tf: get_cursor(s,tf)), \
         patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "upsert_candles", new_callable=AsyncMock, return_value=(120,1)), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock), \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "process_retry_queue", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "reconcile_symbol", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "publish_health", new_callable=AsyncMock), \
         patch.dict(os.environ, {"DRY_RUN":""}), \
         patch.object(dd, "_utc_now", return_value=hour()+datetime.timedelta(days=1)):
        stats=await dd.run_incremental(["EURUSD","GBPUSD"], ["M1"], window_hours=2, dry_run=False, rate_ms=3000)
    by_sym={s["symbol"]:s for s in stats if s["timeframe"]=="M1"}
    assert by_sym["EURUSD"]["status"] in ("FAILED","PARTIAL")
    assert by_sym["GBPUSD"]["status"]=="STORED"
    # EURUSD cursor blocked, GBPUSD advanced
    assert by_sym["EURUSD"]["cursor_after"]==hour(2024,6,3,12).isoformat()
    assert by_sym["GBPUSD"]["cursor_after"]==hour(2024,6,3,14).isoformat()

# Extra: circuit-open skips remain retryable without increment
@pytest.mark.asyncio
async def test_circuit_open_skip_retryable_without_increment():
    start=hour()
    end=start+datetime.timedelta(hours=2)
    # Breaker will be open, second hour skipped
    async def fake_fetch_range(symbol,s,e,rate_ms=3000,max_retries=5,report=None):
        report.append(FetchOutcome(hour=s, kind=dr.KIND_FAILED, error="http_503"))
        report.append(FetchOutcome(hour=s+datetime.timedelta(hours=1), kind=dr.KIND_FAILED, error="circuit_open: skipped"))
        return []
    with patch.object(dd, "fetch_range", side_effect=fake_fetch_range), \
         patch.object(dd, "get_failed_hours", new_callable=AsyncMock, return_value={}), \
         patch.object(dd, "record_failed_hour", new_callable=AsyncMock) as rec, \
         patch.object(dd, "record_gap", new_callable=AsyncMock), \
         patch.object(dd, "log_import", new_callable=AsyncMock), \
         patch.object(dd, "update_backfill_state", new_callable=AsyncMock):
        res=await dd.download_and_import_symbol("EURUSD",["M1"],start,end)
    # Only first hour should have been recorded, circuit skip not counted
    assert rec.call_count==1
    assert rec.call_args[0][2]==start

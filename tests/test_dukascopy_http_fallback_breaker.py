"""Regression test: HTTPS breaker must not suppress HTTP fallback probe."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx

from scripts import providers


def test_http_fallback_runs_even_when_https_opens_breaker(monkeypatch):
    calls = []
    breaker = object()
    failed = SimpleNamespace(
        kind=providers.KIND_FAILED,
        error="ConnectTimeout: ",
        attempts=5,
        content=None,
    )
    succeeded = SimpleNamespace(
        kind=providers.KIND_DATA,
        error=None,
        attempts=1,
        content=b"fake-bi5",
    )

    async def fake_http_get(client, url, **kwargs):
        calls.append((url, kwargs.get("breaker"), kwargs.get("max_attempts")))
        return failed if url.startswith("https://") else succeeded

    monkeypatch.setattr("scripts.dukascopy_resilience.http_get", fake_http_get)
    monkeypatch.setattr(providers, "decode_ticks", lambda content, dt, point: [])

    async def run():
        return await providers.DukascopyProvider().fetch_hour(
            "EURUSD",
            datetime(2021, 12, 17, 22, tzinfo=timezone.utc),
            100000,
            httpx.AsyncClient(),
            None,
            breaker,
            max_retries=5,
        )

    outcome = asyncio.run(run())
    assert outcome.kind == providers.KIND_DATA
    assert len(calls) == 2
    assert calls[0][0].startswith("https://")
    assert calls[0][1] is breaker
    assert calls[1][0].startswith("http://")
    assert calls[1][1] is None

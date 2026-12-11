"""Regression test: HTTPS breaker must not suppress HTTP fallback probe."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

from scripts import providers


@pytest.mark.parametrize("failure_error", ["ConnectTimeout: ", "ReadTimeout: ", "http_503"])
def test_http_fallback_runs_for_connect_failure_and_503(monkeypatch, failure_error):
    calls = []
    breaker = object()
    failed = SimpleNamespace(
        kind=providers.KIND_FAILED,
        error=failure_error,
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


def test_http_fallback_runs_when_https_breaker_is_already_open(monkeypatch):
    calls = []
    failed = SimpleNamespace(
        kind=providers.KIND_FAILED,
        error="circuit_open remaining=120s state=open",
        attempts=0,
        content=None,
    )
    succeeded = SimpleNamespace(
        kind=providers.KIND_EMPTY,
        error=None,
        attempts=1,
        content=b"",
    )

    async def fake_http_get(client, url, **kwargs):
        calls.append((url, kwargs.get("breaker"), kwargs.get("max_attempts")))
        return failed if url.startswith("https://") else succeeded

    monkeypatch.setattr("scripts.dukascopy_resilience.http_get", fake_http_get)

    async def run():
        return await providers.DukascopyProvider().fetch_hour(
            "EURUSD",
            datetime(2021, 12, 17, 22, tzinfo=timezone.utc),
            100000,
            httpx.AsyncClient(),
            None,
            object(),
            max_retries=5,
        )

    outcome = asyncio.run(run())
    assert outcome.kind == providers.KIND_EMPTY
    assert len(calls) == 2
    assert calls[0][0].startswith("https://")
    assert calls[1][0].startswith("http://")
    assert calls[1][1] is None
    assert calls[1][2] == 1


def test_http_fallback_runs_when_https_returns_503(monkeypatch):
    calls = []
    failed = SimpleNamespace(
        kind=providers.KIND_FAILED,
        error="http_503",
        attempts=2,
        content=None,
    )
    succeeded = SimpleNamespace(
        kind=providers.KIND_EMPTY,
        error=None,
        attempts=1,
        content=b"",
    )

    async def fake_http_get(client, url, **kwargs):
        calls.append((url, kwargs.get("breaker"), kwargs.get("max_attempts")))
        return failed if url.startswith("https://") else succeeded

    monkeypatch.setattr("scripts.dukascopy_resilience.http_get", fake_http_get)

    async def run():
        return await providers.DukascopyProvider().fetch_hour(
            "EURUSD",
            datetime(2021, 12, 17, 22, tzinfo=timezone.utc),
            100000,
            httpx.AsyncClient(),
            None,
            object(),
            max_retries=5,
        )

    outcome = asyncio.run(run())
    assert outcome.kind == providers.KIND_EMPTY
    assert len(calls) == 2
    assert calls[0][0].startswith("https://")
    assert calls[1][0].startswith("http://")
    assert calls[1][1] is None
    assert calls[1][2] == 1

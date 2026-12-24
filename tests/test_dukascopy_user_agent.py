"""The Dukascopy datafeed rejects scripting User-Agents with HTTP 429.

Measured 2026-12-11 against one stable URL from a clean IP:

    curl/x.y            -> 429
    python-httpx/0.27.2 -> 429
    python-requests     -> 429
    browser User-Agent  -> 200 with a real BI5 body

These tests pin the browser User-Agent so the worker cannot regress into a
429 loop. No network is used.
"""

import asyncio
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts import dukascopy_resilience as dr  # noqa: E402

BANNED = ("curl", "python", "httpx", "requests", "aiohttp", "wget", "scrapy")


def test_default_user_agent_is_a_browser(monkeypatch):
    monkeypatch.delenv("DUKASCOPY_USER_AGENT", raising=False)
    ua = dr.datafeed_user_agent()
    assert ua == dr.DEFAULT_USER_AGENT
    assert ua.startswith("Mozilla/5.0")
    lowered = ua.lower()
    for banned in BANNED:
        assert banned not in lowered


def test_user_agent_can_be_overridden(monkeypatch):
    monkeypatch.setenv("DUKASCOPY_USER_AGENT", "  TestAgent/9.9  ")
    assert dr.datafeed_user_agent() == "TestAgent/9.9"
    monkeypatch.setenv("DUKASCOPY_USER_AGENT", "   ")
    assert dr.datafeed_user_agent() == dr.DEFAULT_USER_AGENT


def test_http_get_sends_the_browser_user_agent(monkeypatch):
    """A client built with a scripting UA must still send the browser UA."""
    monkeypatch.delenv("DUKASCOPY_USER_AGENT", raising=False)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, content=b"")

    async def run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(
            transport=transport, headers={"User-Agent": "python-httpx/0.27.2"}
        ) as client:
            outcome = await dr.http_get(client, "https://example.invalid/x.bi5", max_attempts=1)
        return outcome

    outcome = asyncio.run(run())
    assert outcome.kind == dr.KIND_EMPTY
    assert seen["ua"] == dr.DEFAULT_USER_AGENT

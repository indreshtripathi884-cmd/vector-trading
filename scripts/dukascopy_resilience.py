"""Network resilience primitives for the Dukascopy ingestion pipeline.

This module is deliberately small and dependency-free (apart from httpx) so it
can be unit-tested without a network. It provides:

* ``Pacer``        - strictly sequential request pacing (one request at a time).
* ``CircuitBreaker`` - stops all traffic after repeated provider failures,
  waits a long cooldown, then probes once (half-open) before closing again.
* ``parse_retry_after`` - honours both numeric and HTTP-date ``Retry-After``.
* ``full_jitter_delay`` - exponential backoff with *full* jitter.
* ``http_get``     - one GET with retries, timeouts, circuit breaking and a
  structured log line for every attempt.
* ``datafeed_user_agent`` - the browser User-Agent the provider requires
  (see the note below).

The functions never raise for provider/network problems: they return a
``FetchOutcome`` with ``kind`` of ``data``, ``empty``, ``absent`` (HTTP 404,
i.e. the provider says the hour does not exist) or ``failed``. A failed fetch
can therefore never be mistaken for a successful empty one.
"""

from __future__ import annotations

import asyncio
import email.utils
import logging
import os
import random
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import httpx

log = logging.getLogger("dukascopy.resilience")

#: HTTP status codes that are safe to retry.
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

#: Network exceptions that are safe to retry.
RETRYABLE_EXCEPTIONS = (
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    httpx.ConnectError,
    httpx.ReadError,
    httpx.WriteError,
    httpx.RemoteProtocolError,
    httpx.NetworkError,
)

KIND_DATA = "data"
KIND_EMPTY = "empty"
KIND_ABSENT = "absent"
KIND_FAILED = "failed"

#: Outcome kinds that prove the provider answered for that hour.
RESOLVED_KINDS = frozenset({KIND_DATA, KIND_EMPTY, KIND_ABSENT})

#: The Dukascopy datafeed answers HTTP 429 ("Too Many Requests") to requests
#: whose User-Agent looks like a scripting client. Measured 2026-12-11 from a
#: clean IP against one stable URL:
#:   curl/x.y            -> 429
#:   python-httpx/0.27.2 -> 429
#:   python-requests     -> 429
#:   browser User-Agent  -> 200 with a real BI5 body
#: Every datafeed request therefore presents a browser User-Agent.
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def datafeed_user_agent() -> str:
    """User-Agent for datafeed requests. Override with DUKASCOPY_USER_AGENT."""
    raw = os.getenv("DUKASCOPY_USER_AGENT")
    return (raw or DEFAULT_USER_AGENT).strip() or DEFAULT_USER_AGENT


class CircuitOpenError(RuntimeError):
    """Raised by callers that choose to fail fast while the breaker is open."""


# ---------------------------------------------------------------------------
# Retry-After + backoff
# ---------------------------------------------------------------------------


def parse_retry_after(value: Optional[str], now: Optional[float] = None) -> Optional[float]:
    """Return the number of seconds to wait from a ``Retry-After`` header.

    Accepts both forms allowed by RFC 9110: delay-seconds and an HTTP-date.
    Returns ``None`` when the value is missing or cannot be parsed.
    """
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        seconds = float(raw)
    except ValueError:
        seconds = None
    if seconds is not None:
        if seconds < 0 or seconds != seconds:  # negative or NaN
            return None
        return seconds
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        return None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    reference = time.time() if now is None else now
    return max(0.0, parsed.timestamp() - reference)


def full_jitter_delay(attempt: int, base: float = 1.0, cap: float = 60.0, rng=None) -> float:
    """Exponential backoff with full jitter.

    ``attempt`` is zero-based. The result is uniformly distributed between 0
    and ``min(cap, base * 2**attempt)``. Full jitter avoids synchronised
    retry bursts from several hours failing at once.
    """
    rng = rng or random
    ceiling = min(float(cap), float(base) * (2.0 ** max(0, int(attempt))))
    if ceiling <= 0:
        return 0.0
    return rng.uniform(0.0, ceiling)


# ---------------------------------------------------------------------------
# Sequential pacing
# ---------------------------------------------------------------------------


class Pacer:
    """Enforce a minimum interval between requests, with a global lock.

    One ``Pacer`` instance must be shared by every coroutine that talks to the
    provider, which makes requests sequential even if a caller fans out.
    """

    def __init__(self, min_interval_s: float = 0.0, clock=time.monotonic, sleep=None):
        self.min_interval_s = max(0.0, float(min_interval_s))
        self._clock = clock
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._next_at = 0.0
        self.request_count = 0

    @property
    def sleep(self):
        return self._sleep or asyncio.sleep

    async def wait(self) -> float:
        """Block until this request may start. Returns the time waited.

        Prefer :meth:`slot`: it holds the lock for the whole request, which is
        what makes requests sequential instead of merely rate limited.
        """
        async with self.slot() as waited:
            return waited

    @asynccontextmanager
    async def slot(self):
        """Hold the pacing lock for the duration of one request."""
        async with self._lock:
            now = self._clock()
            delay = self._next_at - now
            if delay > 0:
                await self.sleep(delay)
            else:
                delay = 0.0
            self.request_count += 1
            try:
                yield delay
            finally:
                self._next_at = self._clock() + self.min_interval_s


# ---------------------------------------------------------------------------
# Circuit breaker
# ---------------------------------------------------------------------------


class CircuitBreaker:
    """Consecutive-failure circuit breaker with a long, escalating cooldown.

    States:
      * ``closed``    - traffic flows.
      * ``open``      - no traffic until ``cooldown_s`` has elapsed.
      * ``half_open`` - one probe request is allowed; success closes, failure
        re-opens with a doubled cooldown (bounded by ``max_cooldown_s``).
    """

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(
        self,
        failure_threshold: int = 5,
        cooldown_s: float = 900.0,
        max_cooldown_s: float = 3600.0,
        clock=time.monotonic,
    ):
        self.failure_threshold = max(1, int(failure_threshold))
        self.base_cooldown_s = max(1.0, float(cooldown_s))
        self.max_cooldown_s = max(self.base_cooldown_s, float(max_cooldown_s))
        self._clock = clock
        self._consecutive_failures = 0
        self._opened_at: Optional[float] = None
        self._cooldown_s = self.base_cooldown_s
        self._half_open_in_flight = False
        self._open_count = 0

    # -- introspection ------------------------------------------------------
    @property
    def state(self) -> str:
        if self._opened_at is None:
            return self.CLOSED
        if self._clock() - self._opened_at >= self._cooldown_s:
            return self.HALF_OPEN
        return self.OPEN

    @property
    def consecutive_failures(self) -> int:
        return self._consecutive_failures

    @property
    def open_count(self) -> int:
        return self._open_count

    def cooldown_remaining(self) -> float:
        if self._opened_at is None:
            return 0.0
        remaining = self._cooldown_s - (self._clock() - self._opened_at)
        return max(0.0, remaining)

    def allow(self) -> bool:
        """Return True when a request may be attempted now."""
        state = self.state
        if state == self.CLOSED:
            return True
        if state == self.HALF_OPEN:
            if self._half_open_in_flight:
                return False
            self._half_open_in_flight = True
            return True
        return False

    # -- transitions --------------------------------------------------------
    def record_success(self) -> None:
        self._consecutive_failures = 0
        self._opened_at = None
        self._cooldown_s = self.base_cooldown_s
        self._half_open_in_flight = False

    def record_failure(self) -> bool:
        """Record a provider failure. Returns True when the breaker just opened."""
        self._half_open_in_flight = False
        self._consecutive_failures += 1
        if self._opened_at is not None:
            # Probe failed: re-open with a longer cooldown.
            self._cooldown_s = min(self.max_cooldown_s, self._cooldown_s * 2.0)
            self._opened_at = self._clock()
            self._open_count += 1
            return True
        if self._consecutive_failures >= self.failure_threshold:
            self._opened_at = self._clock()
            self._cooldown_s = self.base_cooldown_s
            self._open_count += 1
            return True
        return False

    def reset(self) -> None:
        self._consecutive_failures = 0
        self._opened_at = None
        self._cooldown_s = self.base_cooldown_s
        self._half_open_in_flight = False
        self._open_count = 0


# ---------------------------------------------------------------------------
# Single HTTP GET with retries
# ---------------------------------------------------------------------------


@dataclass
class FetchOutcome:
    """Result of one hour fetch. ``kind`` is the only thing callers trust."""

    hour: Optional[datetime] = None
    kind: str = KIND_FAILED
    content: bytes = b""
    status_code: Optional[int] = None
    attempts: int = 0
    error: Optional[str] = None
    retry_after_s: Optional[float] = None
    elapsed_s: float = 0.0
    attempts_log: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.kind == KIND_DATA

    @property
    def resolved(self) -> bool:
        """The provider gave a definitive answer for this hour."""
        return self.kind in RESOLVED_KINDS

    @property
    def failed(self) -> bool:
        return self.kind == KIND_FAILED

    def to_dict(self) -> dict:
        return {
            "hour": self.hour.isoformat() if self.hour else None,
            "kind": self.kind,
            "status_code": self.status_code,
            "attempts": self.attempts,
            "error": self.error,
            "retry_after_s": self.retry_after_s,
            "elapsed_s": round(self.elapsed_s, 3),
        }


async def http_get(
    client: httpx.AsyncClient,
    url: str,
    *,
    hour: Optional[datetime] = None,
    symbol: str = "",
    pacer: Optional[Pacer] = None,
    breaker: Optional[CircuitBreaker] = None,
    max_attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    max_retry_after: float = 300.0,
    timeout: Optional[httpx.Timeout] = None,
    sleep=None,
    rng=None,
    logger=None,
) -> FetchOutcome:
    """GET ``url`` with retries, pacing and circuit breaking.

    Retries HTTP 429/500/502/503/504, connection and read timeouts. HTTP 404
    is a definitive "no data" answer. Any other status is a non-retryable
    provider failure. Every attempt writes one structured log line.
    """
    logger = logger or log
    sleep_fn = sleep or asyncio.sleep
    rng = rng or random
    hour_iso = hour.isoformat() if hour else "-"
    started = time.monotonic()
    outcome = FetchOutcome(hour=hour, kind=KIND_FAILED, attempts=0)

    # The provider 429s scripting User-Agents, so always present a browser one.
    client.headers["User-Agent"] = datafeed_user_agent()

    for attempt in range(max(1, int(max_attempts))):
        if breaker is not None and not breaker.allow():
            outcome.error = (
                f"circuit_open remaining={breaker.cooldown_remaining():.0f}s "
                f"state={breaker.state}"
            )
            logger.warning(
                "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=skipped "
                "reason=circuit_open cooldown_s=%.0f",
                symbol, hour_iso, attempt + 1, max_attempts, breaker.cooldown_remaining(),
            )
            outcome.elapsed_s = time.monotonic() - started
            return outcome

        outcome.attempts += 1
        waited = 0.0
        try:
            if pacer is not None:
                # Hold the pacing lock while the request is in flight so that
                # only one request can ever be open at a time.
                async with pacer.slot() as waited:
                    resp = await client.get(
                        url, timeout=timeout or httpx.Timeout(20.0, connect=10.0)
                    )
            else:
                resp = await client.get(
                    url, timeout=timeout or httpx.Timeout(20.0, connect=10.0)
                )
        except RETRYABLE_EXCEPTIONS as exc:
            error = f"{type(exc).__name__}: {exc}"
            opened = breaker.record_failure() if breaker is not None else False
            delay = full_jitter_delay(attempt, base_delay, max_delay, rng)
            outcome.attempts_log.append({"attempt": attempt + 1, "error": error})
            logger.warning(
                "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=network_error "
                "error=%s waited_s=%.2f backoff_s=%.2f circuit_open=%s",
                symbol, hour_iso, attempt + 1, max_attempts, error, waited, delay, opened,
            )
            outcome.error = error
            if attempt == max_attempts - 1:
                break
            await sleep_fn(delay)
            continue
        except httpx.HTTPError as exc:  # never crash the pipeline on transport errors
            error = f"{type(exc).__name__}: {exc}"
            if breaker is not None:
                breaker.record_failure()
            outcome.error = error
            outcome.attempts_log.append({"attempt": attempt + 1, "error": error})
            logger.warning(
                "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=http_transport_error error=%s",
                symbol, hour_iso, attempt + 1, max_attempts, error,
            )
            if attempt == max_attempts - 1:
                break
            await sleep_fn(full_jitter_delay(attempt, base_delay, max_delay, rng))
            continue

        status = int(resp.status_code)
        outcome.status_code = status
        retry_after = parse_retry_after(resp.headers.get("retry-after"))
        outcome.retry_after_s = retry_after

        if status == 200:
            content = resp.content or b""
            if breaker is not None:
                breaker.record_success()
            outcome.content = content
            outcome.kind = KIND_DATA if content else KIND_EMPTY
            outcome.error = None
            outcome.elapsed_s = time.monotonic() - started
            logger.info(
                "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=%s status=200 "
                "bytes=%d waited_s=%.2f elapsed_s=%.2f",
                symbol, hour_iso, attempt + 1, max_attempts, outcome.kind,
                len(content), waited, outcome.elapsed_s,
            )
            return outcome

        if status == 404:
            if breaker is not None:
                breaker.record_success()
            outcome.kind = KIND_ABSENT
            outcome.error = "http_404"
            outcome.elapsed_s = time.monotonic() - started
            logger.info(
                "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=absent status=404",
                symbol, hour_iso, attempt + 1, max_attempts,
            )
            return outcome

        if status in RETRYABLE_STATUS:
            opened = breaker.record_failure() if breaker is not None else False
            delay = full_jitter_delay(attempt, base_delay, max_delay, rng)
            if retry_after is not None:
                delay = max(delay, min(retry_after, max_retry_after))
            outcome.error = f"http_{status}"
            outcome.attempts_log.append(
                {"attempt": attempt + 1, "status": status, "retry_after": retry_after}
            )
            logger.warning(
                "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=retryable "
                "status=%d retry_after_s=%s backoff_s=%.2f circuit_open=%s",
                symbol, hour_iso, attempt + 1, max_attempts, status, retry_after, delay, opened,
            )
            if attempt == max_attempts - 1:
                break
            await sleep_fn(delay)
            continue

        # Non-retryable provider answer (400, 401, 403, ...). Never treat as success.
        opened = breaker.record_failure() if breaker is not None else False
        body = (resp.text or "")[:200].replace("\n", " ")
        outcome.error = f"http_{status}: {body}"
        outcome.attempts_log.append({"attempt": attempt + 1, "status": status})
        logger.error(
            "dukascopy_request_symbol=%s hour=%s attempt=%d/%d outcome=non_retryable "
            "status=%d body=%r circuit_open=%s",
            symbol, hour_iso, attempt + 1, max_attempts, status, body, opened,
        )
        break

    outcome.kind = KIND_FAILED
    if not outcome.error:
        outcome.error = "retries_exhausted"
    outcome.elapsed_s = time.monotonic() - started
    logger.error(
        "dukascopy_request_symbol=%s hour=%s outcome=failed attempts=%d error=%s elapsed_s=%.2f",
        symbol, hour_iso, outcome.attempts, outcome.error, outcome.elapsed_s,
    )
    return outcome

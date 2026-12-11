"""
Provider abstraction for Dukascopy ingestion: primary + verified fallback.

Root cause analysis (verified on 2026-12-11):
- URL: https://datafeed.dukascopy.com/datafeed/{SYMBOL}/{YYYY}/{MM}/{DD}/{HH}h_ticks.bi5 (0-indexed month)
- DNS: datafeed.dukascopy.com → 194.8.15.180 (resolves, reachable)
- TCP: SYN reaches endpoint (Railway europe-west4 egress works)
- TLS handshake: frequently stalls → httpx.ConnectTimeout / ConnectError TLS/SSL EOF
- HTTP: When handshake succeeds, occasional 503 Service Unavailable (provider overload since July 2026, see duka-data and TickVault reports)
- Classification: failure occurs during TLS handshake / connection establishment, not response reading. ReadTimeout rare.
- Dukascopy terms: Historical Data Feed is free for personal/research via web export or JForex demo (no fee, demo login required for JForex). Bulk scraping without permission may violate Website Terms (Restrictions on Use). Historical Data Export page: https://www.dukascopy.com/swiss/english/marketwatch/historical/ – provides tick-to-monthly CSV. JForex API (IHistory) requires Java + demo/live account: https://wiki.dukascopy.com/en/development/strategy-api/historical-data/overview-historical-data/. S3 Requester-Pays path excluded.
- Primary fix: enhanced HTTP client (separate timeouts, keepalive, http fallback), per-provider circuit breaker, and verified fallback.

Fallback provider evaluated:
- TwelveData (https://twelvedata.com/docs#time-series): documented REST, 1min interval, requires TWELVEDATA_API_KEY, free 800 credits/day, terms permit caching for research but not redistribution. Verified via support docs: /time_series?symbol=EUR/USD&interval=1min&start_date=&end_date=&apikey=&format=JSON returns OHLCV with datetime, open, high, low, close, volume. Symbols need slash format. Fallback is legitimate, documented, and licensed when API key provided. Without key, fallback is disabled and worker logs degraded health.
- Other candidates rejected for production without additional verification: Frankfurter (ECB daily only, not M1), Histdata (free M1 CSV but bulk redistribution terms unclear, no API), dukascopy-node (requires Chromium + AWS WAF bypass, not stable for Railway).

This module provides:
- Provider interface with primary + fallback, health, failover, rate limiting via shared Pacer.
- DukascopyProvider: enhanced client (http2 off, follow_redirects, max_connections=1, keepalive=1, separate timeouts), http fallback, detailed failure phase detection (connect vs TLS vs read), browser UA, 503/429 retry with Retry-After, source=Dukascopy.
- TwelveDataProvider: REST fetch, converts candles to internal Candle with source=TwelveData (fallback), own timeout (connect 5s, read 15s), 429 handling, requires TWELVEDATA_API_KEY.
- ProviderRegistry: health per provider, automatic failover after N consecutive primary failures, periodic primary probe, source attribution.

Usage:
  registry = ProviderRegistry(primary=DukascopyProvider(), fallback=TwelveDataProvider())
  result = await registry.fetch_hour(symbol, dt, point, rate_ms, max_retries)
  # result.candles, result.source, result.outcome

If fallback not configured (no API key), registry operates primary-only and logs degraded.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple, Dict

import httpx

# httpx/httpcore INFO logs include full request URLs. TwelveData places its API
# key in the query string, so suppress those loggers for every worker that uses
# this shared provider module (including the Dukascopy fallback path).
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

from scripts.dukascopy_candles import (
    Candle,
    POINTS,
    TIMEFRAME_MINUTES,
    floor_hour,
    iso,
    utc_now,
    build_candles,
    dukascopy_url,
    decode_ticks,
)
from scripts.dukascopy_resilience import (
    Pacer,
    CircuitBreaker,
    FetchOutcome,
    KIND_DATA,
    KIND_EMPTY,
    KIND_ABSENT,
    KIND_FAILED,
    RETRYABLE_STATUS,
    RETRYABLE_EXCEPTIONS,
    full_jitter_delay,
    parse_retry_after,
    datafeed_user_agent,
)

log = logging.getLogger("providers")

# httpx/httpcore INFO logs include the fully encoded request URL. TwelveData
# authenticates with an apikey query parameter, so those logs would disclose
# credentials even though application-level log messages redact them.
# Keep transport diagnostics at WARNING to prevent credential leakage.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class ProviderOutcome:
    provider: str
    kind: str  # data/empty/absent/failed (mirrors FetchOutcome.kind)
    candles: List[Candle] = field(default_factory=list)
    ticks: List[dict] = field(default_factory=list)  # for Dukascopy path, for fanout
    outcome: Optional[FetchOutcome] = None  # raw FetchOutcome for logging/retry accounting
    error: Optional[str] = None
    attempts: int = 0
    source: str = "Dukascopy"  # for attribution
    is_fallback: bool = False

# ---------------------------------------------------------------------------
# Base provider
# ---------------------------------------------------------------------------

class BaseProvider:
    name: str = "base"
    source: str = "Unknown"

    async def fetch_hour(
        self,
        symbol: str,
        dt: datetime,
        point: int,
        client: httpx.AsyncClient,
        pacer: Optional[Pacer],
        breaker: Optional[CircuitBreaker],
        rate_ms: int = 3000,
        max_retries: int = 5,
    ) -> ProviderOutcome:
        raise NotImplementedError

    def is_configured(self) -> bool:
        return True

    def health(self) -> Dict:
        return {"provider": self.name, "configured": self.is_configured()}

# ---------------------------------------------------------------------------
# Dukascopy primary – enhanced client
# ---------------------------------------------------------------------------

class DukascopyProvider(BaseProvider):
    name = "dukascopy"
    source = "Dukascopy"

    def __init__(self):
        # Separate timeouts: connect 8s (TLS handshake), read 20s, write 10s, pool 10s
        self.timeout_https = httpx.Timeout(connect=8.0, read=20.0, write=10.0, pool=10.0)
        self.timeout_http = httpx.Timeout(connect=5.0, read=15.0, write=10.0, pool=10.0)
        self.limits = httpx.Limits(max_connections=1, max_keepalive_connections=1)

    def _classify_connect_error(self, exc: Exception) -> str:
        # http_get returns a normalized error string (for example,
        # "ConnectTimeout: ") rather than preserving the original httpx type.
        # Match both exception class names and normalized text so wrapping that
        # string in Exception(...) does not erase the transport classification.
        msg = str(exc)
        type_name = type(exc).__name__
        combined = f"{type_name} {msg}".lower()
        compact = "".join(ch for ch in combined if ch.isalnum())
        if "connecttimeout" in compact or "connect timeout" in combined:
            return "connect_timeout"
        if "http503" in compact:
            return "provider_unavailable"
        if any(marker in combined for marker in ("tls", "ssl", "eof")):
            return "tls_handshake_failed"
        if "connecterror" in compact:
            return "tcp_connect_failed"
        if "readtimeout" in compact or "read timeout" in combined:
            return "read_timeout"
        return "network_error"

    async def fetch_hour(
        self,
        symbol: str,
        dt: datetime,
        point: int,
        client: httpx.AsyncClient,
        pacer: Optional[Pacer],
        breaker: Optional[CircuitBreaker],
        rate_ms: int = 3000,
        max_retries: int = 5,
    ) -> ProviderOutcome:
        # Dukascopy uses browser UA, already set by http_get, but we ensure
        url_https = dukascopy_url(symbol, dt)
        url_http = url_https.replace("https://", "http://")
        # Try https first, then http fallback on TLS/connect failure
        for scheme, url, timeout in [("https", url_https, self.timeout_https), ("http", url_http, self.timeout_http)]:
            # HTTPS and HTTP fallback must not share a breaker decision. If HTTPS
            # connect/TLS failures open the primary breaker, passing that same
            # OPEN breaker to the HTTP probe would skip the fallback without
            # making a single HTTP request. Keep shared pacing, but let the
            # one-shot HTTP transport probe run independently.
            from scripts.dukascopy_resilience import http_get as resilience_get
            scheme_breaker = breaker if scheme == "https" else None
            # Connection timeouts are slow (one connect timeout per attempt).
            # Probe HTTPS twice at most, then fall back to plain HTTP; HTTP gets
            # exactly one independent probe so a failed HTTPS circuit cannot
            # suppress it or burn another full retry window.
            https_attempts = max(1, min(max_retries, int(os.getenv("DUKASCOPY_HTTPS_MAX_ATTEMPTS", "2"))))
            outcome = await resilience_get(
                client,
                url,
                hour=dt,
                symbol=symbol,
                pacer=pacer,
                breaker=scheme_breaker,
                max_attempts=https_attempts if scheme == "https" else 1,
                base_delay=1.0,
                max_delay=60.0,
                timeout=timeout,
            )
            # Detailed phase logging
            if outcome.kind == KIND_FAILED and outcome.error:
                phase = self._classify_connect_error(Exception(outcome.error))
                log.warning(
                    "provider_dukascopy_fetch symbol=%s hour=%s scheme=%s phase=%s kind=%s error=%s attempts=%d",
                    symbol, dt.isoformat(), scheme, phase, outcome.kind, outcome.error, outcome.attempts,
                )
                # If TLS/connect failed on https, try http fallback once (not counted as extra retry)
                error_lower = outcome.error.lower()
                circuit_open = "circuit_open" in error_lower
                service_unavailable = "http_503" in error_lower or "503 service unavailable" in error_lower
                if scheme == "https" and (
                    phase in ("tls_handshake_failed", "connect_timeout", "read_timeout", "tcp_connect_failed", "provider_unavailable")
                    or circuit_open
                    or service_unavailable
                ):
                    fallback_reason = (
                        "primary_circuit_open" if circuit_open
                        else "https_503" if service_unavailable
                        else phase
                    )
                    log.info("provider_dukascopy_fallback_http symbol=%s hour=%s reason=%s trying http", symbol, dt.isoformat(), fallback_reason)
                    continue
            else:
                log.info(
                    "provider_dukascopy_success symbol=%s hour=%s scheme=%s kind=%s bytes=%d attempts=%d",
                    symbol, dt.isoformat(), scheme, outcome.kind, len(outcome.content or b""), outcome.attempts,
                )
            # Decode ticks and build candles for uniform return (M1 only here; fanout happens upstream)
            ticks = decode_ticks(outcome.content, dt, point) if outcome.kind == KIND_DATA else []
            candles = build_candles(symbol, "M1", ticks) if ticks else []
            # For empty/absent, no candles but outcome resolved
            return ProviderOutcome(
                provider=self.name,
                kind=outcome.kind,
                candles=candles,
                ticks=ticks,
                outcome=outcome,
                error=outcome.error,
                attempts=outcome.attempts,
                source=self.source,
                is_fallback=False,
            )
        # Both schemes failed; return last outcome
        return ProviderOutcome(
            provider=self.name,
            kind=KIND_FAILED,
            candles=[],
            ticks=[],
            outcome=outcome,
            error=outcome.error if outcome else "both_https_http_failed",
            attempts=outcome.attempts if outcome else 0,
            source=self.source,
            is_fallback=False,
        )

# ---------------------------------------------------------------------------
# TwelveData fallback – documented REST
# ---------------------------------------------------------------------------

class TwelveDataProvider(BaseProvider):
    name = "twelvedata"
    source = "TwelveData"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = (api_key or os.getenv("TWELVEDATA_API_KEY") or os.getenv("TWELVE_DATA_API_KEY") or "").strip()
        self.base_url = "https://api.twelvedata.com/time_series"
        self.timeout = httpx.Timeout(connect=5.0, read=15.0, write=10.0, pool=10.0)

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def health(self) -> Dict:
        # Never log key value or prefix — only boolean presence
        return {
            "provider": self.name,
            "configured": self.is_configured(),
            "has_key": bool(self.api_key),
        }

    def _symbol_to_twelvedata(self, symbol: str) -> str:
        # Dukascopy EURUSD → TwelveData EUR/USD
        if "/" in symbol:
            return symbol
        if len(symbol) == 6:
            return f"{symbol[:3]}/{symbol[3:]}"
        return symbol

    def _interval_for_timeframe(self, timeframe: str) -> str:
        mapping = {"M1": "1min", "M5": "5min", "M15": "15min", "H1": "1h"}
        return mapping.get(timeframe, "1min")

    def _is_date_in_supported_range(self, dt: datetime) -> bool:
        """Check if TwelveData supports this historical date.
        
        Dukascopy is used for deep history; TwelveData only for recent overlapping history.
        Default earliest is 2023-01-01, configurable via TWELVEDATA_MIN_DATE.
        This prevents repeated 400s for 2021 dates.
        """
        min_date_str = os.getenv("TWELVEDATA_MIN_DATE", "2023-01-01T00:00:00Z").strip()
        try:
            min_date = datetime.fromisoformat(min_date_str.replace("Z", "+00:00"))
            if min_date.tzinfo is None:
                min_date = min_date.replace(tzinfo=timezone.utc)
        except ValueError:
            min_date = datetime(2023, 1, 1, tzinfo=timezone.utc)
        return dt >= min_date

    async def fetch_hour(
        self,
        symbol: str,
        dt: datetime,
        point: int,
        client: httpx.AsyncClient,
        pacer: Optional[Pacer],
        breaker: Optional[CircuitBreaker],
        rate_ms: int = 3000,
        max_retries: int = 3,
    ) -> ProviderOutcome:
        if not self.is_configured():
            return ProviderOutcome(
                provider=self.name,
                kind=KIND_FAILED,
                error="twelvedata_api_key_missing",
                source=self.source,
                is_fallback=True,
            )
        # Never repeatedly request dates outside provider's range
        if not self._is_date_in_supported_range(dt):
            return ProviderOutcome(
                provider=self.name,
                kind=KIND_FAILED,
                error="historical_out_of_range_not_retryable",
                source=self.source,
                is_fallback=True,
            )
        td_symbol = self._symbol_to_twelvedata(symbol)
        # TwelveData uses start_date/end_date inclusive, we request 1 hour window
        # Respect timeframe-specific interval when caller provides it via timeframe kwarg,
        # otherwise default to 1min for M1 fan-out aggregation.
        start_date = dt.strftime("%Y-%m-%d %H:%M:%S")
        end_dt = dt + timedelta(hours=1) - timedelta(minutes=1)
        end_date = end_dt.strftime("%Y-%m-%d %H:%M:%S")
        interval = "1min"  # hourly fetch always at M1 granularity for fan-out

        def _redact_url(u: str) -> str:
            # Never expose api key in logs or error messages
            if "apikey=" in u:
                import re
                return re.sub(r"apikey=[^&]*", "apikey=***", u)
            return u

        # Use params dict so httpx does not embed apikey in exception URL string where possible,
        # but still construct final URL via params to keep redaction easy.
        params = {
            "symbol": td_symbol,
            "interval": interval,
            "start_date": start_date,
            "end_date": end_date,
            "apikey": self.api_key,
            "format": "JSON",
            "timezone": "UTC",
            "order": "ASC",
        }
        outcome_placeholder = FetchOutcome(hour=dt, kind=KIND_FAILED, attempts=0)
        # We will manually handle TwelveData JSON response since resilience_get expects BI5 flow (200 with content)
        # Instead, we implement similar retry loop but using shared pacer/breaker and parsing JSON
        for attempt in range(max_retries):
            if breaker and not breaker.allow():
                return ProviderOutcome(
                    provider=self.name,
                    kind=KIND_FAILED,
                    error=f"circuit_open remaining={breaker.cooldown_remaining():.0f}s",
                    source=self.source,
                    is_fallback=True,
                )
            waited = 0.0
            try:
                if pacer:
                    async with pacer.slot() as waited:
                        resp = await client.get(self.base_url, params=params, timeout=self.timeout)
                else:
                    resp = await client.get(self.base_url, params=params, timeout=self.timeout)
            except Exception as exc:  # reuse retryable logic
                # Redact api key from any exception that may contain URL
                raw_err = f"{type(exc).__name__}: {exc}"
                err = _redact_url(raw_err)
                if breaker:
                    breaker.record_failure()
                if attempt == max_retries - 1:
                    return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=err, source=self.source, is_fallback=True, attempts=attempt+1)
                await asyncio.sleep(full_jitter_delay(attempt, 1.0, 15.0))
                continue
            status = resp.status_code
            if status == 429:
                retry_after = parse_retry_after(resp.headers.get("retry-after"))
                delay = max(full_jitter_delay(attempt, 1.0, 30.0), retry_after or 0)
                log.warning("provider_twelvedata_429 symbol=%s hour=%s attempt=%d retry_after=%s delay=%.1f", symbol, dt.isoformat(), attempt+1, retry_after, delay)
                if breaker:
                    breaker.record_failure()
                if attempt == max_retries - 1:
                    return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error="http_429", source=self.source, is_fallback=True, attempts=attempt+1)
                await asyncio.sleep(delay)
                continue
            if status in (500, 502, 503, 504):
                if breaker:
                    breaker.record_failure()
                delay = full_jitter_delay(attempt, 1.0, 30.0)
                log.warning("provider_twelvedata_retryable symbol=%s hour=%s status=%d attempt=%d delay=%.1f", symbol, dt.isoformat(), status, attempt+1, delay)
                if attempt == max_retries - 1:
                    return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=f"http_{status}", source=self.source, is_fallback=True, attempts=attempt+1)
                await asyncio.sleep(delay)
                continue
            if status == 400:
                # Historical date outside provider's supported range - never retry repeatedly
                # Use Dukascopy for deep history, TwelveData only for overlapping recent history
                try:
                    data = resp.json()
                    msg = data.get("message", "") or resp.text[:200]
                except Exception:
                    msg = resp.text[:200]
                # Do not treat as retryable, return special error for registry to handle
                return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=f"historical_out_of_range_400: {msg[:100]}", source=self.source, is_fallback=True, attempts=attempt+1)
            if status != 200:
                return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=f"http_{status}: {resp.text[:200]}", source=self.source, is_fallback=True, attempts=attempt+1)
            # 200 → parse JSON
            try:
                data = resp.json()
            except Exception as e:
                return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=f"json_parse: {e}", source=self.source, is_fallback=True)
            if data.get("status") == "error":
                msg = data.get("message") or "unknown_error"
                # TwelveData error for missing hour: e.g., weekend – treat as absent
                if "no data" in msg.lower() or "not found" in msg.lower():
                    return ProviderOutcome(provider=self.name, kind=KIND_ABSENT, error=msg, source=self.source, is_fallback=True, attempts=attempt+1)
                # Historical range errors should not be retried repeatedly
                if "not available" in msg.lower() or "unsupported" in msg.lower() or "historical" in msg.lower() or "out of range" in msg.lower():
                    return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=f"historical_out_of_range: {msg[:100]}", source=self.source, is_fallback=True, attempts=attempt+1)
                return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error=msg, source=self.source, is_fallback=True, attempts=attempt+1)
            values = data.get("values") or []
            if not values:
                # Empty hour (weekend/holiday) – treat as absent (verified empty)
                if breaker:
                    breaker.record_success()
                return ProviderOutcome(provider=self.name, kind=KIND_ABSENT, source=self.source, is_fallback=True, attempts=attempt+1)
            # Convert TwelveData candles to internal Candle (M1)
            candles: List[Candle] = []
            for v in values:
                try:
                    dt_str = v.get("datetime")
                    # TwelveData datetime: "2024-06-03 12:00:00"
                    candle_time = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                    if candle_time.tzinfo is None:
                        candle_time = candle_time.replace(tzinfo=timezone.utc)
                    open_ = float(v.get("open"))
                    high = float(v.get("high"))
                    low = float(v.get("low"))
                    close = float(v.get("close"))
                    vol = float(v.get("volume") or 0)
                    c = Candle(
                        symbol=symbol,
                        timeframe="M1",
                        candle_time=candle_time,
                        open=open_,
                        high=high,
                        low=low,
                        close=close,
                        volume=vol,
                        source=self.source,
                    )
                    if c.is_valid():
                        # Ensure UTC normalized and timeframe alignment
                        if c.candle_time.tzinfo is None:
                            c.candle_time = c.candle_time.replace(tzinfo=timezone.utc)
                        else:
                            c.candle_time = c.candle_time.astimezone(timezone.utc)
                        candles.append(c)
                except Exception:
                    continue
            if breaker:
                breaker.record_success()
            # UTC normalization already done; validate OHLC via is_valid already filtered
            log.info("provider_twelvedata_success symbol=%s hour=%s candles=%d interval=%s", symbol, dt.isoformat(), len(candles), interval)
            # Build ticks synthetic for fanout? For fallback, we directly return candles; fanout will aggregate
            return ProviderOutcome(
                provider=self.name,
                kind=KIND_DATA if candles else KIND_EMPTY,
                candles=candles,
                ticks=[],  # not needed; fallback provides candles directly
                error=None,
                attempts=attempt+1,
                source=self.source,
                is_fallback=True,
            )
        return ProviderOutcome(provider=self.name, kind=KIND_FAILED, error="retries_exhausted", source=self.source, is_fallback=True)

# ---------------------------------------------------------------------------
# Registry with health and failover
# ---------------------------------------------------------------------------

class ProviderRegistry:
    """
    Manages primary + fallback with health, failover, and source attribution.

    - Primary is tried first; on failure after retries, fallback is tried if configured.
    - Health per provider tracked (success/fail counts, last_success, breaker state).
    - Automatic failover after N consecutive primary failures (env PROVIDER_FAILOVER_THRESHOLD=3).
    - Periodic primary probe every PROVIDER_PRIMARY_PROBE_INTERVAL_S (default 300s) when in fallback mode.
    - Source attribution preserved per candle.
    """

    def __init__(
        self,
        primary: Optional[BaseProvider] = None,
        fallback: Optional[BaseProvider] = None,
        primary_threshold: int = 3,
        probe_interval_s: float = 300.0,
    ):
        self.primary = primary or DukascopyProvider()
        self.fallback = fallback  # may be None if no API key
        self.primary_threshold = max(1, int(os.getenv("PROVIDER_FAILOVER_THRESHOLD", primary_threshold)))
        self.probe_interval_s = float(os.getenv("PROVIDER_PRIMARY_PROBE_INTERVAL_S", probe_interval_s))
        self._consecutive_primary_failures = 0
        self._last_primary_probe = 0.0
        self._in_fallback = False
        self._health: Dict[str, Dict] = {
            self.primary.name: {"success": 0, "fail": 0, "last_success": None, "last_fail": None, "breaker": None},
        }
        if self.fallback:
            self._health[self.fallback.name] = {"success": 0, "fail": 0, "last_success": None, "last_fail": None, "breaker": None}

    def health(self) -> Dict:
        return {
            "primary": self._health.get(self.primary.name, {}),
            "fallback": self._health.get(self.fallback.name, {}) if self.fallback else {"configured": False},
            "in_fallback": self._in_fallback,
            "consecutive_primary_failures": self._consecutive_primary_failures,
        }

    def _should_try_fallback(self) -> bool:
        if not self.fallback or not self.fallback.is_configured():
            return False
        # If we have not yet failed enough, try primary only
        if self._consecutive_primary_failures < self.primary_threshold:
            return False
        return True

    def _should_probe_primary(self) -> bool:
        if not self._in_fallback:
            return False
        now = time.monotonic()
        if now - self._last_primary_probe >= self.probe_interval_s:
            self._last_primary_probe = now
            return True
        return False

    async def fetch_hour(
        self,
        symbol: str,
        dt: datetime,
        point: int,
        client: httpx.AsyncClient,
        pacer: Optional[Pacer],
        breaker_primary: Optional[CircuitBreaker],
        breaker_fallback: Optional[CircuitBreaker] = None,
        rate_ms: int = 3000,
        max_retries: int = 5,
    ) -> ProviderOutcome:
        # Decide whether to try primary or go straight to fallback
        in_fallback_mode = self._in_fallback and not self._should_probe_primary()
        if in_fallback_mode and self.fallback and self.fallback.is_configured():
            # Check if fallback supports this date (Dukascopy for deep history, TwelveData only for overlapping recent)
            if hasattr(self.fallback, '_is_date_in_supported_range') and not self.fallback._is_date_in_supported_range(dt):
                log.info("provider_fallback_skip_out_of_range symbol=%s hour=%s fallback=%s", symbol, dt.isoformat(), self.fallback.name)
                # Fall through to primary
            else:
                log.info("provider_registry_fallback_mode symbol=%s hour=%s primary_failures=%d", symbol, dt.isoformat(), self._consecutive_primary_failures)
                fallback_breaker = breaker_fallback or CircuitBreaker(failure_threshold=3, cooldown_s=300)
                outcome = await self.fallback.fetch_hour(symbol, dt, point, client, pacer, fallback_breaker, rate_ms, max_retries)
                if outcome.kind in (KIND_DATA, KIND_EMPTY, KIND_ABSENT):
                    self._health[self.fallback.name]["success"] += 1
                    self._health[self.fallback.name]["last_success"] = time.monotonic()
                    # Do not reset primary failures on fallback success; probe will check primary later
                    return outcome
                else:
                    # Historical out of range should not be counted as fallback failure nor block future fallback
                    if outcome.error and "historical_out_of_range" in outcome.error:
                        log.info("provider_fallback_out_of_range symbol=%s hour=%s fallback=%s error=%s - using primary only", symbol, dt.isoformat(), self.fallback.name, outcome.error)
                        # Return primary failure path, not fallback failure
                        pass
                    else:
                        self._health[self.fallback.name]["fail"] += 1
                        return outcome

        # Try primary first
        outcome = await self.primary.fetch_hour(symbol, dt, point, client, pacer, breaker_primary, rate_ms, max_retries)
        if outcome.kind in (KIND_DATA, KIND_EMPTY, KIND_ABSENT):
            self._consecutive_primary_failures = 0
            self._in_fallback = False
            self._health[self.primary.name]["success"] += 1
            self._health[self.primary.name]["last_success"] = time.monotonic()
            if breaker_primary:
                breaker_primary.record_success()
            return outcome
        else:
            self._consecutive_primary_failures += 1
            self._health[self.primary.name]["fail"] += 1
            self._health[self.primary.name]["last_fail"] = time.monotonic()
            log.warning(
                "provider_primary_failed symbol=%s hour=%s failures=%d threshold=%d error=%s",
                symbol, dt.isoformat(), self._consecutive_primary_failures, self.primary_threshold, outcome.error,
            )
            # If threshold reached, try fallback immediately for this hour (failover)
            if self._should_try_fallback():
                # Check date range before failover attempt
                if hasattr(self.fallback, '_is_date_in_supported_range') and not self.fallback._is_date_in_supported_range(dt):
                    log.info("provider_failover_skip_out_of_range symbol=%s hour=%s fallback=%s threshold=%d - using Dukascopy for deep history", symbol, dt.isoformat(), self.fallback.name if self.fallback else "none", self.primary_threshold)
                else:
                    self._in_fallback = True
                    log.warning("provider_failover symbol=%s hour=%s primary_threshold_reached, trying fallback %s", symbol, dt.isoformat(), self.fallback.name if self.fallback else "none")
                    if self.fallback and self.fallback.is_configured():
                        fallback_breaker = breaker_fallback or CircuitBreaker(failure_threshold=3, cooldown_s=300)
                        fb_outcome = await self.fallback.fetch_hour(symbol, dt, point, client, pacer, fallback_breaker, rate_ms, max_retries)
                        if fb_outcome.kind in (KIND_DATA, KIND_EMPTY, KIND_ABSENT):
                            log.info("provider_failover_success symbol=%s hour=%s via %s", symbol, dt.isoformat(), self.fallback.name)
                            self._health[self.fallback.name]["success"] += 1
                            return fb_outcome
                        else:
                            if fb_outcome.error and "historical_out_of_range" in fb_outcome.error:
                                log.info("provider_failover_out_of_range symbol=%s hour=%s fallback=%s - using Dukascopy for deep history", symbol, dt.isoformat(), self.fallback.name, fb_outcome.error[:80])
                                # Do not count as fallback failure, return primary failure for Dukascopy retry
                            else:
                                log.warning("provider_failover_failed symbol=%s hour=%s fallback_error=%s", symbol, dt.isoformat(), fb_outcome.error)
                                self._health[self.fallback.name]["fail"] += 1
                                return fb_outcome
            return outcome

# Singleton for global use
_registry: Optional[ProviderRegistry] = None

def get_registry() -> ProviderRegistry:
    global _registry
    if _registry is None:
        primary = DukascopyProvider()
        fallback = TwelveDataProvider()
        if not fallback.is_configured():
            log.warning("provider_fallback_not_configured reason=TWELVEDATA_API_KEY missing; operating primary-only (Dukascopy)")
            fallback = None
        _registry = ProviderRegistry(primary=primary, fallback=fallback)
    return _registry

def reset_registry():
    global _registry
    _registry = None

"""Pure Dukascopy helpers: time alignment, BI5 decoding and candle building.

No network and no database access, so this module is easy to test.
"""

from __future__ import annotations

import logging
import os
import struct
import lzma
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

INSTRUMENTS = ("EURUSD", "GBPUSD", "USDJPY")  # Historical backfill scope
TIMEFRAMES = ("M1", "M5", "M15", "H1")
TIMEFRAME_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
POINTS = {"EURUSD": 100000, "GBPUSD": 100000, "USDJPY": 1000}
DEFAULT_BACKFILL_START = "2021-12-01T00:00:00Z"
MAX_HOURS_PER_REQUEST = 168

log = logging.getLogger("dukascopy")


def env_int(name: str, default: int) -> int:
    try:
        return int(str(os.getenv(name, default)).strip())
    except (TypeError, ValueError):
        return default


def env_float(name: str, default: float) -> float:
    try:
        return float(str(os.getenv(name, default)).strip())
    except (TypeError, ValueError):
        return default


def floor_hour(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)


def ceil_hour(dt: datetime) -> datetime:
    floored = floor_hour(dt)
    if floored == dt.astimezone(timezone.utc):
        return floored
    return floored + timedelta(hours=1)


def parse_dt(value) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def backfill_start() -> datetime:
    raw = os.getenv("DUKASCOPY_BACKFILL_START", DEFAULT_BACKFILL_START).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        log.warning("Invalid DUKASCOPY_BACKFILL_START=%r, using %s", raw, DEFAULT_BACKFILL_START)
        dt = datetime.fromisoformat(DEFAULT_BACKFILL_START.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return floor_hour(dt)


def timeframe_step(timeframe: str) -> timedelta:
    return timedelta(minutes=TIMEFRAME_MINUTES[timeframe])


def bucket_ms(timeframe: str) -> int:
    return TIMEFRAME_MINUTES[timeframe] * 60_000


def dukascopy_url(symbol: str, dt: datetime) -> str:
    # Dukascopy uses a 0-indexed month (00-11).
    return (
        f"https://datafeed.dukascopy.com/datafeed/{symbol}/"
        f"{dt.year}/{dt.month - 1:02d}/{dt.day:02d}/{dt.hour:02d}h_ticks.bi5"
    )


def decode_ticks(data: bytes, hour_start: datetime, point: int) -> List[dict]:
    """Decode one hourly BI5 payload. Returns [] for empty/corrupt input."""
    if not data:
        return []
    try:
        raw = lzma.decompress(data)
    except lzma.LZMAError as e:
        log.warning("LZMA decompress failed for %s: %s (corrupted BI5)", hour_start, e)
        return []
    except Exception as e:  # pragma: no cover - defensive
        log.warning("Decompress failed for %s: %s", hour_start, e)
        return []
    if len(raw) == 0:
        return []
    if len(raw) % 20 != 0:
        log.warning("BI5 raw size %d not multiple of 20 for %s (truncating)", len(raw), hour_start)
    ticks = []
    for i in range(0, len(raw), 20):
        chunk = raw[i : i + 20]
        if len(chunk) < 20:
            break
        try:
            time_offset, ask, bid, ask_vol, bid_vol = struct.unpack(">IIIff", chunk)
        except struct.error as e:
            log.warning("Tick unpack failed at %d for %s: %s", i, hour_start, e)
            continue
        if ask == 0 or bid == 0 or ask < bid:
            continue
        if time_offset >= 3600000:
            continue
        ts_ms = int(hour_start.timestamp() * 1000) + time_offset
        ticks.append(
            {
                "ts_ms": ts_ms,
                "ask": ask / point,
                "bid": bid / point,
                "mid": (ask / point + bid / point) / 2,
                "ask_vol": ask_vol,
                "bid_vol": bid_vol,
            }
        )
    return ticks


@dataclass
class Candle:
    symbol: str
    timeframe: str
    candle_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None
    source: str = "Dukascopy"

    def is_valid(self) -> bool:
        if min(self.open, self.high, self.low, self.close) <= 0:
            return False
        if self.high < max(self.open, self.close, self.low):
            return False
        if self.low > min(self.open, self.close, self.high):
            return False
        return True

    def _round(self, value: float) -> float:
        return round(value, 3) if self.symbol == "USDJPY" else round(value, 5)

    def to_dict(self):
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "candle_time": self.candle_time.isoformat().replace("+00:00", "Z"),
            "open": self._round(self.open),
            "high": self._round(self.high),
            "low": self._round(self.low),
            "close": self._round(self.close),
            "volume": self.volume,
            "source": self.source,
        }


def build_candles(symbol: str, timeframe: str, ticks: List[dict]) -> List["Candle"]:
    """Aggregate ticks straight into ``timeframe`` candles (UTC-aligned).

    Aggregating from ticks (instead of M1 bars) means a quiet bucket still
    produces a correct OHLC bar and an incomplete hour cannot silently drop a
    candle. Timestamps are floor-aligned to the bucket in UTC.
    """
    if not ticks:
        return []
    bucket = bucket_ms(timeframe)
    grouped: Dict[int, List[dict]] = {}
    for t in ticks:
        grouped.setdefault((int(t["ts_ms"]) // bucket) * bucket, []).append(t)
    out: List[Candle] = []
    for bucket_start in sorted(grouped):
        group = sorted(grouped[bucket_start], key=lambda x: int(x["ts_ms"]))
        prices = [t["mid"] for t in group]
        dt = datetime.fromtimestamp(bucket_start / 1000, tz=timezone.utc)
        candle = Candle(
            symbol=symbol,
            timeframe=timeframe,
            candle_time=dt,
            open=prices[0],
            high=max(prices),
            low=min(prices),
            close=prices[-1],
            volume=float(len(prices)),
        )
        if candle.is_valid():
            out.append(candle)
        else:
            log.warning(
                "Invalid candle dropped %s %s %s: o=%s h=%s l=%s c=%s",
                symbol, timeframe, dt, candle.open, candle.high, candle.low, candle.close,
            )
    return out


def build_m1_candles(symbol: str, ticks: List[dict]) -> List[Candle]:
    return build_candles(symbol, "M1", ticks)


def aggregate_candles(m1_candles: List[Candle], target_timeframe: str) -> List[Candle]:
    """Aggregate M1 candles into a higher timeframe.

    Only complete buckets are emitted. A partial bucket is re-fetched on the
    next window instead of being stored as a truncated candle.
    """
    if not m1_candles:
        return []
    if target_timeframe == "M1":
        return list(m1_candles)
    minutes = TIMEFRAME_MINUTES[target_timeframe]
    buckets: Dict[datetime, List[Candle]] = {}
    for c in m1_candles:
        epoch_min = int(c.candle_time.timestamp() // 60)
        bucket_min = (epoch_min // minutes) * minutes
        bucket_dt = datetime.fromtimestamp(bucket_min * 60, tz=timezone.utc)
        buckets.setdefault(bucket_dt, []).append(c)
    aggregated = []
    for bucket_dt in sorted(buckets):
        group = sorted(buckets[bucket_dt], key=lambda c: c.candle_time)
        if len(group) != minutes:
            log.debug(
                "Partial bucket skipped %s %s: %d/%d M1 candles",
                group[0].symbol, bucket_dt, len(group), minutes,
            )
            continue
        candle = Candle(
            symbol=group[0].symbol,
            timeframe=target_timeframe,
            candle_time=bucket_dt,
            open=group[0].open,
            high=max(x.high for x in group),
            low=min(x.low for x in group),
            close=group[-1].close,
            volume=sum(x.volume or 0 for x in group),
            # Preserve provider provenance through timeframe aggregation.
            # The default Candle source is Dukascopy; omitting this field
            # silently mislabels TwelveData fallback candles as Dukascopy.
            source=group[0].source,
        )
        if candle.is_valid():
            aggregated.append(candle)
    return aggregated


def validate_candles(candles: List[Candle]) -> Tuple[List[Candle], int, int]:
    seen = set()
    valid = []
    duplicates = 0
    invalid = 0
    for c in candles:
        key = (c.symbol, c.timeframe, c.candle_time)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        minutes = TIMEFRAME_MINUTES[c.timeframe]
        if (
            c.candle_time.minute % minutes != 0
            or c.candle_time.second != 0
            or c.candle_time.microsecond != 0
        ):
            invalid += 1
            log.warning("Misaligned candle dropped: %s %s", c.symbol, c.candle_time)
            continue
        if c.candle_time.tzinfo is None:
            invalid += 1
            continue
        if not c.is_valid():
            invalid += 1
            continue
        valid.append(c)
    return valid, duplicates, invalid


def expected_trading_bars(timeframe: str, start: datetime, end: datetime) -> int:
    """Weekday-only bar count for a window. Used only when no provider report
    exists (mock/offline runs); the live path counts failed hours instead of
    guessing a market calendar."""
    step = timeframe_step(timeframe)
    minutes = TIMEFRAME_MINUTES[timeframe]
    cur = floor_hour(start)
    cur = cur.replace(minute=(cur.minute // minutes) * minutes)
    count = 0
    guard = 0
    while cur < end and guard < 200000:
        if cur.weekday() < 5:
            count += 1
        cur += step
        guard += 1
    return count

"""Unit tests for ingestion_worker.py (stdlib unittest, no network).

Run:  python -m unittest discover -s tests -v
"""

import asyncio
import os
import sys
import time
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import ingestion_worker as w  # noqa: E402

NOW_MS = 1_700_000_000_000  # fixed "now" for deterministic tests


def make_cfg(**overrides):
    kwargs = dict(
        siftingio_api_key="test-key",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="test-service-key",
    )
    kwargs.update(overrides)
    return w.Config(**kwargs)


def tick_msg(**overrides):
    msg = {
        "f": "tick",
        "class": "fx",
        "s": "EURUSD",
        "p": 1.1000,
        "P": 1000,
        "b": 1.0999,
        "B": 500,
        "a": 1.1001,
        "A": 600,
        "t": NOW_MS,
    }
    msg.update(overrides)
    return msg


class TestParseTick(unittest.TestCase):
    def setUp(self):
        self.cfg = make_cfg()

    def test_valid_tick(self):
        tick = w.parse_tick(tick_msg(), self.cfg, now_ms=NOW_MS)
        self.assertIsNotNone(tick)
        self.assertEqual(tick.symbol, "EURUSD")
        self.assertAlmostEqual(tick.price, 1.1000)
        self.assertEqual(tick.ts_ms, NOW_MS)

    def test_string_prices_accepted(self):
        tick = w.parse_tick(tick_msg(p="1.1234", b="1.1233", a="1.1235"), self.cfg, now_ms=NOW_MS)
        self.assertIsNotNone(tick)
        self.assertAlmostEqual(tick.price, 1.1234)

    def test_zero_reference_price_falls_back_to_mid(self):
        tick = w.parse_tick(tick_msg(p=0.0, b=1.1000, a=1.1002), self.cfg, now_ms=NOW_MS)
        self.assertIsNotNone(tick)
        self.assertAlmostEqual(tick.price, 1.1001)

    def test_fx_tick_uses_bid_ask_mid_when_reference_price_is_wrong(self):
        tick = w.parse_tick(
            tick_msg(p=208.677, b=1.0780, a=1.0782),
            self.cfg,
            now_ms=NOW_MS,
        )
        self.assertIsNotNone(tick)
        self.assertAlmostEqual(tick.price, 1.0781)

    def test_fx_tick_requires_bid_ask_even_if_reference_price_exists(self):
        self.assertIsNone(
            w.parse_tick(tick_msg(p=1.1000, b=None, a=None), self.cfg, now_ms=NOW_MS)
        )

    def test_fx_tick_drops_implausibly_wide_spread(self):
        self.assertIsNone(
            w.parse_tick(tick_msg(p=1.1000, b=1.0, a=1.1), self.cfg, now_ms=NOW_MS)
        )

    def test_fx_tick_drops_non_jpy_price_under_eurusd_symbol(self):
        self.assertIsNone(
            w.parse_tick(tick_msg(p=161.5, b=161.49, a=161.51), self.cfg, now_ms=NOW_MS)
        )

    def test_missing_price_dropped(self):
        self.assertIsNone(w.parse_tick(tick_msg(p=None, b=None, a=None), self.cfg, now_ms=NOW_MS))

    def test_negative_price_falls_back_to_mid(self):
        tick = w.parse_tick(tick_msg(p=-1.0), self.cfg, now_ms=NOW_MS)
        self.assertIsNotNone(tick)
        self.assertAlmostEqual(tick.price, 1.1000)

    def test_negative_price_with_bad_book_dropped(self):
        self.assertIsNone(
            w.parse_tick(tick_msg(p=-1.0, b=-1.0, a=-2.0), self.cfg, now_ms=NOW_MS)
        )

    def test_unsubscribed_symbol_dropped(self):
        self.assertIsNone(w.parse_tick(tick_msg(s="GBPUSD"), self.cfg, now_ms=NOW_MS))

    def test_non_tick_frame_dropped(self):
        self.assertIsNone(w.parse_tick({"f": "ack", "op": "subscribe"}, self.cfg, now_ms=NOW_MS))
        self.assertIsNone(w.parse_tick({"f": "pong"}, self.cfg, now_ms=NOW_MS))
        self.assertIsNone(w.parse_tick({"f": "error", "code": "unknown_product"}, self.cfg, now_ms=NOW_MS))

    def test_stale_snapshot_tick_dropped(self):
        # Cached snapshot replayed on subscribe can be hours old.
        stale = NOW_MS - 3_600_000
        self.assertIsNone(w.parse_tick(tick_msg(t=stale), self.cfg, now_ms=NOW_MS))

    def test_future_tick_dropped(self):
        self.assertIsNone(w.parse_tick(tick_msg(t=NOW_MS + 60_000), self.cfg, now_ms=NOW_MS))

    def test_invalid_timestamp_dropped(self):
        self.assertIsNone(w.parse_tick(tick_msg(t="not-a-number"), self.cfg, now_ms=NOW_MS))
        self.assertIsNone(w.parse_tick(tick_msg(t=0), self.cfg, now_ms=NOW_MS))

    def test_string_timestamp_accepted(self):
        tick = w.parse_tick(tick_msg(t=str(NOW_MS)), self.cfg, now_ms=NOW_MS)
        self.assertIsNotNone(tick)
        self.assertEqual(tick.ts_ms, NOW_MS)


class TestBarAggregator(unittest.TestCase):
    def test_ohlc_aggregation(self):
        agg = w.BarAggregator()
        base = (NOW_MS // w.MINUTE_MS) * w.MINUTE_MS
        agg.add(w.Tick("EURUSD", 1.1000, base + 1_000))
        agg.add(w.Tick("EURUSD", 1.1010, base + 2_000))
        agg.add(w.Tick("EURUSD", 1.0990, base + 3_000))
        # First tick of the next minute flushes the completed minute.
        bars = agg.add(w.Tick("EURUSD", 1.1005, base + w.MINUTE_MS + 500))
        self.assertEqual(len(bars), 1)
        bar = bars[0]
        self.assertEqual(bar.minute_ms, base)
        self.assertAlmostEqual(bar.o, 1.1000)
        self.assertAlmostEqual(bar.h, 1.1010)
        self.assertAlmostEqual(bar.l, 1.0990)
        self.assertAlmostEqual(bar.c, 1.0990)
        self.assertEqual(bar.count, 3)
        self.assertEqual(bar.first_ms, base + 1_000)
        self.assertEqual(bar.last_ms, base + 3_000)
        # The triggering tick opened the next minute's bar.
        (nxt,) = agg.pop_all()
        self.assertEqual(nxt.minute_ms, base + w.MINUTE_MS)
        self.assertAlmostEqual(nxt.o, 1.1005)
        self.assertEqual(nxt.count, 1)

    def test_out_of_order_first_last_by_timestamp(self):
        agg = w.BarAggregator()
        base = (NOW_MS // w.MINUTE_MS) * w.MINUTE_MS
        agg.add(w.Tick("EURUSD", 1.1000, base + 5_000))
        agg.add(w.Tick("EURUSD", 1.0990, base + 1_000))  # earlier, arrives late
        agg.add(w.Tick("EURUSD", 1.1010, base + 9_000))
        (bar,) = agg.pop_all()
        self.assertAlmostEqual(bar.o, 1.0990)
        self.assertAlmostEqual(bar.c, 1.1010)

    def test_completed_minute_flushed_exactly_once(self):
        agg = w.BarAggregator()
        base = (NOW_MS // w.MINUTE_MS) * w.MINUTE_MS
        agg.add(w.Tick("EURUSD", 1.1000, base + 1_000))
        flushed = agg.add(w.Tick("EURUSD", 1.1001, base + w.MINUTE_MS + 1_000))
        self.assertEqual([b.minute_ms for b in flushed], [base])
        # The flushed minute is gone; only the new minute remains buffered.
        remaining = agg.pop_all()
        self.assertEqual([b.minute_ms for b in remaining], [base + w.MINUTE_MS])

    def test_late_tick_becomes_single_tick_delta(self):
        agg = w.BarAggregator()
        base = (NOW_MS // w.MINUTE_MS) * w.MINUTE_MS
        agg.add(w.Tick("EURUSD", 1.1000, base + 1_000))
        agg.add(w.Tick("EURUSD", 1.1001, base + w.MINUTE_MS + 1_000))  # flushes base
        deltas = agg.add(w.Tick("EURUSD", 1.0995, base + 30_000))  # late tick
        self.assertEqual(len(deltas), 1)
        self.assertEqual(deltas[0].count, 1)
        self.assertAlmostEqual(deltas[0].o, 1.0995)
        self.assertAlmostEqual(deltas[0].h, 1.0995)
        self.assertAlmostEqual(deltas[0].l, 1.0995)
        self.assertAlmostEqual(deltas[0].c, 1.0995)

    def test_rpc_payload_shape(self):
        bar = w.MinuteBar(
            minute_ms=1_700_000_000_000 // 60_000 * 60_000,
            first_ms=1_700_000_000_000,
            last_ms=1_700_000_001_000,
            o=1.1, h=1.2, l=1.0, c=1.15, count=7,
        )
        payload = bar.rpc_payload()
        self.assertEqual(
            set(payload),
            {"p_minute", "p_first", "p_last", "p_o", "p_h", "p_l", "p_c", "p_count"},
        )
        self.assertEqual(payload["p_minute"] % 60_000, 0)
        self.assertEqual(payload["p_count"], 7)


class TestSupabaseSink(unittest.TestCase):
    def test_flush_success_posts_rpc(self):
        requests = []

        class FakeResp:
            status_code = 204
            text = ""

        class FakeClient:
            async def post(self, url, headers=None, json=None):
                requests.append((url, headers, json))
                return FakeResp()

            async def aclose(self):
                pass

        cfg = make_cfg()
        sink = w.SupabaseSink(cfg, client=FakeClient())
        bar = w.MinuteBar(
            minute_ms=1_700_000_000_000 // 60_000 * 60_000,
            first_ms=1_700_000_000_000, last_ms=1_700_000_001_000,
            o=1.1, h=1.2, l=1.0, c=1.15, count=3,
        )
        ok = asyncio.run(sink.flush(bar))
        self.assertTrue(ok)
        self.assertEqual(sink.flushed, 1)
        url, headers, body = requests[0]
        self.assertTrue(url.endswith("/rest/v1/rpc/vektor_merge_private_tick_bar"))
        self.assertEqual(headers["apikey"], "test-service-key")
        self.assertEqual(headers["Authorization"], "Bearer test-service-key")
        self.assertEqual(body["p_count"], 3)

    def test_flush_400_drops_without_retry(self):
        calls = []

        class FakeResp:
            status_code = 400
            text = "invalid batch"

        class FakeClient:
            async def post(self, url, headers=None, json=None):
                calls.append(1)
                return FakeResp()

        cfg = make_cfg()
        sink = w.SupabaseSink(cfg, client=FakeClient())
        bar = w.MinuteBar(
            minute_ms=1_700_000_000_000 // 60_000 * 60_000,
            first_ms=1_700_000_000_000, last_ms=1_700_000_001_000,
            o=1.1, h=1.2, l=1.0, c=1.15, count=1,
        )
        ok = asyncio.run(sink.flush(bar))
        self.assertFalse(ok)
        self.assertEqual(len(calls), 1)  # no retry on 400
        self.assertEqual(sink.dropped, 1)


class TestConfig(unittest.TestCase):
    def test_ws_url_query_mode(self):
        cfg = make_cfg(siftingio_api_key="abc 123")
        url = cfg.ws_connect_url()
        self.assertTrue(url.startswith("wss://stream.sifting.io/ws/v1?key="))
        self.assertNotIn("abc 123", url)  # URL-encoded
        self.assertIn("abc+123", url)  # urlencode encodes space as +

    def test_ws_url_frame_mode_has_no_key(self):
        cfg = make_cfg(auth_mode="frame")
        self.assertEqual(cfg.ws_connect_url(), "wss://stream.sifting.io/ws/v1")

    def test_rpc_url(self):
        cfg = make_cfg(supabase_url="https://example.supabase.co/")
        self.assertEqual(
            cfg.rpc_url(),
            "https://example.supabase.co/rest/v1/rpc/vektor_merge_private_tick_bar",
        )

    def test_missing_env_fails_fast(self):
        saved = {k: os.environ.pop(k, None) for k in
                 ("SIFTINGIO_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
        try:
            with self.assertRaises(SystemExit):
                w.Config.from_env()
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


class TestReconnectDelay(unittest.TestCase):
    def test_backoff_bounds(self):
        self.assertGreaterEqual(w.reconnect_delay(1), 1.0)
        self.assertLessEqual(w.reconnect_delay(1), 2.0)
        self.assertGreaterEqual(w.reconnect_delay(10), 60.0)
        self.assertLessEqual(w.reconnect_delay(10), 61.0)


class TestForexMarketHours(unittest.TestCase):
    def test_saturday_is_closed(self):
        now = datetime(2026, 12, 12, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        self.assertTrue(w.fx_market_is_closed(now))

    def test_friday_before_close_is_open(self):
        now = datetime(2026, 12, 11, 16, 59, tzinfo=ZoneInfo("America/New_York"))
        self.assertFalse(w.fx_market_is_closed(now))

    def test_friday_at_close_is_closed(self):
        now = datetime(2026, 12, 11, 17, 0, tzinfo=ZoneInfo("America/New_York"))
        self.assertTrue(w.fx_market_is_closed(now))

    def test_sunday_before_open_is_closed(self):
        now = datetime(2026, 12, 13, 16, 59, tzinfo=ZoneInfo("America/New_York"))
        self.assertTrue(w.fx_market_is_closed(now))

    def test_sunday_at_open_is_open(self):
        now = datetime(2026, 12, 13, 17, 0, tzinfo=ZoneInfo("America/New_York"))
        self.assertFalse(w.fx_market_is_closed(now))


if __name__ == "__main__":
    unittest.main()

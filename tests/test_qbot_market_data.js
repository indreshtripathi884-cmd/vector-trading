'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const MarketData = require('../source/site/market-data.js');

const MINUTE = 60_000;
const BASE = Date.parse('2026-01-01T00:00:00.000Z');

function fixtureCandles(count = 100) {
  const candles = [];
  for (let index = 0; index < count; index += 1) {
    const close = 1.1 + index * 0.00001 + Math.sin(index / 7) * 0.00003;
    const open = close - Math.sin(index / 3) * 0.000015;
    candles.push({
      symbol: 'EURUSD',
      candle_time: new Date(BASE + index * MINUTE).toISOString(),
      time: BASE + index * MINUTE,
      open,
      high: Math.max(open, close) + 0.00002,
      low: Math.min(open, close) - 0.00002,
      close,
      volume: 12,
      source: 'TwelveData'
    });
  }
  return candles;
}

function fixturePayload(count = 100) {
  const candles = fixtureCandles(count);
  return {
    symbol: 'EUR/USD',
    candles,
    latest_at: candles.at(-1).candle_time,
    stale: false,
    source: 'TwelveData'
  };
}

test('accepts fresh, ordered candles with matching source and pair attribution', () => {
  const payload = fixturePayload();
  const now = BASE + (payload.candles.length - 1) * MINUTE + MINUTE;
  const result = MarketData.validateMarketPayload(payload, 'EUR/USD', now, 120);

  assert.equal(result.source, 'TwelveData');
  assert.equal(result.candles.length, 100);
  assert.equal(result.ageMs, MINUTE);
  assert.ok(Number.isFinite(result.candles.at(-1).e));
  assert.ok(Number.isFinite(result.candles.at(-1).f));
  const revised = fixturePayload();
  revised.candles[25].close += 0.00001;
  const revisedResult = MarketData.validateMarketPayload(revised, 'EUR/USD', now, 120);
  assert.notEqual(result.fingerprint, revisedResult.fingerprint);
});

test('validates the authenticated Supabase market contract against readiness before exposing stored candles', () => {
  const rawCandles = fixtureCandles();
  const payload = {
    symbol: 'EUR/USD',
    available: true,
    source: 'TwelveData',
    candles: rawCandles.map(({ symbol, ...candle }) => candle)
  };
  const status = {
    readiness: {
      market_data: 'FRESH',
      newest_candle: rawCandles.at(-1).candle_time,
      active_models: 0,
      prediction_engine: 'NOT READY'
    },
    provider: { ai: 'CATALOG VERIFIED; INFERENCE UNVERIFIED' },
    engine_active: false
  };
  const now = BASE + rawCandles.length * MINUTE;
  const data = MarketData.validateAuthenticatedMarketPayload(payload, 'EUR/USD', status, now, 120, true);

  assert.equal(data.source, 'TwelveData');
  assert.equal(data.candles.length, rawCandles.length);
  assert.equal(data.readiness.market_data, 'FRESH');
  assert.equal(data.activeModels, 0);
  assert.equal(data.predictionEngine, 'NOT READY');
  assert.equal(data.inferenceVerified, false);
  assert.equal(data.ageMs, MINUTE);

  assert.throws(() => MarketData.validateAuthenticatedMarketPayload(payload, 'EUR/USD', {
    ...status,
    readiness: { ...status.readiness, market_data: 'STALE' }
  }, now, 120), { code: 'STALE_MARKET_DATA' });

  assert.throws(() => MarketData.validateAuthenticatedMarketPayload(payload, 'EUR/USD', {
    ...status,
    readiness: { ...status.readiness, newest_candle: new Date(now - 2 * MINUTE).toISOString() }
  }, now, 120, true), { code: 'LATEST_TIMESTAMP_MISMATCH' });

  assert.throws(() => MarketData.validateAuthenticatedMarketPayload({ ...payload, source: 'unknown' }, 'EUR/USD', status, now, 120), {
    code: 'UNVERIFIED_SOURCE'
  });
});

test('withholds Twelve Data prices unless display rights are explicitly configured', () => {
  const rawCandles = fixtureCandles();
  const payload = {
    symbol: 'EUR/USD',
    available: true,
    source: 'Twelve Data',
    candles: rawCandles.map(candle => ({ ...candle, source: 'Twelve Data' }))
  };
  const status = {
    readiness: {
      market_data: 'FRESH',
      newest_candle: rawCandles.at(-1).candle_time,
      active_models: 0,
      prediction_engine: 'NOT READY'
    }
  };
  const now = BASE + rawCandles.length * MINUTE;
  assert.throws(() => MarketData.validateAuthenticatedMarketPayload(payload, 'EUR/USD', status, now, 120), {
    code: 'DISPLAY_LICENSE_UNVERIFIED'
  });
  assert.equal(MarketData.validateAuthenticatedMarketPayload(payload, 'EUR/USD', status, now, 120, true).source, 'Twelve Data');
});

test('fails closed when API marks the candles stale or omits the freshness flag', () => {
  const stale = fixturePayload();
  stale.stale = true;
  assert.throws(() => MarketData.validateMarketPayload(stale, 'EUR/USD', BASE + 100 * MINUTE), {
    code: 'STALE_MARKET_DATA'
  });

  const unknownFreshness = fixturePayload();
  delete unknownFreshness.stale;
  assert.throws(() => MarketData.validateMarketPayload(unknownFreshness, 'EUR/USD', BASE + 100 * MINUTE), {
    code: 'STALE_MARKET_DATA'
  });
});

test('fails closed on a fresh-looking but cross-contaminated EUR/USD OHLC bar', () => {
  const payload = fixturePayload();
  Object.assign(payload.candles[4], {
    open: 161.415,
    high: 161.420,
    low: 1.07869,
    close: 161.418
  });
  const now = BASE + (payload.candles.length - 1) * MINUTE + MINUTE;
  assert.throws(() => MarketData.validateMarketPayload(payload, 'EUR/USD', now, 120), {
    code: 'PAIR_PRICE_BAND'
  });
});

test('rejects a wide but in-band one-minute OHLC bar and non-UTC timestamps', () => {
  const wideRange = fixturePayload();
  Object.assign(wideRange.candles[4], { open: 1.1, high: 1.2, low: 0.8, close: 1.1 });
  const now = BASE + (wideRange.candles.length - 1) * MINUTE + MINUTE;
  assert.throws(() => MarketData.validateMarketPayload(wideRange, 'EUR/USD', now, 120), {
    code: 'OHLC_RANGE_ANOMALY'
  });

  const localTimestamp = fixturePayload();
  localTimestamp.candles[0].candle_time = localTimestamp.candles[0].candle_time.replace(/Z$/, '');
  assert.throws(() => MarketData.validateMarketPayload(localTimestamp, 'EUR/USD', now, 120), {
    code: 'INVALID_TIMESTAMP'
  });
});

test('only validates the currency pairs with configured price sanity bands', () => {
  const payload = fixturePayload();
  payload.symbol = 'AUD/USD';
  for (const candle of payload.candles) candle.symbol = 'AUD/USD';
  const now = BASE + (payload.candles.length - 1) * MINUTE + MINUTE;
  assert.throws(() => MarketData.validateMarketPayload(payload, 'AUD/USD', now, 120), {
    code: 'UNSUPPORTED_SYMBOL'
  });
});

test('requires fresh backend health and provider verification for each source label', () => {
  const now = BASE + 100 * MINUTE + 30_000;
  const siftingHealth = {
    status: 'ok',
    database: 'connected',
    market: {
      symbol: 'EUR/USD',
      source: 'SiftingIO tick mid',
      freshness: 'LIVE',
      last_candle_at: new Date(now - 90_000).toISOString(),
      age_seconds: 90
    }
  };
  assert.equal(
    MarketData.verifySourceHealth('SiftingIO tick mid', 'EUR/USD', siftingHealth, now, 120, now).providerAuthenticated,
    false
  );
  assert.throws(() => MarketData.verifySourceHealth('SiftingIO tick mid', 'GBP/USD', siftingHealth, now, 120, now), {
    code: 'SOURCE_NOT_VERIFIED'
  });

  const providerHealth = {
    status: 'ok',
    database: 'connected',
    providers: [{
      provider: 'TwelveData', status: 'UNVERIFIED', verified: false,
      checked_at: new Date(now).toISOString(), last_success: new Date(now).toISOString()
    }]
  };
  assert.throws(() => MarketData.verifySourceHealth('TwelveData', 'GBP/USD', providerHealth, now, 120, now), {
    code: 'PROVIDER_UNVERIFIED'
  });
  providerHealth.providers[0] = {
    provider: 'TwelveData', status: 'HEALTHY', verified: true,
    checked_at: new Date(now).toISOString(), last_success: new Date(now).toISOString()
  };
  assert.equal(
    MarketData.verifySourceHealth('TwelveData', 'GBP/USD', providerHealth, now, 120, now).providerStatusVerified,
    true
  );
  assert.throws(() => MarketData.verifySourceHealth('TwelveData', 'GBP/USD', providerHealth, now + 121_000, 120, now), {
    code: 'HEALTH_STALE'
  });
  const later = now + 121_000;
  assert.throws(() => MarketData.verifySourceHealth('TwelveData', 'GBP/USD', providerHealth, later, 120, later), {
    code: 'PROVIDER_UNVERIFIED'
  });
});

test('rejects rows with mixed source labels rather than normalizing provider names', () => {
  const payload = fixturePayload();
  payload.candles[20].source = 'Twelve Data';
  const now = BASE + (payload.candles.length - 1) * MINUTE + MINUTE;
  assert.throws(() => MarketData.validateMarketPayload(payload, 'EUR/USD', now, 120), {
    code: 'MIXED_SOURCE'
  });
  assert.equal(MarketData.sourceLabelsMatchExactly('TwelveData', 'Twelve Data'), false);
  assert.equal(MarketData.sourceLabelsMatchExactly('TwelveData', 'TwelveData'), true);
  const paddedLabel = fixturePayload();
  paddedLabel.source = ' TwelveData ';
  assert.throws(() => MarketData.validateMarketPayload(paddedLabel, 'EUR/USD', now, 120), {
    code: 'UNVERIFIED_SOURCE'
  });
});

test('rejects stale timestamps and incomplete current-minute candles', () => {
  const payload = fixturePayload();
  const lastTime = BASE + (payload.candles.length - 1) * MINUTE;
  assert.throws(() => MarketData.validateMarketPayload(payload, 'EUR/USD', lastTime + 121_000, 120), {
    code: 'STALE_MARKET_DATA'
  });
  assert.throws(() => MarketData.validateMarketPayload(payload, 'EUR/USD', lastTime + 30_000, 120), {
    code: 'INCOMPLETE_CANDLE'
  });
});

test('resamples only complete contiguous one-minute groups and never fills a gap', () => {
  const bars = fixtureCandles(10).map((row, index) => ({
    o: row.open, h: row.high, l: row.low, c: row.close, vol: row.volume,
    t: BASE + index * MINUTE, source: row.source
  }));
  assert.equal(MarketData.resampleCandles(bars, 5).length, 2);

  const withGap = bars.filter((_, index) => index !== 2);
  const grouped = MarketData.resampleCandles(withGap, 5);
  assert.equal(grouped.length, 1);
  assert.equal(grouped[0].t, BASE + 5 * MINUTE);
});

test('research scan uses past observations and does not expose win probability', () => {
  const bars = [];
  for (let index = 0; index < 400; index += 1) {
    const close = 1.1 + index * 0.0001;
    bars.push({
      o: close - 0.00001,
      h: close + 0.00002,
      l: close - 0.00002,
      c: close,
      t: BASE + index * MINUTE,
      source: 'TwelveData'
    });
  }
  const scan = MarketData.patternScan(bars, 5, 0.0001);
  assert.equal(scan.direction, 'UP');
  assert.equal(scan.votes, 20);
  assert.equal(scan.modelLabel, 'EXPERIMENTAL_PATTERN_SCAN');
  assert.equal(Object.hasOwn(scan, 'probability'), false);
});

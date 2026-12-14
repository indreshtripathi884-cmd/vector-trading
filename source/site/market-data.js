(function attachQbotMarketData(root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.QbotMarketData = api;
})(typeof globalThis === 'undefined' ? this : globalThis, function createQbotMarketData() {
  'use strict';

  const MINUTE_MS = 60_000;
  const MAX_BAR_RANGE_RATIO = 0.05;
  const MAX_CLOSE_JUMP_RATIO = 0.05;
  const PRICE_BANDS = new Map([
    ['EURUSD', [0.5, 2.5]],
    ['GBPUSD', [0.5, 3]],
    ['USDJPY', [50, 300]]
  ]);
  const TRUSTED_SOURCE_LABELS = new Set([
    'SiftingIO tick mid',
    'SiftingIO historical mid',
    'Twelve Data',
    'TwelveData',
    'Dukascopy'
  ]);
  const SCAN_HORIZONS = new Set([3, 5, 15, 30]);

  function fail(code, message, candleTime) {
    const error = new Error(message);
    error.name = 'MarketDataError';
    error.code = code;
    if (candleTime) error.candleTime = candleTime;
    throw error;
  }

  function compactSymbol(value) {
    return String(value || '').toUpperCase().replaceAll('/', '').replaceAll(' ', '');
  }

  function parseTime(value) {
    const parsed = typeof value === 'number' ? value : Date.parse(value);
    return Number.isFinite(parsed) ? parsed : NaN;
  }

  function isUtcTimestamp(value) {
    return typeof value === 'string' && /(?:Z|\+00:00)$/i.test(value);
  }

  function ema(values, period) {
    if (!values.length) return [];
    const alpha = 2 / (period + 1);
    const output = new Array(values.length);
    output[0] = values[0];
    for (let index = 1; index < values.length; index += 1) {
      output[index] = alpha * values[index] + (1 - alpha) * output[index - 1];
    }
    return output;
  }

  function validateMarketPayload(payload, expectedSymbol, nowMs = Date.now(), maxAgeSeconds = 120) {
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
      fail('INVALID_RESPONSE', 'Market API did not return a JSON object.');
    }
    const normalizedSymbol = compactSymbol(expectedSymbol);
    if (compactSymbol(payload.symbol) !== normalizedSymbol) {
      fail('SYMBOL_MISMATCH', 'Market API returned a different symbol.');
    }
    const priceBand = PRICE_BANDS.get(normalizedSymbol);
    if (!priceBand) fail('UNSUPPORTED_SYMBOL', 'This Q-bot build does not validate the requested currency pair.');
    if (payload.stale !== false) {
      fail('STALE_MARKET_DATA', payload.stale === true
        ? 'The market API marked this candle series stale.'
        : 'The market API did not provide a verified freshness flag.');
    }

    const source = typeof payload.source === 'string' ? payload.source : '';
    if (!TRUSTED_SOURCE_LABELS.has(source)) {
      fail('UNVERIFIED_SOURCE', source
        ? `Unrecognized API source label: ${source}.`
        : 'The market API did not provide a source label.');
    }
    if (!Array.isArray(payload.candles) || payload.candles.length < 20) {
      fail('INSUFFICIENT_CANDLES', 'At least 20 source-attributed one-minute candles are required.');
    }

    const candles = [];
    let previous = null;
    for (const raw of payload.candles) {
      if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
        fail('INVALID_CANDLE', 'The market API returned a malformed candle.');
      }
      if (compactSymbol(raw.symbol) !== compactSymbol(expectedSymbol)) {
        fail('SYMBOL_MISMATCH', 'A candle is attributed to a different symbol.', raw.candle_time);
      }
      if (raw.source !== source) {
        fail('MIXED_SOURCE', 'The candle series contains more than one source label.', raw.candle_time);
      }

      const timestamp = parseTime(raw.candle_time);
      if (!isUtcTimestamp(raw.candle_time) || !Number.isFinite(timestamp) || timestamp % MINUTE_MS !== 0) {
        fail('INVALID_TIMESTAMP', 'A candle is missing an explicit UTC minute timestamp.', raw.candle_time);
      }
      if (raw.time !== undefined && (!Number.isFinite(Number(raw.time)) || Math.abs(Number(raw.time) - timestamp) > 1_000)) {
        fail('TIMESTAMP_MISMATCH', 'The candle epoch and ISO timestamps disagree.', raw.candle_time);
      }
      if (previous && timestamp <= previous.t) {
        fail('NON_MONOTONIC_SERIES', 'Candle timestamps are duplicated or out of order.', raw.candle_time);
      }

      const open = Number(raw.open);
      const high = Number(raw.high);
      const low = Number(raw.low);
      const close = Number(raw.close);
      const volume = raw.volume == null ? null : Number(raw.volume);
      if (![open, high, low, close].every(Number.isFinite) || Math.min(open, high, low, close) <= 0) {
        fail('INVALID_OHLC', 'A candle contains a non-finite or non-positive OHLC value.', raw.candle_time);
      }
      if (volume !== null && (!Number.isFinite(volume) || volume < 0)) {
        fail('INVALID_VOLUME', 'A candle contains an invalid volume value.', raw.candle_time);
      }
      const epsilon = Math.max(Math.abs(open), Math.abs(high), Math.abs(low), Math.abs(close)) * 1e-10;
      if (high + epsilon < Math.max(open, close, low) || low - epsilon > Math.min(open, close, high)) {
        fail('INVALID_OHLC_ORDER', 'A candle high/low does not contain its open and close.', raw.candle_time);
      }
      if ([open, high, low, close].some(value => value < priceBand[0] || value > priceBand[1])) {
        fail('PAIR_PRICE_BAND', `An OHLC value is outside the configured ${expectedSymbol} sanity band.`, raw.candle_time);
      }
      if (high / low - 1 > MAX_BAR_RANGE_RATIO) {
        fail('OHLC_RANGE_ANOMALY', 'A one-minute candle has an implausibly wide high/low range.', raw.candle_time);
      }
      if (previous && Math.abs(close / previous.c - 1) > MAX_CLOSE_JUMP_RATIO) {
        fail('PRICE_DISCONTINUITY', 'A one-minute close jumps more than the data-integrity limit.', raw.candle_time);
      }

      const candle = {
        o: open,
        h: high,
        l: low,
        c: close,
        vol: volume,
        t: timestamp,
        source
      };
      candles.push(candle);
      previous = candle;
    }

    const latestAt = parseTime(payload.latest_at);
    const last = candles[candles.length - 1];
    if (!isUtcTimestamp(payload.latest_at) || !Number.isFinite(latestAt) || Math.abs(latestAt - last.t) > MINUTE_MS) {
      fail('LATEST_TIMESTAMP_MISMATCH', 'The API latest_at value does not match its newest candle.');
    }
    const ageMs = nowMs - last.t;
    if (ageMs < -MINUTE_MS) {
      fail('FUTURE_MARKET_DATA', 'The newest candle is timestamped in the future.');
    }
    if (ageMs > maxAgeSeconds * 1_000) {
      fail('STALE_MARKET_DATA', `The newest candle is older than the ${maxAgeSeconds}-second freshness limit.`, new Date(last.t).toISOString());
    }
    if (nowMs < last.t + MINUTE_MS) {
      fail('INCOMPLETE_CANDLE', 'The newest one-minute candle has not closed yet.', new Date(last.t).toISOString());
    }

    const fingerprint = candles.map(candle => [candle.t, candle.o, candle.h, candle.l, candle.c, candle.source].join(':')).join(';');
    const closes = candles.map(candle => candle.c);
    const fast = ema(closes, 9);
    const slow = ema(closes, 21);
    candles.forEach((candle, index) => {
      candle.e = fast[index];
      candle.f = slow[index];
    });

    return {
      symbol: expectedSymbol,
      source,
      latestAt: last.t,
      ageMs,
      candles,
      fingerprint,
      stale: false
    };
  }

  function validateAuthenticatedMarketPayload(payload, expectedSymbol, statusPayload, nowMs = Date.now(), maxAgeSeconds = 120, marketDisplayAllowed = false) {
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
      fail('INVALID_RESPONSE', 'Authenticated market API did not return a JSON object.');
    }
    if (payload.available !== true) {
      fail('NO_MARKET_DATA', typeof payload.reason === 'string' ? payload.reason : 'No stored market feed is configured for this pair.');
    }
    const readiness = statusPayload && typeof statusPayload === 'object' && !Array.isArray(statusPayload)
      ? statusPayload.readiness
      : null;
    if (!readiness || typeof readiness !== 'object' || Array.isArray(readiness)
      || !['FRESH', 'STALE', 'NO DATA'].includes(readiness.market_data)) {
      fail('UNVERIFIED_FRESHNESS', 'The authenticated status response did not report a recognized market-data freshness state.');
    }
    if (readiness.market_data !== 'FRESH') {
      const newestMs = parseTime(readiness.newest_candle);
      const ageSeconds = Number.isFinite(newestMs) ? Math.round((nowMs - newestMs) / 1_000) : null;
      const ageNote = Number.isFinite(ageSeconds) ? `; newest stored candle is about ${ageSeconds}s old` : '';
      fail('STALE_MARKET_DATA', `Supabase market readiness is ${readiness.market_data}${ageNote}.`);
    }
    if (!Array.isArray(payload.candles) || payload.candles.length < 20) {
      fail('INSUFFICIENT_CANDLES', 'At least 20 stored source-attributed candles are required.');
    }
    const latest = payload.candles[payload.candles.length - 1];
    const source = payload.source;
    if (typeof source !== 'string' || !TRUSTED_SOURCE_LABELS.has(source)) {
      fail('UNVERIFIED_SOURCE', 'Supabase did not return a recognized source label.');
    }
    if ((source === 'Twelve Data' || source === 'TwelveData') && marketDisplayAllowed !== true) {
      fail('DISPLAY_LICENSE_UNVERIFIED', `${source} market-data display rights have not been verified for this Q-bot deployment; price values are withheld.`);
    }
    if (!isUtcTimestamp(readiness.newest_candle)
      || parseTime(readiness.newest_candle) !== parseTime(latest?.candle_time)) {
      fail('LATEST_TIMESTAMP_MISMATCH', 'Supabase readiness does not match the newest stored candle.');
    }

    const normalized = {
      symbol: payload.symbol,
      source,
      latest_at: readiness.newest_candle,
      stale: false,
      candles: payload.candles.map(candle => ({
        ...candle,
        symbol: payload.symbol
      }))
    };
    const data = validateMarketPayload(normalized, expectedSymbol, nowMs, maxAgeSeconds);
    return {
      ...data,
      readiness,
      activeModels: Number.isFinite(Number(readiness.active_models)) ? Number(readiness.active_models) : null,
      predictionEngine: typeof readiness.prediction_engine === 'string' ? readiness.prediction_engine : 'UNKNOWN',
      inferenceVerified: statusPayload.provider?.ai === 'VERIFIED',
      dataType: 'AUTHENTICATED_SUPABASE_CANDLES'
    };
  }

  function resampleCandles(candles, timeframeMinutes) {
    if (!Array.isArray(candles) || !Number.isInteger(timeframeMinutes) || timeframeMinutes < 1) return [];
    if (timeframeMinutes === 1) return candles.slice();

    const periodMs = timeframeMinutes * MINUTE_MS;
    const groups = new Map();
    for (const candle of candles) {
      const bucket = Math.floor(candle.t / periodMs) * periodMs;
      if (!groups.has(bucket)) groups.set(bucket, []);
      groups.get(bucket).push(candle);
    }

    const output = [];
    for (const [bucket, group] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
      if (group.length !== timeframeMinutes || group[0].t !== bucket) continue;
      let complete = true;
      for (let index = 0; index < group.length; index += 1) {
        if (group[index].t !== bucket + index * MINUTE_MS || group[index].source !== group[0].source) {
          complete = false;
          break;
        }
      }
      if (!complete) continue;
      output.push({
        o: group[0].o,
        h: Math.max(...group.map(candle => candle.h)),
        l: Math.min(...group.map(candle => candle.l)),
        c: group[group.length - 1].c,
        vol: group.every(candle => candle.vol !== null) ? group.reduce((sum, candle) => sum + candle.vol, 0) : null,
        t: bucket,
        source: group[0].source
      });
    }

    const closes = output.map(candle => candle.c);
    const fast = ema(closes, 9);
    const slow = ema(closes, 21);
    output.forEach((candle, index) => {
      candle.e = fast[index];
      candle.f = slow[index];
    });
    return output;
  }

  function patternScan(candles, horizonMinutes, pipSize) {
    if (!Array.isArray(candles) || !SCAN_HORIZONS.has(Number(horizonMinutes))) {
      return { direction: null, reason: 'UNSUPPORTED_HORIZON', votes: 0, total: 0 };
    }
    if (!Number.isFinite(pipSize) || pipSize <= 0) {
      return { direction: null, reason: 'INVALID_PIP_SIZE', votes: 0, total: 0 };
    }
    const horizon = Number(horizonMinutes);
    const lookback = 13;
    const offsets = [1, 2, 3, 5, 8, 13];
    const last = candles.length - 1;
    if (last < lookback + horizon + 40) {
      return { direction: null, reason: 'INSUFFICIENT_HISTORY', votes: 0, total: 0 };
    }

    const contiguous = (from, to) => {
      for (let index = from + 1; index <= to; index += 1) {
        if (candles[index].t - candles[index - 1].t !== MINUTE_MS) return false;
      }
      return true;
    };
    if (!contiguous(last - lookback, last)) {
      return { direction: null, reason: 'GAP_IN_CURRENT_PATTERN', votes: 0, total: 0 };
    }
    const shape = end => {
      const anchor = candles[end].c;
      const changes = offsets.map(offset => anchor / candles[end - offset].c - 1);
      const norm = Math.hypot(...changes) || 1;
      return changes.map(value => value / norm);
    };

    const target = shape(last);
    const candidates = [];
    const stop = last - lookback - horizon;
    for (let end = lookback; end <= stop; end += 1) {
      const from = end - lookback;
      const to = end + horizon;
      if (!contiguous(from, to)) continue;
      const vector = shape(end);
      const distance = vector.reduce((sum, value, index) => sum + (value - target[index]) ** 2, 0);
      const movePips = (candles[to].c - candles[end].c) / pipSize;
      const outcome = movePips > 0.5 ? 'UP' : movePips < -0.5 ? 'DOWN' : 'FLAT';
      candidates.push({ distance, outcome });
    }

    const nearest = candidates.sort((a, b) => a.distance - b.distance).slice(0, 20);
    if (nearest.length < 20) {
      return { direction: null, reason: 'INSUFFICIENT_CONTIGUOUS_ANALOGUES', votes: 0, total: nearest.length };
    }
    if (nearest[nearest.length - 1].distance > 0.9) {
      return { direction: null, reason: 'NO_CLOSE_HISTORICAL_ANALOGUES', votes: 0, total: 20 };
    }

    const up = nearest.filter(item => item.outcome === 'UP').length;
    const down = nearest.filter(item => item.outcome === 'DOWN').length;
    const direction = up >= 16 && up > down ? 'UP' : down >= 16 && down > up ? 'DOWN' : null;
    return {
      direction,
      reason: direction ? 'HISTORICAL_PATTERN_MATCH' : 'NO_DIRECTIONAL_CONSENSUS',
      votes: Math.max(up, down),
      total: nearest.length,
      up,
      down,
      flat: nearest.filter(item => item.outcome === 'FLAT').length,
      horizonMinutes: horizon,
      modelLabel: 'EXPERIMENTAL_PATTERN_SCAN'
    };
  }

  function verifySourceHealth(source, expectedSymbol, health, nowMs = Date.now(), maxAgeSeconds = 120, healthObservedAt = nowMs) {
    const maxAgeMs = maxAgeSeconds * 1_000;
    const healthAgeMs = nowMs - healthObservedAt;
    if (!health || health.status !== 'ok' || health.database !== 'connected') {
      fail('HEALTH_UNAVAILABLE', 'The backend health response does not confirm an available data service.');
    }
    if (!Number.isFinite(healthAgeMs) || healthAgeMs < 0 || healthAgeMs > maxAgeMs) {
      fail('HEALTH_STALE', 'The backend health response is too old to verify this feed.');
    }

    if (source === 'SiftingIO tick mid') {
      const market = health.market && typeof health.market === 'object' ? health.market : {};
      const ageSeconds = Number(market.age_seconds);
      const latestMarketBar = parseTime(market.last_candle_at);
      const measuredAgeMs = nowMs - latestMarketBar;
      if (compactSymbol(market.symbol) !== compactSymbol(expectedSymbol)
        || market.source !== source
        || market.freshness !== 'LIVE'
        || !Number.isFinite(ageSeconds)
        || ageSeconds < 0
        || ageSeconds * 1_000 + healthAgeMs > maxAgeMs
        || !isUtcTimestamp(market.last_candle_at)
        || !Number.isFinite(measuredAgeMs)
        || measuredAgeMs < 0
        || measuredAgeMs > maxAgeMs) {
        fail('SOURCE_NOT_VERIFIED', 'Backend health does not confirm a fresh matching SiftingIO market feed.');
      }
      return { method: 'API market-health source and freshness', providerAuthenticated: false };
    }

    if (source === 'Twelve Data' || source === 'TwelveData' || source === 'Dukascopy') {
      const providerNames = source === 'Twelve Data' || source === 'TwelveData'
        ? new Set(['Twelve Data', 'TwelveData'])
        : new Set(['Dukascopy']);
      const provider = Array.isArray(health.providers)
        ? health.providers.find(item => item && typeof item === 'object' && providerNames.has(item.provider))
        : null;
      const status = String(provider?.status || provider?.reported_status || '').toUpperCase();
      const checkedAt = parseTime(provider?.checked_at);
      const lastSuccess = parseTime(provider?.last_success);
      const checkAgeMs = nowMs - checkedAt;
      const successAgeMs = nowMs - lastSuccess;
      if (!provider
        || provider.verified !== true
        || status !== 'HEALTHY'
        || !isUtcTimestamp(provider.checked_at)
        || !Number.isFinite(checkAgeMs)
        || checkAgeMs < 0
        || checkAgeMs > maxAgeMs
        || !isUtcTimestamp(provider.last_success)
        || !Number.isFinite(successAgeMs)
        || successAgeMs < 0
        || successAgeMs > maxAgeMs) {
        fail('PROVIDER_UNVERIFIED', `${source} is not verified as recently healthy by the backend.`);
      }
      return { method: 'Backend provider-health report', providerStatusVerified: true };
    }

    fail('UNVERIFIED_SOURCE', `No backend health contract is available for source “${source}”.`);
  }

  function sourceLabelsMatchExactly(candleSource, modelSource) {
    return typeof candleSource === 'string'
      && typeof modelSource === 'string'
      && candleSource === modelSource;
  }

  return {
    MINUTE_MS,
    TRUSTED_SOURCE_LABELS: Array.from(TRUSTED_SOURCE_LABELS),
    compactSymbol,
    validateMarketPayload,
    validateAuthenticatedMarketPayload,
    verifySourceHealth,
    resampleCandles,
    patternScan,
    sourceLabelsMatchExactly
  };
});

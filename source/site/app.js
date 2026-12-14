(() => {
  'use strict';

  const MarketData = window.QbotMarketData;
  const SupabaseAuth = window.QbotSupabaseAuth;
  const PAIRS = ['EUR/USD', 'GBP/USD', 'USD/JPY'];
  const TIMEFRAMES = [1, 5, 15, 30, 60];
  const HORIZONS = [3, 5, 15, 30];
  const MAX_AGE_MS = 120_000;
  const POLL_MS = 30_000;
  const SKILL_CATALOG = [
    { id: 1, name: 'SMC Order Block', description: 'Smart Money Concept order block detection.' },
    { id: 2, name: 'Liquidity Grab', description: 'Stop-hunt liquidity sweep.' },
    { id: 3, name: 'Imbalance Fill', description: 'Fair-value-gap imbalance.' },
    { id: 4, name: 'Breaker Block', description: 'Breaker-block retest.' },
    { id: 5, name: 'Trend Continuation', description: 'Trend and momentum pattern.' },
    { id: 6, name: 'Reversal Divergence', description: 'RSI and momentum divergence.' },
    { id: 7, name: 'Support Bounce', description: 'Support-level bounce.' },
    { id: 8, name: 'Resistance Reject', description: 'Resistance rejection.' },
    { id: 9, name: 'Supply Demand Zone', description: 'Supply and demand imbalance.' },
    { id: 10, name: 'Fibonacci Retracement', description: 'Fibonacci retracement levels.' },
    { id: 11, name: 'Regression Channel', description: 'Linear-regression channel break.' },
    { id: 12, name: 'Swing High Low', description: 'Swing-point breakout.' },
    { id: 13, name: 'Breakout Momentum', description: 'Volatility breakout.' },
    { id: 14, name: 'Inside Bar', description: 'Inside-bar consolidation.' },
    { id: 15, name: 'Engulfing Pattern', description: 'Bullish or bearish engulfing candle.' },
    { id: 16, name: 'Pin Bar', description: 'Long-wick rejection candle.' },
    { id: 17, name: 'Doji Indecision', description: 'Doji consolidation.' },
    { id: 18, name: 'Volume Spike', description: 'Volume-confirmation pattern.' },
    { id: 19, name: 'EMA Cross', description: 'EMA 9/21 cross.' },
    { id: 20, name: 'Repeated Candle', description: 'Repeated-candle pattern definition.' },
    { id: 21, name: 'Double Top Bottom', description: 'Double-extreme pattern.' },
    { id: 22, name: 'Head Shoulders', description: 'Head-and-shoulders pattern.' },
    { id: 23, name: 'Triangle Break', description: 'Ascending or descending triangle break.' },
    { id: 24, name: 'Wedge Break', description: 'Rising or falling wedge break.' },
    { id: 25, name: 'Flag Pennant', description: 'Continuation flag or pennant.' },
    { id: 26, name: 'Channel Break', description: 'Channel support or resistance break.' },
    { id: 27, name: 'Gap Fill', description: 'Gap-fill pattern definition.' },
    { id: 28, name: 'Session Open', description: 'Market-session open momentum.' },
    { id: 29, name: 'News Impact', description: 'News-volatility filter.' },
    { id: 30, name: 'Correlation Filter', description: 'Cross-pair correlation check.' },
    { id: 31, name: 'Volatility Guard', description: 'ATR volatility filter.' },
    { id: 32, name: 'Time Filter', description: 'Market-hours filter.' },
    { id: 33, name: 'Ensemble Vote', description: 'Weighted ensemble definition.' },
    { id: 39, name: 'Auto Improving', description: 'Adaptive-learning concept definition.' }
  ];

  const state = {
    page: 'market',
    symbol: 'EUR/USD',
    timeframe: 1,
    horizon: 3,
    markets: Object.create(null),
    diagnostics: Object.create(null),
    histories: Object.create(null),
    health: null,
    healthError: null,
    healthFetchedAt: null,
    authReady: false,
    authConfigured: false,
    authUser: null,
    authError: null,
    authBusy: false,
    scan: null,
    loading: new Set(),
    historyLoading: new Set(),
    diagnosticLoading: new Set()
  };

  const header = document.querySelector('header');
  const main = document.querySelector('main');
  const dialog = document.querySelector('dialog');
  if (!header || !main || !dialog || !MarketData || !SupabaseAuth) {
    document.body.innerHTML = '<main><h1>Q-bot could not start</h1><p>The application, source validator, or authenticated read client is missing.</p></main>';
    return;
  }

  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
  const compact = value => MarketData.compactSymbol(value);
  const priceDigits = symbol => symbol.endsWith('JPY') ? 3 : 5;
  const pipSize = symbol => symbol.endsWith('JPY') ? 0.01 : 0.0001;
  const formatPrice = (symbol, value) => Number.isFinite(Number(value))
    ? Number(value).toFixed(priceDigits(symbol))
    : '—';
  const formatUtc = value => {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '—' : `${date.toISOString().replace('T', ' ').slice(0, 19)} UTC`;
  };
  const formatAge = ageMs => {
    if (!Number.isFinite(ageMs) || ageMs < 0) return '—';
    if (ageMs < 60_000) return `${Math.floor(ageMs / 1_000)}s old`;
    return `${Math.floor(ageMs / 60_000)}m old`;
  };
  const timeframeLabel = minutes => minutes === 60 ? '1h' : `${minutes}m`;
  const pageTitle = page => ({ market: 'Market data', history: 'Server prediction history', skills: 'Strategy catalog' })[page] || 'Market data';

  async function apiGet(view, params = {}) {
    try {
      return await SupabaseAuth.request(view, params);
    } catch (error) {
      if (error?.code === 'LOGIN_REQUIRED') {
        state.authUser = null;
        state.authError = error;
        state.authReady = true;
        state.health = null;
        state.healthFetchedAt = null;
        state.markets = Object.create(null);
        state.scan = null;
        render();
      }
      throw error;
    }
  }

  function marketEntry(symbol) {
    const entry = state.markets[symbol];
    if (!entry || entry.status !== 'fresh' || !entry.data || !state.authUser) return null;
    const nowMs = Date.now();
    const ageMs = nowMs - entry.data.latestAt;
    const readiness = entry.data.readiness;
    const readinessAt = Date.parse(readiness?.newest_candle || '');
    const statusAge = state.healthFetchedAt === null ? Infinity : nowMs - state.healthFetchedAt;
    if (ageMs > MAX_AGE_MS || ageMs < -60_000
      || !readiness || readiness.market_data !== 'FRESH'
      || readinessAt !== entry.data.latestAt
      || !Number.isFinite(statusAge) || statusAge < 0 || statusAge > MAX_AGE_MS) return null;
    return { ...entry.data, ageMs };
  }

  function statusText(entry) {
    if (!entry) return 'No verified price';
    return `Stored ${entry.source} candle · ${formatAge(entry.ageMs)}`;
  }

  function renderAuthGate() {
    header.innerHTML = `
      <div class="shell qbot-shell qbot-auth-header">
        <a class="brand qbot-brand" href="#market" aria-label="Q-bot market terminal">
          <span class="logo" aria-hidden="true"></span>
          <span>Q-bot<small>Authenticated · read-only</small></span>
        </a>
      </div>`;
    const status = !state.authReady
      ? 'Preparing secure Supabase sign-in…'
      : state.authError?.message || 'Sign in with your existing Supabase account to read Q-bot data.';
    main.innerHTML = `
      <section class="card qbot-login-card" aria-labelledby="qbotLoginTitle">
        <span class="qbot-eyebrow">PRIVATE READ-ONLY ACCESS</span>
        <h1 id="qbotLoginTitle">Sign in to Q-bot</h1>
        <p class="qbot-login-intro">Q-bot reads its stored market and model-readiness data through the authenticated Supabase client. No broker connection or trade execution is enabled.</p>
        <form id="qbotLoginForm" class="qbot-login-form" autocomplete="on">
          <label for="qbotEmail">Email</label>
          <input id="qbotEmail" name="email" type="email" autocomplete="username" required ${state.authBusy ? 'disabled' : ''}>
          <label for="qbotPassword">Password</label>
          <input id="qbotPassword" name="password" type="password" autocomplete="current-password" required ${state.authBusy ? 'disabled' : ''}>
          <button type="submit" class="primary" ${!state.authReady || !state.authConfigured || state.authBusy ? 'disabled' : ''}>${state.authBusy ? 'Signing in…' : 'Sign in'}</button>
        </form>
        <p class="qbot-auth-message ${state.authError ? 'error' : ''}" role="status">${escapeHtml(status)}</p>
        <p class="qbot-note">The email and password are sent to Supabase Auth only. They are not saved by Q-bot. Use an existing account; this screen does not create accounts or request real trades.</p>
      </section>`;
  }

  function renderHeader() {
    const readiness = state.health?.readiness;
    const apiState = readiness && typeof readiness.market_data === 'string'
      ? `Market data ${readiness.market_data}`
      : state.healthError
        ? 'Supabase read API unavailable'
        : 'Checking Supabase';
    const current = marketEntry(state.symbol);
    const feedState = current ? 'Fresh stored data' : 'Feed withheld';
    header.innerHTML = `
      <div class="shell qbot-shell">
        <a class="brand qbot-brand" href="#market" aria-label="Q-bot market terminal">
          <span class="logo" aria-hidden="true"></span>
          <span>Q-bot<small>Spot FX · validated stored data</small></span>
        </a>
        <nav class="qbot-nav" aria-label="Primary navigation">
          ${[['market', 'Markets'], ['history', 'Server history'], ['skills', 'Strategy catalog']].map(([key, label]) => `
            <button type="button" data-page="${key}" class="${state.page === key ? 'on' : ''}">${label}</button>
          `).join('')}
        </nav>
        <div class="qbot-header-status">
          <span class="qbot-status ${readiness?.market_data === 'FRESH' ? 'ok' : state.healthError ? 'bad' : 'pending'}">${escapeHtml(apiState)}</span>
          <span class="qbot-status ${current ? 'ok' : 'bad'}">${escapeHtml(feedState)}</span>
          <button type="button" class="outline qbot-help" data-action="help">Data rules</button>
          <button type="button" class="outline qbot-refresh" data-action="refresh">Refresh</button>
          <button type="button" class="outline qbot-sign-out" data-action="sign-out">${escapeHtml(state.authUser?.email || 'Sign out')}</button>
        </div>
      </div>`;
  }

  function renderMarketPage() {
    const entry = marketEntry(state.symbol);
    const pairState = state.markets[state.symbol];
    const statusError = pairState?.error;
    const candles = entry?.candles || [];
    const chartCandles = entry ? MarketData.resampleCandles(candles, state.timeframe) : [];
    const chartReady = chartCandles.length >= 15;
    const diag = state.diagnostics[state.symbol];
    const history = state.histories[state.symbol];
    const currentPrice = entry ? formatPrice(state.symbol, candles[candles.length - 1]?.c) : '—';
    const currentBar = entry ? candles[candles.length - 1] : null;
    const healthSummary = healthSummaryText();

    main.innerHTML = `
      <section class="marketPulse qbot-pulse">
        <div>
          <span class="pulseTime"><i class="pulse" aria-hidden="true"></i><span>${entry ? 'FEED CHECKS PASSED' : 'DATA NOT VERIFIED'}</span></span>
          <h1>Spot FX market</h1>
          <small>${escapeHtml(state.symbol)} · one-minute stored OHLC candles · no seed or random prices</small>
        </div>
        <div class="pulseQuote">
          <span>${currentPrice}</span>
          <b class="${entry ? 'up' : 'down'}">${entry ? escapeHtml(statusText(entry)) : 'Price withheld'}</b>
        </div>
      </section>

      <section class="qbot-watchlist" aria-label="Supported spot FX pairs">
        ${PAIRS.map(symbol => renderWatchCard(symbol)).join('')}
      </section>

      <div class="qbot-market-layout">
        <section class="card qbot-chart-card" aria-labelledby="chartTitle">
          <div class="qbot-card-head">
            <div>
              <h2 id="chartTitle">${escapeHtml(state.symbol)}</h2>
              <small id="chartSource">${entry ? `Source label: ${escapeHtml(entry.source)}` : 'Source label: unavailable'}</small>
            </div>
            <div class="qbot-selects">
              <label>Pair
                <select id="pairSelect" aria-label="Currency pair">
                  ${PAIRS.map(symbol => `<option value="${symbol}" ${symbol === state.symbol ? 'selected' : ''}>${symbol}</option>`).join('')}
                </select>
              </label>
              <label>Chart
                <select id="timeframeSelect" aria-label="Chart timeframe">
                  ${TIMEFRAMES.map(minutes => `<option value="${minutes}" ${minutes === state.timeframe ? 'selected' : ''}>${timeframeLabel(minutes)}</option>`).join('')}
                </select>
              </label>
            </div>
          </div>
          <div class="qbot-chart-meta">
            <span>${currentBar ? `Last bar: ${formatUtc(currentBar.t)}` : 'Last bar: —'}</span>
            <span>${entry ? `${candles.length} validated M1 bars · ${escapeHtml(entry.source)}` : 'No price series is being displayed'}</span>
          </div>
          <div class="qbot-chart-wrap">
            <canvas id="marketChart" aria-label="Source-checked FX candlestick chart"></canvas>
            ${chartReady ? '' : `
              <div class="qbot-empty" role="status">
                <strong>${entry ? 'Not enough complete candles for this view' : 'Market data withheld'}</strong>
                <p>${escapeHtml(entry ? `This ${timeframeLabel(state.timeframe)} chart needs at least 15 complete bars. Higher timeframes are built only from contiguous, real M1 candles; missing bars are never filled.` : statusError?.message || 'Waiting for source-attributed, fresh market data.')}</p>
                ${statusError?.candleTime ? `<small>Rejected bar: ${escapeHtml(statusError.candleTime)}</small>` : ''}
              </div>`}
          </div>
          <div class="qbot-chart-foot">
            <span>Higher frames use complete contiguous M1 bars only; gaps are dropped, never synthesized.</span>
            <span>${entry ? `Feed age ${formatAge(entry.ageMs)}` : 'Fail-closed mode'}</span>
          </div>
        </section>

        <section class="card qbot-signal-card" aria-labelledby="scanTitle">
          <div class="qbot-card-head qbot-column-head">
            <div><span class="qbot-eyebrow">EXPERIMENTAL · NOT A PRODUCTION MODEL</span><h2 id="scanTitle">Historical pattern scan</h2></div>
            <span class="qbot-status ${entry ? 'ok' : 'bad'}">${entry ? 'Real bars only' : 'Blocked'}</span>
          </div>
          <p class="qbot-description">An on-demand nearest-neighbour scan over verified one-minute candles. Agreement counts describe historical analogues only—not a win probability or expected return.</p>
          <div class="qbot-scan-controls">
            <label>Horizon
              <select id="horizonSelect" aria-label="Research scan horizon">
                ${HORIZONS.map(minutes => `<option value="${minutes}" ${minutes === state.horizon ? 'selected' : ''}>${minutes} minutes</option>`).join('')}
              </select>
            </label>
            <button type="button" class="primary qbot-scan-button" data-action="scan" ${entry ? '' : 'disabled'}>Run research scan</button>
          </div>
          <div class="qbot-scan-result" id="scanResult" role="status" aria-live="polite">${renderScanResult(entry)}</div>
          <section class="qbot-model-readiness" aria-label="Backend model readiness">
            <div class="qbot-subhead"><strong>Backend model readiness</strong><span>${diag?.error ? 'Unavailable' : diag ? 'Read-only check' : 'Checking'}</span></div>
            ${renderDiagnostic(diag, entry)}
            <p class="qbot-note">The current Supabase contract reports inference as unverified and no active model. This page does not submit predictions, write forecast rows, connect to a broker, or place trades.</p>
          </section>
        </section>
      </div>

      <section class="card qbot-health-card">
        <div class="qbot-card-head">
          <div><span class="qbot-eyebrow">PROVIDER AND DATA STATUS</span><h2>Connection health</h2></div>
          <span class="qbot-status ${state.health ? 'ok' : 'bad'}">${state.health ? 'Read-only health response' : 'Unavailable'}</span>
        </div>
        <p class="qbot-description">A successful API response is not enough to trust a price. The market feed is displayed only after source, freshness, timestamp, symbol, and OHLC checks pass.</p>
        <div class="qbot-health-summary">${escapeHtml(healthSummary)}</div>
        ${renderProviders()}
      </section>

      <section class="qbot-disclaimer">Research tooling only. No broker connection, order execution, or guaranteed signal is provided.</section>`;

    drawChart(chartReady ? chartCandles : []);
  }

  function renderWatchCard(symbol) {
    const entry = marketEntry(symbol);
    const item = state.markets[symbol];
    const newest = entry?.candles.at(-1);
    return `
      <button type="button" class="qbot-watch-card ${symbol === state.symbol ? 'selected' : ''}" data-pair="${symbol}">
        <span class="qbot-watch-symbol">${escapeHtml(symbol)}</span>
        <strong>${entry ? formatPrice(symbol, newest?.c) : '—'}</strong>
        <small>${entry ? `${escapeHtml(entry.source)} · ${formatAge(entry.ageMs)}` : escapeHtml(item?.error?.code || (item?.status === 'loading' ? 'Loading' : 'Unavailable'))}</small>
      </button>`;
  }

  function renderScanResult(entry) {
    if (!entry) return '<div class="qbot-empty-inline">No scan can run until the feed passes validation and freshness checks.</div>';
    if (!state.scan || state.scan.symbol !== state.symbol) {
      return '<div class="qbot-empty-inline">No scan has been run. The scan is manual and uses only the validated source candles shown on this page.</div>';
    }
    const scan = state.scan;
    if (!scan.result.direction) {
      return `<div class="qbot-result-block muted"><strong>No directional setup</strong><span>${escapeHtml(scan.result.reason.replaceAll('_', ' ').toLowerCase())}</span><small>Checked ${formatUtc(scan.at)} · ${escapeHtml(scan.source)}</small></div>`;
    }
    const direction = scan.result.direction;
    return `
      <div class="qbot-result-block ${direction === 'UP' ? 'up' : 'down'}">
        <span class="qbot-result-direction">${direction === 'UP' ? '↑' : '↓'} ${direction}</span>
        <span class="qbot-result-price">Reference price · ${formatPrice(scan.symbol, scan.entryPrice)}</span>
        <span>${scan.result.votes}/${scan.result.total} nearest historical patterns pointed ${direction.toLowerCase()}</span>
        <small>${scan.horizon}m horizon · ${escapeHtml(scan.source)} · ${formatUtc(scan.at)}</small>
        <small>Experimental research result; agreement is not a probability. No outcome or performance metric is inferred.</small>
      </div>`;
  }

  function renderDiagnostic(diag, entry) {
    if (!diag) return '<p class="qbot-empty-inline">Read-only model readiness has not returned yet.</p>';
    if (diag.error) return `<p class="qbot-empty-inline">Model readiness unavailable: ${escapeHtml(diag.error.message)}</p>`;
    const readiness = diag.readiness && typeof diag.readiness === 'object' ? diag.readiness : {};
    const activeModels = Number(readiness.active_models);
    const models = Array.isArray(diag.models) ? diag.models : [];
    const inference = typeof diag.provider?.ai === 'string' ? diag.provider.ai : 'NOT REPORTED';
    const predictionReady = Boolean(entry)
      && readiness.market_data === 'FRESH'
      && readiness.prediction_engine === 'READY'
      && diag.engine_active === true
      && Number.isFinite(activeModels) && activeModels > 0
      && models.some(model => model && model.status === 'ACTIVE'
        && Number(model.duration_minutes) === state.horizon
        && MarketData.sourceLabelsMatchExactly(model.source, entry.source));
    const reason = predictionReady
      ? 'A source-matched active model was reported for this horizon.'
      : !entry
        ? 'Market input is not currently fresh and validated; inference remains blocked.'
        : activeModels === 0 || !Number.isFinite(activeModels)
          ? 'Supabase reports zero active model versions. No production prediction is available.'
          : readiness.prediction_engine !== 'READY' || diag.engine_active !== true
            ? 'The backend prediction engine is not ready or not active.'
            : 'A source-matched active model for this horizon could not be verified.';
    const latest = typeof readiness.newest_candle === 'string' ? formatUtc(readiness.newest_candle) : 'not reported';
    return `
      <div class="qbot-readiness-row"><span>Supabase market readiness</span><strong>${escapeHtml(readiness.market_data || 'UNKNOWN')}</strong></div>
      <div class="qbot-readiness-row"><span>Latest stored candle · UTC</span><strong>${escapeHtml(latest)}</strong></div>
      <div class="qbot-readiness-row"><span>Active model versions</span><strong>${Number.isFinite(activeModels) ? activeModels : 'unknown'}</strong></div>
      <div class="qbot-readiness-row"><span>One-month coverage</span><strong>${escapeHtml(readiness.one_month_coverage || 'UNKNOWN')}</strong></div>
      <div class="qbot-readiness-row"><span>Prediction engine</span><strong>${escapeHtml(readiness.prediction_engine || 'UNKNOWN')} · ${diag.engine_active === true ? 'ACTIVE' : 'INACTIVE'}</strong></div>
      <div class="qbot-readiness-row"><span>AI inference report</span><strong>${escapeHtml(inference)}</strong></div>
      <div class="qbot-readiness-row"><span>${state.horizon}m prediction</span><strong class="${predictionReady ? 'up' : 'down'}">${predictionReady ? 'READY' : 'BLOCKED'}</strong></div>
      <p class="qbot-note">${escapeHtml(reason)} Q-bot does not create a substitute signal when the model is unavailable.</p>`;
  }

  function healthSummaryText() {
    if (state.healthError) return `Authenticated Supabase status request failed: ${state.healthError.message}. Market data remains withheld.`;
    if (!state.health) return 'Checking the authenticated, read-only Supabase status endpoint.';
    const readiness = state.health.readiness && typeof state.health.readiness === 'object' ? state.health.readiness : {};
    const newest = typeof readiness.newest_candle === 'string' ? readiness.newest_candle : 'not reported';
    const activeModels = Number.isFinite(Number(readiness.active_models)) ? readiness.active_models : 'unknown';
    return `Supabase readiness: ${readiness.market_data || 'unknown'}; newest stored candle ${newest}; active model versions ${activeModels}; prediction engine ${readiness.prediction_engine || 'unknown'}. Source labels come from stored rows and are not independent provider attestation.`;
  }

  function renderProviders() {
    const readiness = state.health?.readiness && typeof state.health.readiness === 'object' ? state.health.readiness : {};
    const provider = state.health?.provider && typeof state.health.provider === 'object' ? state.health.provider : {};
    if (!state.health) return '<p class="qbot-empty-inline">No authenticated Supabase status response is available.</p>';
    const marketStatus = readiness.market_data || 'UNKNOWN';
    const apiStatus = state.healthError ? 'UNAVAILABLE' : 'AUTHENTICATED · READ ONLY';
    return `<div class="qbot-provider-list">
      <div class="qbot-provider-row">
        <strong>Q-bot authenticated read path</strong>
        <span class="qbot-status ${apiStatus === 'AUTHENTICATED · READ ONLY' ? 'ok' : 'bad'}">${apiStatus}</span>
        <small>Status checked ${escapeHtml(formatUtc(state.healthFetchedAt))}</small>
        <small>Data endpoint verifies a Supabase user JWT; the UI makes GET requests only.</small>
      </div>
      <div class="qbot-provider-row">
        <strong>Stored market observations</strong>
        <span class="qbot-status ${marketStatus === 'FRESH' ? 'ok' : 'bad'}">${escapeHtml(marketStatus)}</span>
        <small>Market feed report: ${escapeHtml(provider.market || 'not reported')}</small>
        <small>OHLC, source label, timestamps, freshness, and pair sanity checks run before a price is rendered.</small>
      </div>
      <div class="qbot-provider-row">
        <strong>Production inference</strong>
        <span class="qbot-status bad">${escapeHtml(readiness.prediction_engine || 'UNKNOWN')}</span>
        <small>AI status: ${escapeHtml(provider.ai || 'not reported')}</small>
        <small>No production forecast or trade is submitted by this Q-bot.</small>
      </div>
    </div>`;
  }

  function drawChart(candles) {
    const canvas = document.getElementById('marketChart');
    if (!canvas || !candles.length) return;
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return;
    const dpr = Math.max(1, window.devicePixelRatio || 1);
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
    const context = canvas.getContext('2d');
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    const width = rect.width;
    const height = rect.height;
    const pad = { left: 18, right: 78, top: 22, bottom: 34 };
    const plotWidth = width - pad.left - pad.right;
    const plotHeight = height - pad.top - pad.bottom;
    const highs = candles.map(candle => candle.h);
    const lows = candles.map(candle => candle.l);
    let min = Math.min(...lows);
    let max = Math.max(...highs);
    const margin = (max - min) * 0.08 || Math.abs(max) * 0.0001 || 0.0001;
    min -= margin;
    max += margin;
    const range = max - min || 1;
    const y = value => pad.top + (max - value) / range * plotHeight;
    const step = plotWidth / candles.length;
    const bodyWidth = Math.max(1.5, Math.min(11, step * 0.64));

    context.clearRect(0, 0, width, height);
    context.font = '11px Inter, sans-serif';
    context.textBaseline = 'middle';
    context.strokeStyle = 'rgba(183, 197, 216, .13)';
    context.fillStyle = '#aab7c9';
    context.lineWidth = 1;
    for (let line = 0; line <= 4; line += 1) {
      const price = max - range * line / 4;
      const yPos = y(price);
      context.beginPath();
      context.moveTo(pad.left, yPos);
      context.lineTo(width - pad.right + 5, yPos);
      context.stroke();
      context.textAlign = 'right';
      context.fillText(price.toFixed(priceDigits(state.symbol)), width - 8, yPos);
    }

    candles.forEach((candle, index) => {
      const x = pad.left + (index + 0.5) * step;
      const rising = candle.c >= candle.o;
      const color = rising ? '#42dda8' : '#ff707e';
      context.strokeStyle = color;
      context.fillStyle = color;
      context.lineWidth = 1.15;
      context.beginPath();
      context.moveTo(x, y(candle.h));
      context.lineTo(x, y(candle.l));
      context.stroke();
      const top = y(Math.max(candle.o, candle.c));
      const bottom = y(Math.min(candle.o, candle.c));
      context.fillRect(x - bodyWidth / 2, top, bodyWidth, Math.max(1, bottom - top));
    });

    const drawAverage = (key, color) => {
      if (candles.length < 2 || !Number.isFinite(candles[0][key])) return;
      context.beginPath();
      context.strokeStyle = color;
      context.lineWidth = 1.5;
      candles.forEach((candle, index) => {
        const x = pad.left + (index + 0.5) * step;
        const yPos = y(candle[key]);
        if (index === 0) context.moveTo(x, yPos);
        else context.lineTo(x, yPos);
      });
      context.stroke();
    };
    drawAverage('e', '#b698ff');
    drawAverage('f', '#ffb75a');

    context.fillStyle = '#aab7c9';
    context.textAlign = 'center';
    const labelCount = Math.min(5, candles.length);
    for (let index = 0; index < labelCount; index += 1) {
      const candleIndex = Math.round(index * (candles.length - 1) / Math.max(1, labelCount - 1));
      const candle = candles[candleIndex];
      const x = pad.left + (candleIndex + 0.5) * step;
      context.fillText(new Date(candle.t).toISOString().slice(11, 16), x, height - 14);
    }
  }

  function isEligibleOutcome(row, expectedSymbol) {
    if (!row || typeof row !== 'object' || Array.isArray(row)) return false;
    const hasUtcTimestamp = typeof row.created_at === 'string' && /(?:Z|\+00:00)$/i.test(row.created_at);
    const age = Date.now() - Date.parse(row.created_at || '');
    return hasUtcTimestamp
      && compact(row.symbol) === compact(expectedSymbol)
      && ['UP', 'DOWN'].includes(row.direction)
      && MarketData.TRUSTED_SOURCE_LABELS.includes(row.source)
      && row.validity_status === 'SOURCE_MATCH'
      && MarketData.sourceLabelsMatchExactly(row.source, row.model_training_source)
      && row.model_version !== 'abstain-v1'
      && row.result_status === 'EVALUATED'
      && ['CORRECT', 'INCORRECT'].includes(row.outcome)
      && Number.isFinite(age)
      && age >= 0
      && age <= 24 * 60 * 60 * 1_000;
  }

  function renderHistoryPage() {
    const symbol = state.symbol;
    const history = state.histories[symbol];
    const records = Array.isArray(history?.rows) ? history.rows : [];
    const metricRows = records.filter(row => isEligibleOutcome(row, symbol));
    const correct = metricRows.filter(row => row.outcome === 'CORRECT').length;
    const accuracy = metricRows.length ? `${(correct / metricRows.length * 100).toFixed(1)}%` : 'Unavailable';
    const historyError = history?.error;

    main.innerHTML = `
      <div class="title spread qbot-page-title"><div><span class="qbot-eyebrow">READ-ONLY SERVER RECORDS</span><h1>Prediction history</h1></div>
        <label>Pair
          <select id="pairSelect" aria-label="Currency pair">
            ${PAIRS.map(pair => `<option value="${pair}" ${pair === symbol ? 'selected' : ''}>${pair}</option>`).join('')}
          </select>
        </label>
      </div>
      <section class="qbot-history-metrics" aria-label="Source-matched evaluated results in the last 24 hours">
        <div class="card qbot-metric"><small>Source-matched results · 24h</small><strong>${metricRows.length}</strong></div>
        <div class="card qbot-metric"><small>Correct / incorrect</small><strong>${correct} / ${metricRows.length - correct}</strong></div>
        <div class="card qbot-metric"><small>Observed accuracy · 24h</small><strong>${accuracy}</strong></div>
      </section>
      <p class="qbot-note">This is a read-only database archive, not a live signal feed. Only evaluated directional rows with explicit, exact candle/model source matches could count as results; the current authenticated API omits the model-source field, so unverified rows are excluded from all metrics.</p>
      <section class="card qbot-history-card">
        <div class="qbot-card-head"><div><span class="qbot-eyebrow">${escapeHtml(symbol)}</span><h2>Stored API records</h2></div>
          <span class="qbot-status ${historyError ? 'bad' : 'pending'}">${historyError ? 'Unavailable' : history ? `${records.length} rows` : 'Loading'}</span>
        </div>
        ${historyError ? `<div class="qbot-empty">History unavailable: ${escapeHtml(historyError.message)}</div>` : history ? renderHistoryTable(records, symbol) : '<div class="qbot-empty">Loading server history. Local signals are not included.</div>'}
      </section>`;
  }

  function recordStatus(row, expectedSymbol) {
    if (!row || typeof row !== 'object' || Array.isArray(row)) return 'INVALID RECORD';
    if (row.validity_status === 'ABSTENTION' || row.model_version === 'abstain-v1') return 'NO SIGNAL · abstention';
    if (row.validity_status === 'MODEL_SOURCE_MISMATCH'
      || !MarketData.sourceLabelsMatchExactly(row.source, row.model_training_source)) return 'INVALID · source mismatch';
    if (!MarketData.TRUSTED_SOURCE_LABELS.includes(row.source)) return 'UNVERIFIED SOURCE';
    if (compact(row.symbol) !== compact(expectedSymbol)) return 'SYMBOL MISMATCH';
    if (row.validity_status !== 'SOURCE_MATCH') return 'UNVERIFIED';
    return 'SOURCE MATCH';
  }

  function renderHistoryTable(records, expectedSymbol) {
    if (!records.length) return '<div class="qbot-empty">No server prediction rows were returned for this pair.</div>';
    const rows = records.map(row => {
      const item = row && typeof row === 'object' && !Array.isArray(row) ? row : {};
      const status = recordStatus(row, expectedSymbol);
      const result = item.result_status === 'EVALUATED'
        ? item.outcome || 'Evaluated'
        : item.result_status === 'PENDING' ? 'Pending evaluation' : 'Not evaluated';
      const valid = status === 'SOURCE MATCH';
      return `
        <tr>
          <td>${escapeHtml(item.symbol || '—')}</td>
          <td>${escapeHtml(item.direction || '—')}</td>
          <td><span class="qbot-status ${valid ? 'ok' : 'bad'}">${escapeHtml(status)}</span></td>
          <td>${escapeHtml(result)}</td>
          <td>${escapeHtml(item.duration_minutes ?? '—')}m</td>
          <td>${escapeHtml(item.source || '—')}</td>
          <td>${escapeHtml(item.model_training_source || '—')}</td>
          <td>${escapeHtml(formatUtc(item.created_at))}</td>
          <td>${escapeHtml(item.model_version || '—')}</td>
        </tr>`;
    }).join('');
    return `<div class="scroll"><table class="qbot-table"><thead><tr><th>Pair</th><th>Direction</th><th>Validity</th><th>Result</th><th>Horizon</th><th>Candle source</th><th>Model source</th><th>Created · UTC</th><th>Model version</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  function renderSkillsPage() {
    main.innerHTML = `
      <div class="title qbot-page-title"><span class="qbot-eyebrow">REFERENCE ONLY</span><h1>Strategy catalog</h1></div>
      <section class="card qbot-catalog-notice">
        <h2>Definitions only</h2>
        <p>These names and descriptions are archive metadata. This UI does not execute these skills or verify their backtests. The old hard-coded 21-day results and performance figures have been removed rather than presented as live evidence.</p>
      </section>
      <section class="qbot-skills-grid">
        ${SKILL_CATALOG.map(skill => `
          <article class="card qbot-skill-card">
            <span class="qbot-skill-id">#${skill.id}</span>
            <h2>${escapeHtml(skill.name)}</h2>
            <p>${escapeHtml(skill.description)}</p>
            <small>Not executed by this build</small>
          </article>`).join('')}
      </section>`;
  }

  function render() {
    if (!state.authReady || !state.authUser) {
      renderAuthGate();
      return;
    }
    renderHeader();
    if (state.page === 'history') renderHistoryPage();
    else if (state.page === 'skills') renderSkillsPage();
    else renderMarketPage();
  }

  function setPage(page) {
    if (!['market', 'history', 'skills'].includes(page)) return;
    state.page = page;
    render();
    if (page === 'history') loadHistory(state.symbol);
  }

  async function loadHealth() {
    try {
      const result = await apiGet('status');
      if (!result || typeof result !== 'object' || !result.readiness || typeof result.readiness !== 'object') {
        throw new Error('Authenticated Supabase status did not include market readiness.');
      }
      state.health = result;
      state.healthFetchedAt = Date.now();
      state.healthError = null;
      for (const symbol of PAIRS) state.diagnostics[symbol] = result;
    } catch (error) {
      state.health = null;
      state.healthFetchedAt = null;
      state.healthError = error;
    }
    render();
  }

  async function loadPair(symbol, force = false) {
    if (!PAIRS.includes(symbol) || state.loading.has(symbol)) return;
    const healthAgeMs = state.healthFetchedAt === null ? Infinity : Date.now() - state.healthFetchedAt;
    if (!state.health || !Number.isFinite(healthAgeMs) || healthAgeMs > 60_000) await loadHealth();
    const existing = state.markets[symbol];
    const existingAge = existing?.data ? Date.now() - existing.data.latestAt : Infinity;
    if (!force && existing?.status === 'fresh' && existingAge < 45_000) return;
    state.loading.add(symbol);
    state.markets[symbol] = { status: 'loading', data: existing?.data || null, error: null };
    if (symbol === state.symbol) render();
    try {
      const payload = await apiGet('market', { symbol });
      const marketDisplayAllowed = await SupabaseAuth.marketDataDisplayAllowed();
      const data = MarketData.validateAuthenticatedMarketPayload(
        payload,
        symbol,
        state.health,
        Date.now(),
        MAX_AGE_MS / 1_000,
        marketDisplayAllowed
      );
      const oldLast = existing?.data?.candles?.at(-1);
      const newLast = data.candles.at(-1);
      state.markets[symbol] = { status: 'fresh', data, error: null };
      if (state.scan?.symbol === symbol && (
        state.scan.latestAt !== data.latestAt
        || state.scan.source !== data.source
        || state.scan.fingerprint !== data.fingerprint
        || oldLast?.c !== newLast?.c
      )) state.scan = null;
    } catch (error) {
      state.markets[symbol] = { status: 'blocked', data: null, error };
      if (state.scan?.symbol === symbol) state.scan = null;
    } finally {
      state.loading.delete(symbol);
      if (symbol === state.symbol) render();
      else if (state.page === 'market') renderWatchlistOnly();
    }
  }

  function renderWatchlistOnly() {
    const container = document.querySelector('.qbot-watchlist');
    if (!container) return;
    container.innerHTML = PAIRS.map(symbol => renderWatchCard(symbol)).join('');
  }

  async function loadDiagnostic(symbol) {
    if (!PAIRS.includes(symbol) || state.diagnosticLoading.has(symbol)) return;
    state.diagnosticLoading.add(symbol);
    try {
      const healthAgeMs = state.healthFetchedAt === null ? Infinity : Date.now() - state.healthFetchedAt;
      if (!state.health || !Number.isFinite(healthAgeMs) || healthAgeMs > 60_000) await loadHealth();
      state.diagnostics[symbol] = state.health || { error: state.healthError || new Error('Supabase model readiness is unavailable.') };
    } catch (error) {
      state.diagnostics[symbol] = { error };
    } finally {
      state.diagnosticLoading.delete(symbol);
      if (symbol === state.symbol && state.page === 'market') render();
    }
  }

  async function loadHistory(symbol) {
    if (!PAIRS.includes(symbol) || state.historyLoading.has(symbol)) return;
    state.historyLoading.add(symbol);
    try {
      const payload = await apiGet('history');
      if (!Array.isArray(payload?.predictions)) throw new Error('Supabase history did not return a prediction list.');
      const rows = payload.predictions.filter(row => row && compact(row.symbol) === compact(symbol));
      state.histories[symbol] = { rows, error: null };
    } catch (error) {
      state.histories[symbol] = { rows: [], error };
    } finally {
      state.historyLoading.delete(symbol);
      if (symbol === state.symbol && state.page === 'history') render();
    }
  }

  async function refreshAll(force = true) {
    if (!state.authReady || !state.authUser) {
      render();
      return;
    }
    await loadHealth();
    await Promise.allSettled([
      ...PAIRS.map(symbol => loadPair(symbol, force)),
      loadDiagnostic(state.symbol),
      loadHistory(state.symbol)
    ]);
  }

  function runScan() {
    const entry = marketEntry(state.symbol);
    if (!entry) {
      state.scan = null;
      render();
      return;
    }
    const result = MarketData.patternScan(entry.candles, state.horizon, pipSize(state.symbol));
    state.scan = {
      symbol: state.symbol,
      horizon: state.horizon,
      source: entry.source,
      latestAt: entry.latestAt,
      fingerprint: entry.fingerprint,
      entryPrice: entry.candles.at(-1).c,
      at: Date.now(),
      result
    };
    render();
  }

  function openHelp() {
    dialog.innerHTML = `
      <div class="spread"><h2>Data and prediction limits</h2><button type="button" data-action="close-dialog" aria-label="Close">Close</button></div>
      <p>Prices are shown only after the market API's exact source label, pair, timestamps, freshness, and one-minute OHLC values pass validation. A failed check hides the series; there is no seed, demo, replay, or random-price fallback.</p>
      <p>The local pattern scan is experimental and computed only from validated candles. Its agreement count is not a win probability. This build does not create backend predictions, simulate outcomes, or publish archived performance metrics.</p>
      <p>Stored API history is displayed with its raw candle/model source labels. Different labels such as “Twelve Data” and “TwelveData” are not treated as equivalent.</p>
      <button type="button" class="primary" data-action="close-dialog">Close</button>`;
    dialog.showModal();
  }

  header.addEventListener('click', event => {
    const pageButton = event.target.closest('[data-page]');
    if (pageButton) {
      setPage(pageButton.dataset.page);
      return;
    }
    const action = event.target.closest('[data-action]')?.dataset.action;
    if (action === 'refresh') refreshAll(true);
    if (action === 'help') openHelp();
    if (action === 'sign-out') {
      state.authBusy = true;
      SupabaseAuth.signOut().finally(() => {
        state.authUser = null;
        state.authReady = true;
        state.authConfigured = true;
        state.authError = null;
        state.health = null;
        state.healthError = null;
        state.healthFetchedAt = null;
        state.markets = Object.create(null);
        state.histories = Object.create(null);
        state.diagnostics = Object.create(null);
        state.scan = null;
        state.authBusy = false;
        render();
      });
    }
  });

  main.addEventListener('submit', async event => {
    const form = event.target.closest('#qbotLoginForm');
    if (!form) return;
    event.preventDefault();
    const email = form.querySelector('[name="email"]')?.value || '';
    const password = form.querySelector('[name="password"]')?.value || '';
    state.authBusy = true;
    state.authError = null;
    render();
    try {
      const signedInUser = await SupabaseAuth.signIn(email, password);
      if (!signedInUser || !signedInUser.id) throw new Error('Supabase sign-in did not return a user session.');
      state.authUser = signedInUser;
      state.authReady = true;
      state.authConfigured = true;
      state.authError = null;
      state.health = null;
      state.healthError = null;
      state.healthFetchedAt = null;
      render();
      await refreshAll(true);
    } catch (error) {
      state.authUser = null;
      state.authReady = true;
      state.authConfigured = true;
      state.authError = error;
      render();
    } finally {
      state.authBusy = false;
      if (!state.authUser) render();
    }
  });

  main.addEventListener('click', event => {
    const pairButton = event.target.closest('[data-pair]');
    if (pairButton) {
      state.symbol = pairButton.dataset.pair;
      state.scan = null;
      render();
      Promise.allSettled([loadPair(state.symbol, true), loadDiagnostic(state.symbol), loadHistory(state.symbol)]);
      return;
    }
    const action = event.target.closest('[data-action]')?.dataset.action;
    if (action === 'scan') runScan();
    if (action === 'refresh') refreshAll(true);
    if (action === 'help') openHelp();
  });

  main.addEventListener('change', event => {
    if (event.target.id === 'pairSelect' && PAIRS.includes(event.target.value)) {
      state.symbol = event.target.value;
      state.scan = null;
      render();
      Promise.allSettled([loadPair(state.symbol, true), loadDiagnostic(state.symbol), loadHistory(state.symbol)]);
    }
    if (event.target.id === 'timeframeSelect') {
      const timeframe = Number(event.target.value);
      if (TIMEFRAMES.includes(timeframe)) {
        state.timeframe = timeframe;
        render();
      }
    }
    if (event.target.id === 'horizonSelect') {
      const horizon = Number(event.target.value);
      if (HORIZONS.includes(horizon)) {
        state.horizon = horizon;
        state.scan = null;
        render();
        loadDiagnostic(state.symbol);
      }
    }
  });

  dialog.addEventListener('click', event => {
    if (event.target === dialog || event.target.closest('[data-action="close-dialog"]')) dialog.close();
  });

  window.addEventListener('resize', () => {
    if (state.page !== 'market') return;
    const entry = marketEntry(state.symbol);
    const rows = entry ? MarketData.resampleCandles(entry.candles, state.timeframe) : [];
    if (rows.length >= 15) drawChart(rows);
  });

  render();
  async function bootAuth() {
    try {
      state.authUser = await SupabaseAuth.initialize();
      state.authConfigured = true;
      state.authError = null;
    } catch (error) {
      state.authUser = null;
      state.authConfigured = false;
      state.authError = error;
    }
    state.authReady = true;
    render();
    if (state.authUser) await refreshAll(true);
  }
  bootAuth();
  window.setInterval(() => {
    if (state.authUser) refreshAll(false);
  }, POLL_MS);
})();

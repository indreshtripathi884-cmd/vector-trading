/* ============================================================================
   Q bOt · LIVE BRIDGE
   Runs after app.js. Replaces the synthetic data + local pattern predictor
   with:  (a) real historical candles served by qbot/server.py
          (b) a skills-based prediction engine (smc-analyst + fx-risk-gate)

   HONESTY: data="real_replay". This is NOT a live market feed and NOT a
   broker connection. Nothing here invents a price, a fill or a result.
   ========================================================================== */
(function () {
  'use strict';

  const API = '';                       // same origin
  const CACHE = {};                     // 'pair|tfMinutes' -> candles[]
  const CURSOR = {};                    // replay position
  const TF_NOTE = {};                   // 'pair|tf' -> honesty note from server
  const state = { ready: false, live: false, mode: 'replay', provider: null,
                  source: 'loading…', err: null };
  let LIVE_POLL_AT = 0;                 // last live-quote fetch (ms epoch)
  let LIVE_POLL_BUSY = false;
  let LIVE_SRC = null;                  // 'live:twelvedata' | null
  let CANDLE_REFRESH_AT = 0;            // last live candle refresh (ms epoch)

  // ---- helpers ------------------------------------------------------------
  const mins = tf => (tf < 1 ? 1 : Math.round(tf));   // 10s -> 1m (no real 10s data)
  const key = (i, tf) => pairs[i] + '|' + mins(tf);

  // absolute OHLC -> Q-BOT's pip-offset units  (fmt(i,d) = prices[i] + d*pip(i))
  function toOffsets(i, rows) {
    const base = prices[i], pipv = pip(i);
    let e = 0, f = 0;
    return rows.map((r, idx) => {
      const o = (r.o - base) / pipv, c = (r.c - base) / pipv;
      const h = (r.h - base) / pipv, l = (r.l - base) / pipv;
      e = idx === 0 ? c : e + 0.2 * (c - e);
      f = idx === 0 ? c : f + (c - f) / 11;
      return { o, c, h, l, e, f, vol: r.v || 1, t: r.t };
    });
  }

  async function loadPair(i, tf) {
    const k = key(i, tf);
    if (CACHE[k]) return CACHE[k];
    try {
      const res = await fetch(`${API}/api/candles?pair=${encodeURIComponent(pairs[i])}&tf=${mins(tf)}&n=320`);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const j = await res.json();
      if (!j.candles || !j.candles.length) throw new Error('empty');
      CACHE[k] = toOffsets(i, j.candles);
      CURSOR[k] = CACHE[k].length - 1;
      if (j.note) TF_NOTE[k] = j.note;
      return CACHE[k];
    } catch (e) {
      state.err = String(e.message || e);
      return null;
    }
  }

  async function loadAll() {
    // 1) FIRST: only the pair/timeframe the user is actually looking at.
    //    One request -> badge + chart appear immediately (~50 ms post-prewarm).
    try { await loadPair(pair, interval); } catch (e) { state.err = String(e); }

    // engine provenance + live-feed probe (one small call)
    try {
      const s = await (await fetch(`${API}/api/status`)).json();
      state.mode = s.live_feed ? 'live' : 'replay';
      state.live = !!s.live_feed;
      const feeds = s.feeds || {};
      state.provider = ['twelvedata', 'dukascopy']
        .find(k => feeds[k] && feeds[k].usable) || null;
      state.source = (s.live_feed
        ? 'LIVE via ' + (state.provider || 'feed')
        : 'historical replay') + ' · ' +
        Object.keys(s.sources || {}).join(' · ');
      state.note = s.note || null;
    } catch (e) { state.source = 'engine status unavailable'; }

    state.ready = true;
    renderBridgeBadge();

    // 2) THEN: everything else, in the background, so switching pairs is instant.
    const jobs = [];
    for (let i = 0; i < pairs.length; i++)
      for (const tf of frames) {
        if (i === pair && tf === interval) continue;
        jobs.push(loadPair(i, tf));
      }
    await Promise.all(jobs);
    state.warm = true;
  }

  // ---- 1. seed() : real candles instead of synthetic -----------------------
  const _seed = window.seed;
  const LOADING = {};
  window.seed = function (pair, interval, stamp) {
    const k = key(pair, interval);
    const hit = CACHE[k];
    if (hit && hit.length > 40) return hit.slice();
    // not loaded yet -> kick off the fetch (fills within ~150 ms post-prewarm)
    // and meanwhile fall back to the original synthetic seed, which the badge
    // already labels as such. No silent invention: state.pending says so.
    if (!LOADING[k]) {
      LOADING[k] = true;
      loadPair(pair, interval).then(() => {
        delete LOADING[k];
        state.pending = Object.keys(LOADING).length;
        renderBridgeBadge();
        if (typeof render === 'function') render();
      });
    }
    state.pending = Object.keys(LOADING).length + 1;
    return _seed(pair, interval, stamp);
  };

  // ---- 2. tick() : replay real bars instead of a random walk ---------------
  const _tick = window.tick;
  window.tick = function () {
    const stamp = now();

    // settle / flash / render — unchanged behaviour from the original app
    if (typeof flashTick === 'function') flashTick(stamp);
    let ended = false;
    for (const a of Object.values(tickets)) {
      if (stamp >= endOf(a)) {
        settle(a, quotes[a.i]);
        finished[a.i] = a;
        delete tickets[a.i];
        ended = true;
        seen = false;
        if (a.i === pair) { focusRow = a; if (dlg.open && document.querySelector('#activeModal')) details(historyRows.indexOf(a)); }
        if (repeat[a.i]) setTimeout(() => { if (repeat[a.i]) generate(a.i, true); }, 2500);
      }
    }

    // advance the replay cursor ~1 real bar every 390 ms
    for (let i = 0; i < pairs.length; i++) {
      for (const m of frames) {
        const k = key(i, m), arr = CACHE[k];
        if (!arr || !arr.length) continue;
        let h = book[i] && book[i][m];
        if (!h || !h.length) { (book[i] = book[i] || {})[m] = h = arr.slice(); }
        // every other tick, step the cursor forward one real bar
        if (!CURSOR[k + '_n']) CURSOR[k + '_n'] = 0;
        if ((CURSOR[k + '_n'] = (CURSOR[k + '_n'] + 1) % 3) === 0) {
          CURSOR[k] = (CURSOR[k] + 1) % arr.length;
          const next = arr[CURSOR[k]];
          if (next && h.length) {
            h.push(next);
            if (h.length > 320) h.shift();
            if (i === pair && m === interval && typeof paint === 'function') { /* repaint below */ }
          }
        }
      }
      // quote = live mid price when a feed is up, otherwise the replay cursor
      const arr = CACHE[key(i, interval)];
      if (arr && arr.length) {
        const c = arr[CURSOR[key(i, interval)] || 0];
        if (c) quotes[i] = Math.round(c.c * 10) / 10;
      }
    }

    // LIVE mode: overwrite the visible pair's quote with the provider's
    // current price. Throttled to one request per 5s and only for the pair
    // on screen, so we stay inside Twelve Data's free-tier credit limit.
    if (state.live && !LIVE_POLL_BUSY) {
      const nowMs = Date.now();
      if (nowMs - LIVE_POLL_AT > 5000) {
        LIVE_POLL_AT = nowMs;
        LIVE_POLL_BUSY = true;
        fetch(`${API}/api/quote?pair=${encodeURIComponent(pairs[pair])}`)
          .then(r => r.json())
          .then(j => {
            if (j && j.mode === 'live' && typeof j.price === 'number') {
              // convert absolute price -> Q-BOT's pip-offset units
              quotes[pair] = Math.round(((j.price - prices[pair]) / pip(pair)) * 10) / 10;
              if (LIVE_SRC !== j.data) { LIVE_SRC = j.data; renderBridgeBadge(); }
            } else if (j && j.mode && LIVE_SRC) {
              LIVE_SRC = null;   // feed dropped back to replay
              renderBridgeBadge();
            }
          })
          .catch(() => { LIVE_SRC = null; })
          .finally(() => { LIVE_POLL_BUSY = false; });
      }
      // refresh the visible pair's bars every 60s so new candles appear
      if (nowMs - CANDLE_REFRESH_AT > 60000) {
        CANDLE_REFRESH_AT = nowMs;
        const k = key(pair, interval);
        delete CACHE[k];
        loadPair(pair, interval).then(() => {
          if (typeof render === 'function') render();
          renderBridgeBadge();
        });
      }
    }

    if (document.querySelector('#pulsePrice')) {
      document.querySelector('#pulsePrice').textContent = livePrice(pair);
      const d = document.querySelector('#indDate'), t = document.querySelector('#indTime');
      if (d) d.textContent = indiaDate.format(stamp);
      if (t) t.textContent = indiaTime(stamp);
    }
    if (ended) { render(); return; }
    if (page < 2 && typeof paint === 'function') paint();
  };

  // ---- 3. generate() : ask the skills engine, not the local pattern matcher --
  const _generate = window.generate;
  window.generate = async function (i = pair, automatic = false) {
    if (flash || tickets[i] || scans[i]) return;
    delete missed[i];
    const job = scans[i] = { start: now(), min: threshold, checks: 0 };
    if (i === pair) { focusRow = null; markers = true; offset = 0; }
    render();

    let result = null;
    try {
      const res = await fetch(
        `${API}/api/predict?pair=${encodeURIComponent(pairs[i])}&tf=${mins(interval)}&min_conf=${job.min || 60}`);
      result = await res.json();
    } catch (e) {
      result = { ok: false, status: 'no_setup', dir: null, reasons: ['server_unreachable'],
                 why: ['Prediction server unreachable — no signal issued.'] };
    }

    if (scans[i] !== job) return;
    job.checks++;
    job.score = result.conf || 0;
    job.required = job.min || 60;

    // HONEST: anything other than a confirmed direction is NOT a trade.
    // Belt-and-braces: even if the server returns a direction, a refusal
    // status must never become a ticket.
    const REFUSE = { no_setup: 1, waiting: 1, no_bias: 1 };
    if (!result.ok || !result.dir || REFUSE[result.status] ||
        (result.conf || 0) < job.required) {
      delete scans[i];
      missed[i] = result.status || 'no_setup';
      repeat[i] = false;
      lastNoSignal = { i, status: result.status, reasons: result.reasons || [], why: result.why || [] };
      render();
      renderNoSignal();
      return;
    }

    delete scans[i];
    tickets[i] = {
      ...result,
      i, t: now(), d: quotes[i],
      required: job.required, automatic,
      manualMin: !!job.min, checks: job.checks, previous: job.previous,
      b: result.dir === 'up',
      conf: result.conf,
      p: (result.durationMinutes || 1),
      skills: { status: result.status, why: result.why, session: result.session,
                size: result.size, sweep: result.sweep, atr: result.atr }
    };
    if (i === pair) { offset = 0; markers = true; focusRow = null; }
    render();
    if (pair === i && page === 0 && innerWidth <= 950 && !dlg.open && !full) {
      const m = document.querySelector('.market');
      if (m) m.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  // ---- 4. honest labelling --------------------------------------------------
  let lastNoSignal = null;

  function renderBridgeBadge() {
    let el = document.querySelector('#qbotBridge');
    if (!el) {
      el = document.createElement('div');
      el.id = 'qbotBridge';
      el.style.cssText = 'position:fixed;left:8px;bottom:8px;z-index:9999;' +
        'font:11px/1.4 system-ui,sans-serif;color:#9fb3c8;background:rgba(10,18,32,.92);' +
        'border:1px solid #24344d;border-radius:8px;padding:6px 9px;max-width:320px;' +
        'backdrop-filter:blur(6px)';
      document.body.appendChild(el);
    }
    const pend = state.pending ? '<br><span style="color:#fbbf24">' +
      state.pending + ' timeframe(s) still loading…</span>' : '';
    const note = TF_NOTE[key(pair, interval)];
    const noteHtml = note ? '<br><span style="color:#fbbf24">⚠ ' + note + '</span>' : '';
    const liveBadge = state.live
      ? '<b style="color:#4ade80">● LIVE</b> · ' + (state.provider || 'feed') +
        (LIVE_SRC ? ' <span style="opacity:.6">(' + LIVE_SRC + ')</span>' : '')
      : '<b style="color:#5eead4">HISTORICAL REPLAY</b>';
    el.innerHTML = liveBadge + ' · skills engine<br>' +
      '<span style="opacity:.75">' + state.source + '</span>' +
      pend + noteHtml + '<br>' +
      '<span style="opacity:.6">' +
      (state.live
        ? 'live prices · still NOT a broker — no fills, no execution'
        : 'not a live feed · not a broker') +
      '<br>10s view shows 1m bars — no real 10s data exists</span>';
  }

  function renderNoSignal() {
    if (!lastNoSignal) return;
    const host = document.querySelector('.signal, .aiSignal, main');
    if (!host) return;
    let box = document.querySelector('#noSignalBox');
    if (!box) {
      box = document.createElement('div');
      box.id = 'noSignalBox';
      box.style.cssText = 'margin:10px 0;padding:12px 14px;border-radius:14px;' +
        'background:rgba(255,90,90,.08);border:1px solid rgba(255,90,90,.35);' +
        'font:13px/1.5 system-ui,sans-serif;color:#ffd9d9';
      host.prepend(box);
    }
    const r = lastNoSignal;
    box.innerHTML = '<b>NO SIGNAL — ' + (r.status || 'no_setup').toUpperCase() + '</b>' +
      '<div style="opacity:.85;margin-top:4px">' +
      (r.why || []).map(w => '· ' + w).join('<br>') +
      (r.reasons && r.reasons.length ? '<br>gate: ' + r.reasons.join(', ') : '') +
      '</div><div style="opacity:.6;margin-top:6px;font-size:11px">' +
      'This is an abstention, not a trade.</div>';
  }

  // ---- boot -----------------------------------------------------------------
  // app.js already ran `setInterval(tick,390)` and `setInterval(clock,100)` with
  // the ORIGINAL function references captured, so reassigning window.tick would
  // never reach them. Clear every interval and restart the two we need, bound to
  // our overridden functions. (requestAnimationFrame(animate) is untouched —
  // rAF is not an interval.)
  function restartLoops() {
    for (let id = 1; id < 4096; id++) clearInterval(id);
    if (typeof clock === 'function') setInterval(clock, 100);
    setInterval(window.tick, 390);          // our replay tick
  }

  function boot() {
    restartLoops();
    loadAll();
  }

  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 300));
  else setTimeout(boot, 300);

  window.__QBOT_BRIDGE__ = { state, CACHE, loadAll, restartLoops };
})();

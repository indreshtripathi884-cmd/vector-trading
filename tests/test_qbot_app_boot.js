'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const MarketData = require('../source/site/market-data.js');

class FakeElement {
  constructor() {
    this.innerHTML = '';
    this.listeners = Object.create(null);
  }
  addEventListener(type, callback) {
    this.listeners[type] = callback;
  }
  getBoundingClientRect() {
    return { width: 0, height: 0 };
  }
}

test('Q-bot boots to a sign-in gate when Supabase configuration is unavailable and makes no unauthenticated requests', async () => {
  const header = new FakeElement();
  const main = new FakeElement();
  const dialog = new FakeElement();
  const elements = new Map([['header', header], ['main', main], ['dialog', dialog]]);
  const requests = [];
  const fakeWindow = {
    QbotMarketData: MarketData,
    QbotSupabaseAuth: {
      async initialize() { throw new Error('Supabase client configuration could not be loaded.'); },
      async request(...args) { requests.push(args); throw new Error('should not request without a user session'); },
      async signIn() { throw new Error('not used'); },
      async signOut() {}
    },
    devicePixelRatio: 1,
    addEventListener() {},
    setInterval() { return 1; }
  };
  const fakeDocument = {
    body: { innerHTML: '' },
    querySelector(selector) { return elements.get(selector) || null; },
    getElementById() { return null; }
  };
  const context = {
    window: fakeWindow,
    document: fakeDocument,
    URLSearchParams,
    Date,
    console
  };

  vm.runInNewContext(fs.readFileSync(path.resolve(__dirname, '../source/site/app.js'), 'utf8'), context);
  await new Promise(resolve => setImmediate(resolve));
  await new Promise(resolve => setImmediate(resolve));

  assert.match(main.innerHTML, /Sign in to Q-bot/);
  assert.match(main.innerHTML, /Supabase client configuration could not be loaded/);
  assert.match(main.innerHTML, /type="password"/);
  assert.deepEqual(requests, []);
  assert.doesNotMatch(header.innerHTML, /Server history|Strategy catalog/);
});

test('authenticated Q-bot reads only status, market, and history views and withholds stale candles', async () => {
  const header = new FakeElement();
  const main = new FakeElement();
  const dialog = new FakeElement();
  const elements = new Map([['header', header], ['main', main], ['dialog', dialog]]);
  const views = [];
  const newest = new Date(Date.now() - 132_000).toISOString();
  const readiness = {
    market_data: 'STALE',
    newest_candle: newest,
    active_models: 0,
    prediction_engine: 'NOT READY',
    one_month_coverage: 'NOT READY'
  };
  const fakeWindow = {
    QbotMarketData: MarketData,
    QbotSupabaseAuth: {
      async initialize() { return { id: 'user-1', email: 'owner@example.test' }; },
      async request(view, params) {
        views.push({ view, params });
        if (view === 'status') return { readiness, models: [], provider: { ai: 'CATALOG VERIFIED; INFERENCE UNVERIFIED' }, engine_active: false };
        if (view === 'market') return {
          symbol: params.symbol,
          available: true,
          source: 'Twelve Data',
          candles: Array.from({ length: 20 }, (_, index) => ({
            candle_time: new Date(Date.now() - (20 - index) * 60_000).toISOString(),
            open: 1.08, high: 1.0801, low: 1.0799, close: 1.08, volume: null, source: 'Twelve Data'
          }))
        };
        if (view === 'history') return { predictions: [] };
        throw new Error(`Unexpected view: ${view}`);
      },
      async signIn() { throw new Error('not used'); },
      async signOut() {},
      async marketDataDisplayAllowed() { return false; }
    },
    devicePixelRatio: 1,
    addEventListener() {},
    setInterval() { return 1; }
  };
  const fakeDocument = {
    body: { innerHTML: '' },
    querySelector(selector) { return elements.get(selector) || null; },
    getElementById() { return null; }
  };
  const context = { window: fakeWindow, document: fakeDocument, URLSearchParams, Date, console };

  vm.runInNewContext(fs.readFileSync(path.resolve(__dirname, '../source/site/app.js'), 'utf8'), context);
  await new Promise(resolve => setTimeout(resolve, 5));
  await new Promise(resolve => setTimeout(resolve, 5));

  assert.match(main.innerHTML, /Market data withheld/);
  assert.match(main.innerHTML, /about \d+s old/);
  assert.match(main.innerHTML, /data-action="scan" disabled/);
  assert.match(header.innerHTML, /Market data STALE/);
  assert.ok(views.some(item => item.view === 'status'));
  assert.ok(views.some(item => item.view === 'market' && item.params.symbol === 'EUR/USD'));
  assert.ok(views.some(item => item.view === 'history'));
  assert.ok(views.every(item => ['status', 'market', 'history'].includes(item.view)));
  assert.doesNotMatch(main.innerHTML, /1\.08000/);
});

test('login form hands credentials to Supabase Auth and then uses the authenticated read contract', async () => {
  const header = new FakeElement();
  const main = new FakeElement();
  const dialog = new FakeElement();
  const elements = new Map([['header', header], ['main', main], ['dialog', dialog]]);
  const views = [];
  const signInCalls = [];
  const readiness = {
    market_data: 'STALE',
    newest_candle: new Date(Date.now() - 132_000).toISOString(),
    active_models: 0,
    prediction_engine: 'NOT READY',
    one_month_coverage: 'NOT READY'
  };
  const fakeWindow = {
    QbotMarketData: MarketData,
    QbotSupabaseAuth: {
      async initialize() { return null; },
      async signIn(email, password) {
        signInCalls.push({ email, password });
        return { id: 'user-1', email };
      },
      async signOut() {},
      async marketDataDisplayAllowed() { return false; },
      async request(view, params) {
        views.push({ view, params });
        if (view === 'status') return { readiness, models: [], provider: { ai: 'CATALOG VERIFIED; INFERENCE UNVERIFIED' }, engine_active: false };
        if (view === 'market') return { symbol: params.symbol, available: true, source: 'Twelve Data', candles: [] };
        if (view === 'history') return { predictions: [] };
        throw new Error(`Unexpected view: ${view}`);
      }
    },
    devicePixelRatio: 1,
    addEventListener() {},
    setInterval() { return 1; }
  };
  const fakeDocument = {
    body: { innerHTML: '' },
    querySelector(selector) { return elements.get(selector) || null; },
    getElementById() { return null; }
  };
  const context = { window: fakeWindow, document: fakeDocument, URLSearchParams, Date, console };

  vm.runInNewContext(fs.readFileSync(path.resolve(__dirname, '../source/site/app.js'), 'utf8'), context);
  await new Promise(resolve => setImmediate(resolve));
  assert.match(main.innerHTML, /Sign in to Q-bot/);
  assert.deepEqual(views, []);

  const form = {
    querySelector(selector) {
      if (selector === '[name="email"]') return { value: 'owner@example.test' };
      if (selector === '[name="password"]') return { value: 'private-password' };
      return null;
    }
  };
  const event = {
    target: { closest(selector) { return selector === '#qbotLoginForm' ? form : null; } },
    preventDefault() {}
  };
  await main.listeners.submit(event);

  assert.deepEqual(signInCalls, [{ email: 'owner@example.test', password: 'private-password' }]);
  assert.match(header.innerHTML, /owner@example\.test/);
  assert.match(main.innerHTML, /Market data withheld/);
  assert.match(main.innerHTML, /STALE/);
  assert.doesNotMatch(main.innerHTML, /Sign in to Q-bot|private-password/);
  assert.ok(views.some(item => item.view === 'status'));
  assert.ok(views.some(item => item.view === 'market' && item.params.symbol === 'EUR/USD'));
  assert.ok(views.some(item => item.view === 'history'));
});

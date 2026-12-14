'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const QbotAuthModule = require('../source/site/supabase-auth.js');

const CONFIG = {
  supabaseUrl: 'https://project.supabase.co',
  publishableKey: 'sb_publishable_test_key'
};

class MemoryStorage {
  constructor() { this.values = new Map(); }
  getItem(key) { return this.values.get(key) || null; }
  setItem(key, value) { this.values.set(key, String(value)); }
  removeItem(key) { this.values.delete(key); }
}

function response(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() { return body; }
  };
}

function configResponse() {
  return response(CONFIG);
}

function loadConfigHandler(env) {
  const file = path.resolve(__dirname, '../api/supabase-config.js');
  const source = fs.readFileSync(file, 'utf8').replace('export default function handler', 'function handler');
  const context = { process: { env }, URL, Buffer };
  vm.runInNewContext(`${source}\nglobalThis.__handler = handler;`, context);
  return context.__handler;
}

function makeVercelResponse() {
  return {
    headers: Object.create(null),
    statusCode: null,
    body: null,
    setHeader(name, value) { this.headers[name.toLowerCase()] = value; },
    status(code) { this.statusCode = code; return this; },
    json(body) { this.body = body; return this; }
  };
}

test('serves only the existing public Supabase URL and publishable key, never a service credential', () => {
  const handler = loadConfigHandler({
    VITE_SUPABASE_URL: CONFIG.supabaseUrl,
    VITE_SUPABASE_ANON_KEY: CONFIG.publishableKey,
    SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_server_only'
  });
  const res = makeVercelResponse();
  handler({ method: 'GET' }, res);

  assert.equal(res.statusCode, 200);
  assert.equal(res.body.supabaseUrl, CONFIG.supabaseUrl);
  assert.equal(res.body.publishableKey, CONFIG.publishableKey);
  assert.equal(res.body.marketDataDisplayAllowed, false);
  assert.equal(res.headers['cache-control'], 'no-store, max-age=0');
  assert.doesNotMatch(JSON.stringify(res.body), /sb_secret_server_only|SERVICE_ROLE/);
});

test('refuses non-publishable Supabase credentials and non-HTTPS project URLs', () => {
  const badKeyHandler = loadConfigHandler({
    VITE_SUPABASE_URL: CONFIG.supabaseUrl,
    VITE_SUPABASE_ANON_KEY: 'sb_secret_not_public'
  });
  const badKeyResponse = makeVercelResponse();
  badKeyHandler({ method: 'GET' }, badKeyResponse);
  assert.equal(badKeyResponse.statusCode, 503);

  const badUrlHandler = loadConfigHandler({
    VITE_SUPABASE_URL: 'http://project.supabase.co',
    VITE_SUPABASE_ANON_KEY: CONFIG.publishableKey
  });
  const badUrlResponse = makeVercelResponse();
  badUrlHandler({ method: 'GET' }, badUrlResponse);
  assert.equal(badUrlResponse.statusCode, 503);
});

test('signs in through Supabase Auth and uses the user JWT for read-only fx-client requests', async () => {
  const storage = new MemoryStorage();
  const calls = [];
  const fetchImpl = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (url === '/api/supabase-config') return configResponse();
    if (String(url).includes('/auth/v1/token?grant_type=password')) {
      assert.equal(JSON.parse(options.body).email, 'owner@example.test');
      assert.equal(JSON.parse(options.body).password, 'never-store-this-password');
      return response({
        access_token: 'user-access-token',
        refresh_token: 'user-refresh-token',
        expires_in: 3_600,
        user: { id: 'user-1', email: 'owner@example.test' }
      });
    }
    if (String(url).includes('/functions/v1/fx-client?')) {
      assert.equal(options.method, 'GET');
      assert.equal(options.headers.Authorization, 'Bearer user-access-token');
      assert.equal(options.headers.apikey, CONFIG.publishableKey);
      assert.equal(options.credentials, 'omit');
      return response({ readiness: { market_data: 'FRESH' } });
    }
    throw new Error(`Unexpected request: ${url}`);
  };
  const auth = QbotAuthModule.createQbotSupabaseAuth({ fetchImpl, storage });

  assert.equal(await auth.initialize(), null);
  const user = await auth.signIn(' owner@example.test ', 'never-store-this-password');
  assert.deepEqual(user, { id: 'user-1', email: 'owner@example.test' });
  const status = await auth.request('status');

  assert.equal(status.readiness.market_data, 'FRESH');
  assert.ok(calls.some(call => String(call.url).includes('/auth/v1/token?grant_type=password')));
  assert.ok(calls.some(call => String(call.url).includes('/functions/v1/fx-client?view=status')));
  assert.doesNotMatch(storage.getItem('qbot.supabase.session.v1'), /never-store-this-password/);
  assert.ok(calls.every(call => !String(call.url).includes('never-store-this-password')));
});

test('refreshes an expired API session once after fx-client returns 401', async () => {
  const storage = new MemoryStorage();
  const accessTokens = [];
  let protectedCalls = 0;
  const fetchImpl = async (url, options = {}) => {
    if (url === '/api/supabase-config') return configResponse();
    if (String(url).includes('/auth/v1/token?grant_type=password')) {
      return response({
        access_token: 'old-access-token', refresh_token: 'refresh-token', expires_in: 3_600,
        user: { id: 'user-1', email: 'owner@example.test' }
      });
    }
    if (String(url).includes('/auth/v1/token?grant_type=refresh_token')) {
      assert.equal(JSON.parse(options.body).refresh_token, 'refresh-token');
      return response({
        access_token: 'new-access-token', refresh_token: 'new-refresh-token', expires_in: 3_600,
        user: { id: 'user-1', email: 'owner@example.test' }
      });
    }
    if (String(url).includes('/functions/v1/fx-client?')) {
      accessTokens.push(options.headers.Authorization);
      protectedCalls += 1;
      if (protectedCalls === 1) return response({ error: 'Session expired' }, 401);
      return response({ readiness: { market_data: 'STALE' } });
    }
    throw new Error(`Unexpected request: ${url}`);
  };
  const auth = QbotAuthModule.createQbotSupabaseAuth({ fetchImpl, storage });
  await auth.initialize();
  await auth.signIn('owner@example.test', 'password');
  const result = await auth.request('market', { symbol: 'EUR/USD' });

  assert.equal(result.readiness.market_data, 'STALE');
  assert.deepEqual(accessTokens, ['Bearer old-access-token', 'Bearer new-access-token']);
  assert.match(storage.getItem('qbot.supabase.session.v1'), /new-access-token/);
});

test('does not call authenticated Supabase data views without a user session', async () => {
  const storage = new MemoryStorage();
  const calls = [];
  const auth = QbotAuthModule.createQbotSupabaseAuth({
    storage,
    fetchImpl: async (url, options = {}) => {
      calls.push({ url: String(url), options });
      if (url === '/api/supabase-config') return configResponse();
      throw new Error(`Unexpected request: ${url}`);
    }
  });
  await auth.initialize();
  await assert.rejects(auth.request('market', { symbol: 'EUR/USD' }), { code: 'LOGIN_REQUIRED' });
  assert.equal(calls.filter(call => String(call.url).includes('/functions/v1/fx-client')).length, 0);
});

test('rejects a secret key returned in place of the publishable Supabase key', async () => {
  const calls = [];
  const auth = QbotAuthModule.createQbotSupabaseAuth({
    storage: new MemoryStorage(),
    fetchImpl: async (url, options = {}) => {
      calls.push({ url: String(url), options });
      if (url === '/api/supabase-config') return response({ ...CONFIG, publishableKey: 'sb_secret_do_not_expose' });
      throw new Error(`Unexpected request: ${url}`);
    }
  });
  await assert.rejects(auth.initialize(), { code: 'CONFIG_INVALID' });
  assert.equal(calls.some(call => String(call.url).includes('/auth/v1/')), false);
});

test('restricts requests to the authenticated read-only fx-client views', async () => {
  const auth = QbotAuthModule.createQbotSupabaseAuth({
    storage: new MemoryStorage(),
    fetchImpl: async url => {
      if (url === '/api/supabase-config') return configResponse();
      throw new Error(`Unexpected request: ${url}`);
    }
  });
  await auth.initialize();
  await assert.rejects(auth.request('predictions/create'), { code: 'ROUTE_NOT_ALLOWED' });
});

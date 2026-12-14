'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'source/site/app.js'), 'utf8');
const auth = fs.readFileSync(path.join(root, 'source/site/supabase-auth.js'), 'utf8');
const configRoute = fs.readFileSync(path.join(root, 'api/supabase-config.js'), 'utf8');
const packed = fs.readFileSync(path.join(root, 'index.html'), 'utf8');

test('Q-bot UI has no random tick, seeded prices, or simulated settlement path', () => {
  assert.doesNotMatch(app, /Math\.random|function\s+seed\s*\(|prices\s*=\s*\[|\/predictions\/auto|settle\s*\(/i);
  assert.doesNotMatch(app, /Simulated OTC|simulated candles|Simulation only/i);
  assert.doesNotMatch(app, /PER_SKILL_21DAYS|SKILL_PERF_4M|A_TO_Z_STATS/);
  assert.match(app, /Definitions only/);
  assert.match(app, /Sign in to Q-bot/);
  assert.match(app, /validateAuthenticatedMarketPayload/);
  assert.doesNotMatch(app, /\/api\/backend/);
  assert.match(auth, /functions\/v1\/fx-client/);
  assert.match(auth, /Authorization: `Bearer \$\{accessToken\}`/);
  assert.match(configRoute, /VITE_SUPABASE_ANON_KEY/);
  assert.doesNotMatch(configRoute, /SERVICE_ROLE_KEY/);
});

test('packed entry points are the exact same Q-bot build', () => {
  for (const file of ['index.html', 'web/index.html', 'source/Q-bot.html']) {
    assert.equal(fs.readFileSync(path.join(root, file), 'utf8'), packed, `${file} differs from root index.html`);
  }
  assert.match(packed, /QbotMarketData/);
  assert.match(packed, /Market data withheld/);
});

// Use the existing Vite TypeScript loader without starting a web server.
import assert from 'node:assert/strict'
import { createServer } from 'vite'

const loader = await createServer({
  configFile: false,
  appType: 'custom',
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
})
try {
  const { markets, initialMarket, intervals, getBars, tally } =
    await loader.ssrLoadModule('/src/data/index.ts')
  const { advance, renewalDelay } = await loader.ssrLoadModule('/src/signalClock.ts')
  const { analyseWindows, horizons, classify, chartHistory, selectForecast } =
    await loader.ssrLoadModule('/src/studies.ts')
  const { windowFor, panWindow, zoomWindow, minBars } = await loader.ssrLoadModule('/src/chartViewport.ts')
  const durations = [1, 2, 3, 4, 5, 10, 15]
  assert.deepEqual(horizons, durations)
  const start = Date.UTC(2026, 11, 12, 9, 48)
  const empty = { ticket: null, closed: [] }
  const sides = new Set()
  for (const m of markets) {
    const raw = getBars(m, '1m', false)
    const forecast = selectForecast(m)
    const c = forecast.comparisons
    assert.deepEqual(
      c.map((a) => a.duration),
      durations,
    )
    for (const v of c) {
      assert.equal(v.up + v.down, 11)
      assert.equal(v.total, 11)
      assert.ok(Number.isFinite(v.distance))
      assert.equal(v.agreement, Math.max(v.up, v.down) / v.total)
    }
    const choice = c.find((v) => v.duration === forecast.duration)
    assert.equal(choice.agreement, Math.max(...c.map((v) => v.agreement)))
    assert.equal(forecast.signal, choice.up > choice.down ? 'BUY' : 'SELL')
    assert.equal(forecast.confidence, Math.round(100 * choice.agreement))
    assert.equal(forecast.entry, m.price)
    assert.equal(forecast.entryIndex, raw.length - 1)
    sides.add(forecast.signal)
    for (const interval of intervals) {
      assert.equal(getBars(m, interval, false).at(-1).close, m.price)
      assert.equal(getBars(m, interval, true).at(-1).close, m.price)
    }
    // Inverting the data must invert the signal, with the same confidence and duration.
    const mirror = analyseWindows(raw.map((b) => ({ ...b, close: 2 * m.price - b.close })))
    assert.notEqual(mirror.signal, forecast.signal)
    assert.equal(mirror.duration, forecast.duration)
    assert.equal(mirror.confidence, forecast.confidence)
    assert.equal(analyseWindows(raw.map((b) => ({ ...b, close: m.price }))), null)
    let s = advance(empty, m, true, start, true)
    for (let i = 0; i < 2; i++) {
      const t = s.ticket
      assert.equal(t.signal, forecast.signal)
      assert.equal(t.duration, forecast.duration)
      assert.equal(t.endsAt - t.startedAt, t.duration * 60000)
      assert.equal(t.progress, 0)
      assert.equal(t.remaining, t.duration * 60)
      const half = advance(s, m, true, (t.startedAt + t.endsAt) / 2, true, true)
      assert.equal(half.ticket.startedAt, t.startedAt)
      assert.equal(half.ticket.progress, 0.5)
      assert.equal(half.ticket.remaining, t.duration * 30)
      const last = advance(half, m, true, t.endsAt - 1, true)
      assert.equal(last.ticket.remaining, 1)
      assert.equal(last.closed, s.closed)
      const done = advance(last, m, true, t.endsAt, true)
      assert.equal(done.ticket.progress, 1)
      assert.equal(done.ticket.remaining, 0)
      assert.equal(done.ticket.outcome, 'FLAT')
      assert.equal(done.closed.length, i + 1)
      assert.equal(done.closed[0].signal, forecast.signal)
      assert.equal(done.closed[0].finishedAt, t.endsAt)
      assert.equal(advance(done, m, true, t.endsAt + renewalDelay - 1, true), done)
      s = advance(done, m, true, t.endsAt + renewalDelay, true)
    }
    assert.equal(tally(s.closed).flat, 2)
    assert.equal(tally(s.closed).decided, 0)
    assert.deepEqual(getBars(m, '1m', false), raw)
  }
  assert.equal(sides.size, 2)
  console.log(
    `Passed: ${markets.length} assets, seven analysis windows, mirrored and flat inputs, repeat decisions, fixed prices.`,
  )

  const first = advance(empty, initialMarket, true, start, true)
  const deadline = first.ticket.endsAt
  assert.equal(first.ticket.signal, 'BUY')
  assert.equal(first.ticket.duration, 1)
  const paused = advance(first, initialMarket, true, deadline + 60000, false)
  assert.equal(paused.ticket.outcome, 'FLAT')
  const manual = advance(paused, initialMarket, true, deadline + 62000, false, true)
  assert.equal(manual.ticket.signal, first.ticket.signal)
  assert.equal(manual.closed.length, 1)
  const later = deadline + 3600000
  const away = advance(first, initialMarket, false, later, true)
  assert.equal(away.closed.length, 1)
  const back = advance(away, initialMarket, true, later, true)
  assert.equal(back.ticket.startedAt, later)
  assert.equal(back.closed.length, 1)
  const other = markets.find((m) => m.pair === 'EUR/GBP')
  const switched = advance(first, other, true, start + 1000, true)
  assert.equal(switched.ticket.pair, other.pair)
  assert.equal(switched.ticket.signal, 'SELL')
  assert.equal(advance(switched, other, true, deadline + 1000, true).closed.length, 0)
  assert.equal(advance(away, initialMarket, false, deadline + 86400000, false).closed.length, 0)
  const candles = getBars(initialMarket, '1m', false)
  const [loss] = chartHistory(candles)
  assert.equal(loss.signal, 'BUY')
  assert.ok(loss.pips < 0)
  assert.equal(classify(candles.slice(0, loss.index + 1), loss.index, loss.duration).signal, loss.signal)
  console.log(
    'Passed: one expiry record, manual/auto renewal, market changes, hidden views, retention and original replay labels.',
  )

  const n = candles.length
  for (const size of [36, 56]) {
    const v = windowFor(n, size)
    assert.equal(v.first + v.count, n)
    const z = zoomWindow(v, n, 1.35)
    assert.ok(z.count < v.count)
    assert.equal(z.first + z.count, n)
    assert.equal(panWindow(z, n, -6).first, z.first - 6)
    const previous = panWindow(z, n, -1000)
    assert.equal(previous.first, 0)
    assert.deepEqual(panWindow(previous, n, 1000), z)
    assert.equal(zoomWindow(z, n, 50).count, minBars)
    assert.deepEqual(zoomWindow(previous, n, 0.01), { first: 0, count: n })
  }
  console.log('Passed: full-screen pan, zoom, latest candle, min/max viewport bounds.')
} finally {
  await loader.close()
}

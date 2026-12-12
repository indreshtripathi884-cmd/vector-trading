import { getBars, type Candle, type Market } from './data'

export const horizons = [1, 2, 3, 4, 5, 10, 15] as const
export type Horizon = (typeof horizons)[number]
export type Side = 'BUY' | 'SELL'
export type Comparison = {
  duration: Horizon
  up: number
  down: number
  total: number
  agreement: number
  distance: number
}
export type Forecast = {
  pair: string
  signal: Side
  entry: number
  entryIndex: number
  target: number
  stop: number
  confidence: number
  duration: Horizon
  comparisons: Comparison[]
}

// Compare normalized closing-price patterns. The cap leaves a usable set of
// completed examples even for a 15-minute window in this 86-bar snapshot.
function neighbours(bars: Candle[], index: number, duration: Horizon) {
  const n = Math.min(5 * duration, 20, index + 1)
  const shape = (end: number) => {
    const values = bars.slice(end - n + 1, end + 1).map((b) => b.close)
    const mean = values.reduce((s, x) => s + x, 0) / n
    const std = Math.max(1, Math.sqrt(values.reduce((s, x) => s + (x - mean) ** 2, 0) / n))
    return values.map((v) => (v - mean) / std)
  }
  const query = shape(index)
  const matches: { distance: number; up: boolean }[] = []
  // For historical markers, nothing after the marked candle may vote.
  for (let j = n - 1; j + duration <= index; j++) {
    const change = bars[j + duration].close - bars[j].close
    if (!change) continue
    const distance = shape(j).reduce((sum, x, i) => sum + (x - query[i]) ** 2, 0) / n
    matches.push({ distance, up: change > 0 })
  }
  const nearest = matches.sort((a, b) => a.distance - b.distance).slice(0, 11)
  const total = nearest.length
  const up = nearest.filter((x) => x.up).length
  const distance = total ? nearest.reduce((sum, v) => sum + v.distance, 0) / total : Infinity
  return { up, down: total - up, total, distance }
}

export function classify(bars: Candle[], index: number, duration: Horizon) {
  const { up, down, total } = neighbours(bars, index, duration)
  const buy = up > down || (up === down && bars[index].close >= bars[index - 1].close)
  const signal: Side = buy ? 'BUY' : 'SELL'
  const confidence = total ? Math.round((100 * Math.max(up, down)) / total) : 50
  return { signal, confidence }
}

// Score rising and falling moves for every horizon. The previous ticket,
// clock and screen position are deliberately not inputs to this model.
export function analyseWindows(candles: Candle[]) {
  if (!candles.length) return null
  const end = candles.length - 1
  const comparisons = horizons.map((duration): Comparison => {
    const { up, down, total, distance } = neighbours(candles, end, duration)
    const agreement = total ? Math.max(up, down) / total : 0
    return { duration, up, down, total, agreement, distance }
  })
  // Don't manufacture a side if there is too little history or no majority.
  // Ties go to closer matches, then the shorter wait for equally close matches.
  const rank = (c: Comparison) => Math.round(100 * c.distance)
  const best = comparisons
    .filter((c) => c.total >= 5 && c.up !== c.down)
    .sort((a, b) => b.agreement - a.agreement || rank(a) - rank(b) || a.duration - b.duration)[0]
  if (!best) return null
  const signal: Side = best.up > best.down ? 'BUY' : 'SELL'
  return { signal, comparisons, duration: best.duration, confidence: Math.round(best.agreement * 100) }
}

export function selectForecast(m: Market): Forecast | null {
  const candles = getBars(m, '1m', false)
  const analysis = analyseWindows(candles)
  if (!analysis) return null
  const entryIndex = candles.length - 1
  const entry = candles[entryIndex].close
  const sign = analysis.signal === 'BUY' ? 1 : -1
  const range = (reference: number) => Math.round(Math.abs(reference - entry) * Math.sqrt(analysis.duration))
  return {
    ...analysis,
    pair: m.pair,
    entry,
    entryIndex,
    target: entry + sign * range(m.target),
    stop: entry - sign * range(m.stop),
  }
}

export function settle(signal: string, entry: number, exit: number) {
  const movement = exit - entry
  return movement === 0 ? 0 : (signal === 'BUY' ? movement : -movement) / 10
}
export function chartHistory(bars: Candle[]) {
  // Sample the same moments for every asset, independent of subsequent outcomes.
  return (
    [
      { index: 21, duration: 1 },
      { index: 38, duration: 2 },
      { index: 60, duration: 1 },
    ] as const
  ).map(({ index, duration }) => {
    const { signal, confidence } = classify(bars, index, duration)
    const entry = bars[index].close,
      exit = bars[index + duration].close
    return { index, duration, signal, confidence, entry, exit, pips: settle(signal, entry, exit) }
  })
}
export type HistoricalCall = ReturnType<typeof chartHistory>[number]

export const layerLabels = {
  average: 'Moving average',
  trend: 'Trend line',
  zones: 'Support & resistance',
  channel: 'Price channel',
} as const
export type Layer = keyof typeof layerLabels
export type StudyControls = { auto: boolean; layers: Layer[]; period: number }
export const initialStudy: StudyControls = { auto: true, layers: [], period: 9 }

function regression(bars: Candle[], lookback: number) {
  const data = bars.slice(-lookback)
  const mx = (lookback - 1) / 2,
    my = data.reduce((s, b) => s + b.close, 0) / lookback
  const x2 = data.reduce((a, _, i) => a + (i - mx) ** 2, 0)
  const slope = data.reduce((a, b, i) => a + (b.close - my) * (i - mx), 0) / x2
  const valueAt = (i: number) => my + slope * (i - mx)
  const variation = data.reduce((a, b) => a + (b.close - my) ** 2, 0)
  const fit = variation ? (slope * slope * x2) / variation : 0
  const top = Math.max(...data.map((b, i) => b.high - valueAt(i)))
  const bottom = Math.min(...data.map((b, i) => b.low - valueAt(i)))
  return {
    fit,
    slope,
    start: bars.length - lookback,
    left: valueAt(0),
    right: valueAt(lookback - 1),
    top,
    bottom,
    lookback,
  }
}
// Compare different regression windows. A directional pattern gets a trend
// rail; a choppy pattern gets price zones. The user can override every layer.
export function readChart(bars: Candle[], settings: StudyControls) {
  const reg = [20, 34, 55]
    .map((n) => regression(bars, n))
    .sort((a, b) => b.fit + b.lookback * 0.002 - (a.fit + a.lookback * 0.002))[0]
  const trending = reg.fit > 0.43
  const rising = reg.slope >= 0
  const caption = trending ? (rising ? 'Rising trend' : 'Falling trend') : 'Sideways range'
  const recommended: Layer[] = trending ? ['average', 'trend'] : ['average', 'zones']
  const autoPeriod = reg.fit > 0.64 ? 9 : reg.fit > 0.43 ? 13 : 21
  const period = settings.auto ? autoPeriod : settings.period
  const recent = bars.slice(-reg.lookback)
  const resistance = Math.max(...recent.map((b) => b.high)),
    support = Math.min(...recent.map((b) => b.low))
  const envelope = (recent.reduce((s, b) => s + b.high - b.low, 0) / recent.length) * 0.32
  let prev = bars[0].close
  const average = bars.map((b) => {
    prev += (2 / (period + 1)) * (b.close - prev)
    return prev
  })
  return {
    reg,
    rising,
    caption,
    average,
    period,
    resistance,
    support,
    envelope,
    layers: settings.auto ? recommended : settings.layers,
  }
}
export type Study = ReturnType<typeof readChart>

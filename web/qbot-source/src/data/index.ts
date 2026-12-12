import markets from './markets.json'
import history from './history.json'
import closes from './closes.json'

export { markets, history }
export type Market = (typeof markets)[number]
export type Prediction = (typeof history)[number] & {
  id?: string
  duration?: number
  exit?: number
  finishedAt?: number
}
export const resultOf = (pips: number) => (pips > 0 ? 'WIN' : pips < 0 ? 'LOSS' : 'FLAT')
export const initialMarket = markets.find((market) => market.pair === 'EUR/USD')!
export const intervals = ['5s', '1m', '5m', '15m', '1H', '4H', '1D'] as const
export type Interval = (typeof intervals)[number]
export const minutes: Record<Interval, number> = {
  '5s': 5/60,
  '1m': 1,
  '5m': 5,
  '15m': 15,
  '1H': 60,
  '4H': 240,
  '1D': 1440,
}
export const currency: Record<string, string> = {
  EUR: 'Euro',
  USD: 'US Dollar',
  CHF: 'Swiss Franc',
  JPY: 'Japanese Yen',
  AUD: 'Australian Dollar',
  CAD: 'Canadian Dollar',
  GBP: 'British Pound',
  NZD: 'New Zealand Dollar',
}
export const fullName = (pair: string) =>
  pair
    .split('/')
    .map((c) => currency[c])
    .join(' / ')
export const decimalsFor = (pair: string) => {
  if (pair === 'BTC/USD') return 2
  return pair.endsWith('JPY') ? 3 : 5
}
export const formatPrice = (pair: string, points: number) => {
  const decimals = decimalsFor(pair)
  return (points / 10 ** decimals).toFixed(decimals)
}
export const toPoints = (pair: string, price: number) => Math.round(price * 10 ** decimalsFor(pair))
export const changePct = (m: Market) =>
  `${m.change > 0 ? '+' : ''}${((m.change / (m.price - m.change)) * 100).toFixed(2)}%`
export const pips = (value: number) => `${value > 0 ? '+' : ''}${value.toFixed(1)}`
// Flat outcomes count as calls but do not count as either wins or losses.
export function tally(rows: Prediction[]) {
  const wins = rows.filter((p) => p.pips > 0).length
  const losses = rows.filter((p) => p.pips < 0).length
  const decided = wins + losses
  const rate = decided ? wins / decided : 0
  return {
    wins,
    losses,
    decided,
    flat: rows.length - decided,
    rate,
    winRate: decided ? `${(rate * 100).toFixed(1)}%` : '—',
  }
}

// All chart data comes from the local price archive, not from a clock or a feed.
// Values use integer points (a tenth of a pip) to avoid rounding errors.
const highWicks = [
  9, 7, 4, 9, 10, 12, 8, 7, 11, 8, 9, 4, 10, 9, 4, 8, 11, 7, 9, 3, 7, 13, 7, 5, 10, 7, 5, 10, 9, 3, 7, 4, 7,
  10, 6, 12, 7, 5, 10, 9, 5, 10, 12,
]
const lowWicks = [
  8, 10, 5, 6, 11, 8, 12, 6, 6, 14, 8, 10, 12, 8, 5, 6, 11, 13, 5, 4, 7, 5, 8, 11, 4, 11, 8, 6, 11, 11, 6, 14,
  11, 9, 8, 9, 6, 10, 13, 6, 8, 11, 5, 4, 10, 10, 6,
]
export type Candle = { open: number; high: number; low: number; close: number; index: number }
export function getBars(m: Market, interval: Interval, compressed: boolean) {
  // 5s has no stored closes — reuse 1m trace
  const iv: any = (closes as any)[m.pair]?.[interval] ? interval : '1m'
  const trace = (closes as any)[m.pair][iv]
  const scale = Math.max(0.65, Math.min(1.5, Math.abs(m.change / 128))) * Math.pow(minutes[interval], 0.36)
  const bars: Candle[] = []
  trace.forEach((offset: any, index: any) => {
    const close = m.price + offset
    const open = index ? m.price + trace[index - 1] : close - Math.round(9 * scale)
    const high = Math.max(open, close) + Math.round(highWicks[index % highWicks.length] * scale)
    const low = Math.min(open, close) - Math.round(lowWicks[index % lowWicks.length] * scale)
    if (compressed && index % 2 === 1) {
      const prior = bars[bars.length - 1]
      prior.close = close
      prior.high = Math.max(high, prior.high)
      prior.low = Math.min(low, prior.low)
      prior.index = index
    } else bars.push({ open, high, low, close, index })
  })
  return bars
}

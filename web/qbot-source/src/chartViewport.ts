// Coordinates refer to raw candle indices. Changing the viewport never changes
// the underlying quote, clock, or series used by the signal analysis.
export type Viewport = { first: number; count: number }
export const minBars = 12
const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))

export function windowFor(total: number, requested: number, left?: number): Viewport {
  const count = clamp(Math.round(requested), Math.min(total, minBars), total)
  const first = clamp(Math.round(left ?? total - count), 0, total - count)
  return { first, count }
}

export function panWindow(v: Viewport, total: number, steps: number) {
  return windowFor(total, v.count, v.first + steps)
}

export function zoomWindow(v: Viewport, total: number, factor: number, focus?: number) {
  if (!Number.isFinite(factor) || factor <= 0) return v
  const { count } = windowFor(total, v.count / factor)
  // Keep the active candle pinned when zooming the latest view. For a
  // historical view use the user's focus point, or the middle of the range.
  const anchor = v.first + v.count === total ? 1 : clamp(focus ?? (v.first === 0 ? 0 : 0.5), 0, 1)
  return windowFor(total, count, v.first + (v.count - count) * anchor)
}

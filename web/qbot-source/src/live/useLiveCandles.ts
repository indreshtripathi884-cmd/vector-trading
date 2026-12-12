import { useEffect, useState } from 'react'
import { liveApi, LIVE_MODE, toChartCandles, type LiveMarketCandles } from './api'

type LiveCandle = { open: number; high: number; low: number; close: number; index: number; time: number }

export function useLiveCandles(symbol: string, interval: string, enabled = true) {
  const [data, setData] = useState<{ candles: LiveCandle[]; raw: LiveMarketCandles | null; stale: boolean; loading: boolean; error: string | null }>({ candles: [], raw: null, stale: false, loading: false, error: null })

  useEffect(() => {
    if (!LIVE_MODE || !enabled) return
    // Only EUR/USD and BTC/USD have verified feeds
    if (!['EUR/USD', 'BTC/USD'].includes(symbol)) {
      setData({ candles: [], raw: null, stale: false, loading: false, error: 'No verified feed for this pair' })
      return
    }
    let dead = false
    let timer: number | null = null
    const fetchOnce = async () => {
      setData((d) => ({ ...d, loading: true }))
      try {
        const res = await liveApi.marketCandles(symbol, 300)
        if (dead) return
        const candles = toChartCandles(res.candles as any)
        setData({ candles, raw: res, stale: !!res.stale, loading: false, error: null })
      } catch (e: any) {
        if (dead) return
        setData((d) => ({ ...d, loading: false, error: e.message?.slice(0, 120) || 'Load failed' }))
      }
    }
    fetchOnce()
    timer = window.setInterval(fetchOnce, 15000)
    return () => {
      dead = true
      if (timer) clearInterval(timer)
    }
  }, [symbol, interval, enabled])

  // Aggregate 1m candles to higher intervals locally (same as MarketChart compression but precise)
  const aggregated = (() => {
    if (!data.candles.length) return data.candles
    if (interval === '1m') return data.candles
    const stepMap: Record<string, number> = { '5m': 5, '15m': 15, '1H': 60, '4H': 240, '1D': 1440 }
    const step = stepMap[interval] || 1
    if (step === 1) return data.candles
    const out: LiveCandle[] = []
    for (let i = 0; i < data.candles.length; i += step) {
      const slice = data.candles.slice(i, i + step)
      if (!slice.length) continue
      // Only emit if slice is complete (avoid partial last bucket unless latest)
      if (slice.length < step && i + step < data.candles.length) continue
      out.push({
        open: slice[0].open,
        high: Math.max(...slice.map((c) => c.high)),
        low: Math.min(...slice.map((c) => c.low)),
        close: slice[slice.length - 1].close,
        index: slice[0].index,
        time: slice[0].time,
      })
    }
    return out
  })()

  return { candles: aggregated, raw: data.raw, stale: data.stale, loading: data.loading, error: data.error, live: LIVE_MODE }
}

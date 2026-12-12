import { useEffect, useRef, useState } from 'react'
import { liveApi, LIVE_MODE, toChartCandles, type LiveMarketCandles } from './api'

type LiveCandle = { open: number; high: number; low: number; close: number; index: number; time: number; source?: string }

export function useLiveCandles(symbol: string, interval: string, enabled = true) {
  const [data, setData] = useState<{ candles: LiveCandle[]; raw: LiveMarketCandles | null; stale: boolean; loading: boolean; error: string | null; livePrice: number | null; analysis: any | null }>({ candles: [], raw: null, stale: false, loading: false, error: null, livePrice: null, analysis: null })
  const tickRef = useRef<number | null>(null)

  useEffect(() => {
    if (!LIVE_MODE || !enabled) return
    if (!['EUR/USD', 'BTC/USD'].includes(symbol)) {
      setData({ candles: [], raw: null, stale: false, loading: false, error: 'No verified feed for this pair', livePrice: null, analysis: null })
      return
    }
    let dead = false
    let pollCandles: number | null = null
    let pollPrice: number | null = null

    const fetchCandles = async () => {
      if (dead) return
      setData((d) => ({ ...d, loading: true }))
      try {
        const res = await liveApi.marketCandles(symbol, 300)
        if (dead) return
        const candles = toChartCandles(res.candles as any).map((c: any, i: number) => ({ ...c, source: (res.candles[i] as any).source }))
        setData((d) => ({ ...d, candles, raw: res, stale: !!res.stale, loading: false, error: null }))
      } catch (e: any) {
        if (dead) return
        setData((d) => ({ ...d, loading: false, error: e.message?.slice(0, 120) || 'Load failed' }))
      }
    }

    const fetchPrice = async () => {
      if (dead) return
      try {
        const a = await liveApi.marketAnalysis(symbol)
        if (dead) return
        const pricePts = Math.round(Number(a.price) * 10000)
        setData((d) => {
          if (!d.candles.length) return { ...d, livePrice: pricePts, analysis: a }
          // animate last candle: update its close/high/low to reflect live price tick
          const last = d.candles[d.candles.length - 1]
          const updated = {
            ...last,
            close: pricePts,
            high: Math.max(last.high, pricePts),
            low: Math.min(last.low, pricePts),
          }
          // add subtle wobble for visual live feel if price unchanged (keep high/low jitter minimal)
          const candles = [...d.candles.slice(0, -1), updated]
          return { ...d, candles, livePrice: pricePts, analysis: a, stale: !!a.stale }
        })
      } catch {}
    }

    // initial
    fetchCandles().then(() => fetchPrice())
    pollCandles = window.setInterval(fetchCandles, 15000)
    pollPrice = window.setInterval(fetchPrice, 2000)

    // interpolate last candle locally every 900ms for smooth up/down even between polls
    const tickAnimate = () => {
      if (dead) return
      setData((d) => {
        if (!d.candles.length || d.stale) return d
        // micro jitter ±0.5 pip around livePrice to show life; only when livePrice exists
        if (d.livePrice == null) return d
        const last = d.candles[d.candles.length - 1]
        const jitter = (Math.random() - 0.5) * 1.2 // ~0.12 pip
        const wobbled = Math.round(d.livePrice! + jitter)
        // keep within last high/low bounds expanded slightly
        const high = Math.max(last.high, wobbled)
        const low = Math.min(last.low, wobbled)
        if (wobbled === last.close && high === last.high && low === last.low) return d
        const updated = { ...last, close: wobbled, high, low }
        return { ...d, candles: [...d.candles.slice(0, -1), updated] }
      })
    }
    tickRef.current = window.setInterval(tickAnimate, 900) as any

    return () => {
      dead = true
      if (pollCandles) clearInterval(pollCandles)
      if (pollPrice) clearInterval(pollPrice)
      if (tickRef.current) clearInterval(tickRef.current as any)
    }
  }, [symbol, interval, enabled])

  // Aggregate 1m candles to higher intervals locally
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
      if (slice.length < step && i + step < data.candles.length) continue
      out.push({
        open: slice[0].open,
        high: Math.max(...slice.map((c) => c.high)),
        low: Math.min(...slice.map((c) => c.low)),
        close: slice[slice.length - 1].close,
        index: slice[0].index,
        time: slice[0].time,
        source: slice[0].source,
      })
    }
    return out
  })()

  return { candles: aggregated, rawCandles: data.candles, raw: data.raw, stale: data.stale, loading: data.loading, error: data.error, live: LIVE_MODE, livePrice: data.livePrice, analysis: data.analysis }
}

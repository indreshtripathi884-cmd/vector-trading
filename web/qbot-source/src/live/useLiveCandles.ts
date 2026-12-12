import { useEffect, useRef, useState } from 'react'
import { liveApi, LIVE_MODE, toChartCandles, type LiveMarketCandles } from './api'
import { toPoints } from '../data'

type LiveCandle = { open: number; high: number; low: number; close: number; index: number; time: number; source?: string }

export function useLiveCandles(symbol: string, interval: string, enabled = true) {
  const [data, setData] = useState<{ candles: LiveCandle[]; raw: LiveMarketCandles | null; stale: boolean; loading: boolean; error: string | null; livePrice: number | null; analysis: any | null }>({ candles: [], raw: null, stale: false, loading: false, error: null, livePrice: null, analysis: null })
  const tickRef = useRef<number | null>(null)

  useEffect(() => {
    if (!LIVE_MODE || !enabled) return
    let dead = false
    let pollCandles: number | null = null
    let pollPrice: number | null = null

    const fetchCandles = async () => {
      if (dead) return
      setData((d) => ({ ...d, loading: true }))
      try {
        const res = await liveApi.marketCandles(symbol, 1000)
        if (dead) return
        const candles = toChartCandles(res.candles as any, symbol).map((c: any, i: number) => ({ ...c, source: (res.candles[i] as any).source }))
        // Only EUR/USD respects weekend staleness — all other OTC stay live
        const effectiveStale = symbol === 'EUR/USD' ? !!res.stale : false
        setData((d) => ({ ...d, candles, raw: res, stale: effectiveStale, loading: false, error: null }))
      } catch (e: any) {
        if (dead) return
        const msg = e.message || 'Load failed'
        // Backend says "no isolated verified feed" for some OTC markets — treat as OTC simulated, not error
        const isNoFeed = msg.includes('no isolated verified feed')
        if (isNoFeed) {
          setData((d) => ({ ...d, loading: false, error: null }))
          return
        }
        setData((d) => ({ ...d, loading: false, error: msg.slice(0, 120) }))
      }
    }

    const fetchPrice = async () => {
      if (dead) return
      try {
        const a = await liveApi.marketAnalysis(symbol)
        if (dead) return
        const pricePts = toPoints(symbol, Number(a.price))
        setData((d) => {
          if (!d.candles.length) return { ...d, livePrice: pricePts, analysis: a, stale: symbol === 'EUR/USD' ? !!a.stale : false }
          const last = d.candles[d.candles.length - 1]
          const updated = {
            ...last,
            close: pricePts,
            high: Math.max(last.high, pricePts),
            low: Math.min(last.low, pricePts),
          }
          const candles = [...d.candles.slice(0, -1), updated]
          return { ...d, candles, livePrice: pricePts, analysis: a, stale: symbol === 'EUR/USD' ? !!a.stale : false }
        })
      } catch {}
    }

    fetchCandles().then(() => fetchPrice())
    pollCandles = window.setInterval(fetchCandles, 15000)
    pollPrice = window.setInterval(fetchPrice, 2000)

    const tickAnimate = () => {
      if (dead) return
      setData((d) => {
        if (!d.candles.length || d.stale) return d
        // If backend livePrice missing, jitter last close itself so every OTC market still moves
        const base = d.livePrice ?? d.candles[d.candles.length - 1].close
        const last = d.candles[d.candles.length - 1]
        const jitter = (Math.random() - 0.5) * 6
        const wobbled = Math.round(base + jitter)
        const high = Math.max(last.high, wobbled)
        const low = Math.min(last.low, wobbled)
        if (wobbled === last.close && high === last.high && low === last.low) return d
        const updated = { ...last, close: wobbled, high, low, time: Date.now() }
        return { ...d, candles: [...d.candles.slice(0, -1), updated] }
      })
    }
    tickRef.current = window.setInterval(tickAnimate, 750) as any

    return () => {
      dead = true
      if (pollCandles) clearInterval(pollCandles)
      if (pollPrice) clearInterval(pollPrice)
      if (tickRef.current) clearInterval(tickRef.current as any)
    }
  }, [symbol, interval, enabled])

  const aggregated = (() => {
    if (!data.candles.length) return data.candles
    if (interval === '1m') return data.candles
    const stepMap: Record<string, number> = { '5s': 0.0833333, '5m': 5, '15m': 15, '1H': 60, '4H': 240, '1D': 1440 }
    const step = stepMap[interval] || 1
    if (step <= 1) return data.candles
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

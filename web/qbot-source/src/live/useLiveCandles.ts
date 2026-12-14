import { useEffect, useState } from 'react'
import { liveApi, LIVE_MODE, toChartCandles, type LiveMarketCandles } from './api'

type LiveCandle = { open: number; high: number; low: number; close: number; index: number; time: number; source?: string }

export function useLiveCandles(symbol: string, interval: string, enabled = true) {
  const [data, setData] = useState<{ candles: LiveCandle[]; raw: LiveMarketCandles | null; stale: boolean; loading: boolean; error: string | null; livePrice: number | null; analysis: any | null }>({
    candles: [], raw: null, stale: true, loading: false, error: null, livePrice: null, analysis: null,
  })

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
        const candles = toChartCandles(res.candles as any, symbol).map((c: any, i: number) => ({
          ...c,
          source: (res.candles[i] as any).source,
        }))
        if (!candles.length) throw new Error('No verified market candles returned')
        setData((d) => ({
          ...d, candles, raw: res, stale: !!res.stale, loading: false, error: null,
        }))
      } catch (e: any) {
        if (dead) return
        setData((d) => ({
          ...d, candles: [], raw: null, stale: true, loading: false,
          livePrice: null, analysis: null, error: (e.message || 'Verified market feed unavailable').slice(0, 160),
        }))
      }
    }

    const fetchPrice = async () => {
      if (dead) return
      try {
        const a = await liveApi.marketAnalysis(symbol)
        if (dead) return
        const pricePts = Number(a.price)
        if (!Number.isFinite(pricePts)) return
        setData((d) => {
          if (!d.candles.length) return { ...d, livePrice: pricePts, analysis: a, stale: !!a.stale }
          const last = d.candles[d.candles.length - 1]
          const updated = {
            ...last,
            close: pricePts,
            high: Math.max(last.high, pricePts),
            low: Math.min(last.low, pricePts),
          }
          return {
            ...d,
            candles: [...d.candles.slice(0, -1), updated],
            livePrice: pricePts,
            analysis: a,
            stale: !!a.stale,
          }
        })
      } catch {
        // Keep the last verified candle snapshot; never synthesize a quote.
      }
    }

    fetchCandles().then(fetchPrice)
    pollCandles = window.setInterval(fetchCandles, 15000)
    pollPrice = window.setInterval(fetchPrice, 5000)

    return () => {
      dead = true
      if (pollCandles) clearInterval(pollCandles)
      if (pollPrice) clearInterval(pollPrice)
    }
  }, [symbol, interval, enabled])

  const aggregated = (() => {
    if (!data.candles.length) return data.candles
    if (interval === '1m') return data.candles
    const stepMap: Record<string, number> = { '5s': 0, '5m': 5, '15m': 15, '1H': 60, '4H': 240, '1D': 1440 }
    const step = stepMap[interval] ?? 1
    if (step === 0) return []
    if (step === 1) return data.candles
    const groups = new Map<number, LiveCandle[]>()
    for (const candle of data.candles) {
      const bucket = Math.floor(candle.time / (step * 60000)) * step * 60000
      const rows = groups.get(bucket) ?? []
      rows.push(candle)
      groups.set(bucket, rows)
    }
    return Array.from(groups.entries()).sort((a, b) => a[0] - b[0]).map(([bucket, rows]) => ({
      open: rows[0].open,
      high: Math.max(...rows.map((c) => c.high)),
      low: Math.min(...rows.map((c) => c.low)),
      close: rows[rows.length - 1].close,
      index: rows[0].index,
      time: bucket,
      source: rows[0].source,
    }))
  })()

  return {
    candles: aggregated, rawCandles: data.candles, raw: data.raw, stale: data.stale,
    loading: data.loading, error: data.error, live: LIVE_MODE, livePrice: data.livePrice, analysis: data.analysis,
  }
}

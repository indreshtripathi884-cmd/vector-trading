import { useEffect, useState } from 'react'
import { liveApi, LIVE_MODE } from './api'
import { markets as mockMarkets, type Market } from '../data'

export function useLiveMarkets(pollMs = 15000) {
  const [live, setLive] = useState<Record<string, any> | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!LIVE_MODE) return
    let dead = false
    const tick = async () => {
      try {
        // Live all OTC: poll every market symbol from mock list
        const pairs = mockMarkets.map((m) => m.pair)
        const res = await Promise.all(pairs.map((s) => (liveApi.marketCandles(s) as any).catch(() => null)))
        if (dead) return
        const map: Record<string, any> = {}
        res.forEach((r: any) => { if (r) map[r.symbol] = r })
        setLive(map)
        setError(null)
      } catch (e: any) { setError(e.message) }
    }
    tick()
    const id = setInterval(tick, pollMs)
    return () => { dead = true; clearInterval(id) }
  }, [pollMs])
  const markets: Market[] = mockMarkets.map((m) => {
    const lm: any = live?.[m.pair]
    if (!lm) return m
    const lastClose = lm.candles?.at(-1)?.close ? Number(lm.candles.at(-1).close) : lm.price
    if (!lastClose) return m
    const lastPts = Math.round(lastClose * 100000)
    const prevPts = m.price - m.change
    const change = lastPts - prevPts
    return { ...m, price: lastPts, change } as Market
  })
  return { markets, liveRaw: live, error, live: LIVE_MODE && !!live }
}

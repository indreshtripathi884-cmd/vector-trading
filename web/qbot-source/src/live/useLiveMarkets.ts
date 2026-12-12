import { useEffect, useState } from 'react'
import { liveApi, LIVE_MODE, type LiveMarket } from './api'
import { markets as mockMarkets, type Market } from '../data'

/**
 * Poll live prices every 15s if LIVE_MODE, else return mock
 */
export function useLiveMarkets(pollMs = 15000) {
  const [live, setLive] = useState<Record<string, LiveMarket> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!LIVE_MODE) return
    let dead = false
    const tick = async () => {
      try {
        const pairs = ['EUR/USD', 'GBP/USD', 'USD/JPY', 'USD/CHF', 'AUD/USD', 'NZD/USD', 'USD/CAD', 'EUR/GBP', 'EUR/JPY', 'GBP/JPY', 'EUR/AUD', 'GBP/AUD']
        const res = await Promise.all(pairs.map((s) => liveApi.market(s).catch(() => null)))
        if (dead) return
        const map: Record<string, LiveMarket> = {}
        res.forEach((r) => {
          if (r) map[r.symbol] = r
        })
        setLive(map)
        setError(null)
      } catch (e: any) {
        setError(e.message)
      }
    }
    tick()
    const id = setInterval(tick, pollMs)
    return () => {
      dead = true
      clearInterval(id)
    }
  }, [pollMs])

  // Merge live prices into mock structure so UI stays stable
  const markets: Market[] = mockMarkets.map((m) => {
    const lm = live?.[m.pair]
    if (!lm) return m
    const prevClose = m.price - m.change
    const change = Math.round((lm.price - prevClose) * 10) // points
    return { ...m, price: Math.round(lm.price * 100000) / 100000 * 100000, change, target: m.target, stop: m.stop } as Market
  })

  return { markets, liveRaw: live, error, live: LIVE_MODE && !!live }
}

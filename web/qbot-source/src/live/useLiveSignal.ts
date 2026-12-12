import { useEffect, useState, useCallback } from 'react'
import { liveApi, LIVE_MODE, type LivePrediction } from './api'
import type { Market } from '../data'

export type LiveTicket = LivePrediction & { remaining: number; progress: number }

/**
 * Single live signal slot — mirrors signalClock but from backend
 * Backend enforces: only 1 active directional prediction per symbol at a time
 */
export function useLiveSignal(market: Market, enabled: boolean) {
  const [ticket, setTicket] = useState<LiveTicket | null>(null)
  const [closed, setClosed] = useState<LivePrediction[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    if (!LIVE_MODE || !enabled) return
    setLoading(true)
    try {
      // Ask backend to auto-pick horizon (or return NO SIGNAL)
      const p = await liveApi.predictAuto(market.pair)
      if (p.direction === 'NO SIGNAL') {
        setError((p as any).reason || 'NO SIGNAL — waiting for validation')
        return
      }
      const ends = new Date(p.expires_at).getTime()
      const now = Date.now()
      const total = ends - new Date(p.created_at).getTime()
      const remaining = Math.max(0, Math.ceil((ends - now) / 1000))
      const progress = total ? 1 - (ends - now) / total : 0
      setTicket({ ...p, remaining, progress })
      setError(null)
    } catch (e: any) {
      // 409 means stale, gap, or active prediction exists — surface as NO SIGNAL
      if (e.message?.includes('409')) setError('NO SIGNAL — ' + e.message.slice(0, 120))
      else setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [market.pair, enabled])

  // Poll countdown localy, refresh signal when expired
  useEffect(() => {
    if (!LIVE_MODE || !ticket) return
    const id = setInterval(() => {
      const ends = new Date(ticket.expires_at).getTime()
      const now = Date.now()
      const left = Math.max(0, ends - now)
      if (!left) {
        // Move to closed and fetch next
        setClosed((c) => [ticket, ...c].slice(0, 100))
        setTicket(null)
        refresh()
      } else {
        const total = ends - new Date(ticket.created_at).getTime()
        setTicket((t) => (t ? { ...t, remaining: Math.ceil(left / 1000), progress: 1 - left / total } : t))
      }
    }, 1000)
    return () => clearInterval(id)
  }, [ticket, refresh])

  useEffect(() => {
    if (LIVE_MODE && enabled) refresh()
  }, [refresh, enabled])

  return { ticket, closed, loading, error, refresh, live: LIVE_MODE }
}

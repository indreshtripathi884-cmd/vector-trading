import { useEffect, useState, useCallback } from 'react'
import { liveApi, LIVE_MODE, type LivePrediction } from './api'
import type { Market } from '../data'

export type LiveTicket = LivePrediction & { remaining: number; progress: number }

/**
 * Live signal: fetches latest public prediction from /predictions (no auth needed)
 * Falls back to /predictions/auto if authenticated. Keeps countdown locally.
 */
export function useLiveSignal(market: Market, enabled: boolean) {
  const [ticket, setTicket] = useState<LiveTicket | null>(null)
  const [closed, setClosed] = useState<LivePrediction[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const toTicket = (p: LivePrediction): LiveTicket | null => {
    if (!p || (p.direction as string) === 'NO SIGNAL' || (p.direction as string) === 'INVALID SOURCE') return null
    const ends = new Date(p.expires_at).getTime()
    const starts = new Date(p.created_at).getTime()
    const now = Date.now()
    if (ends <= now) return null // expired
    const remaining = Math.max(0, Math.ceil((ends - now) / 1000))
    const total = ends - starts
    const progress = total ? Math.max(0, Math.min(1, 1 - (ends - now) / total)) : 0
    return { ...p, remaining, progress, duration: (p.duration_minutes ?? p.duration) as any } as any
  }

  const refresh = useCallback(async () => {
    if (!LIVE_MODE || !enabled) return
    // All OTC pairs live — only EUR/USD may be weekend-closed (handled in signal panel, not here)
    // No pair restriction: try prediction for any symbol, backend will answer or fallback
    setLoading(true)
    try {
      // Public history endpoint — no auth required, returns latest auto-generated predictions
      const rows = await liveApi.history(market.pair, 10)
      if (!rows.length) {
        setError('No validated live prediction yet — engine is warming up')
        setTicket(null)
        setClosed([])
        return
      }
      // Find first active (not expired) directional
      const now = Date.now()
      let active: LivePrediction | null = null
      const done: LivePrediction[] = []
      for (const r of rows) {
        const exp = new Date(r.expires_at).getTime()
        const isDir = r.direction === 'UP' || r.direction === 'DOWN'
        if (exp > now && isDir && !active) active = r
        else if (isDir) done.push(r)
      }
      if (active) {
        const t = toTicket(active)
        if (t) {
          setTicket(t)
          setClosed(done.slice(0, 50) as any)
          setError(null)
        } else {
          setTicket(null)
          setError((active as any).reason || 'NO SIGNAL — waiting for validation')
        }
      } else {
        setTicket(null)
        setError('NO SIGNAL — waiting for next validated candle')
        setClosed(done.slice(0, 50) as any)
      }
    } catch (e: any) {
      if (String(e.message).includes('401')) setError('Sign in required for live predictions — history is public, but auto-signal needs auth')
      else if (String(e.message).includes('409')) setError('NO SIGNAL — ' + e.message.slice(0, 140))
      else setError(e.message?.slice(0, 160) || 'Live prediction unavailable')
    } finally {
      setLoading(false)
    }
  }, [market.pair, enabled])

  // Countdown + auto-refresh
  useEffect(() => {
    if (!LIVE_MODE || !ticket) return
    const id = window.setInterval(() => {
      const ends = new Date(ticket.expires_at).getTime()
      const now = Date.now()
      const left = Math.max(0, ends - now)
      if (left <= 0) {
        setClosed((c) => [ticket as any, ...c].slice(0, 100))
        setTicket(null)
        refresh()
      } else {
        const total = ends - new Date(ticket.created_at).getTime()
        const remaining = Math.ceil(left / 1000)
        const progress = total ? 1 - left / total : 0
        setTicket((t) => (t ? { ...t, remaining, progress } : t))
      }
    }, 1000)
    return () => clearInterval(id)
  }, [ticket, refresh])

  useEffect(() => {
    if (LIVE_MODE && enabled) {
      refresh()
      const poll = window.setInterval(refresh, 8000)
      return () => clearInterval(poll)
    }
  }, [refresh, enabled])

  return { ticket, closed, loading, error, refresh, live: LIVE_MODE }
}

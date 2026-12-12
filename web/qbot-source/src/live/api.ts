/**
 * Live API client — connects Q-bot UI to real backend + Supabase
 * Toggle LIVE_MODE to switch from mock JSON to real data
 */
export const LIVE_MODE = (() => {
  try {
    // Runtime toggle: localStorage `vektor_live=1` enables live without rebuild, else env
    return (typeof localStorage !== 'undefined' && localStorage.getItem('vektor_live') === '1') || import.meta.env.VITE_LIVE_MODE === 'true'
  } catch { return import.meta.env.VITE_LIVE_MODE === 'true' }
})()

const BASE = import.meta.env.VITE_API_BASE || '' // e.g. https://your-railway-backend.up.railway.app

type FetchOpts = { signal?: AbortSignal }

async function api<T>(path: string, opts: RequestInit & FetchOpts = {}): Promise<T> {
  const url = `${BASE}${path}`
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  })
  if (!res.ok) {
    const body = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${body.slice(0, 200)}`)
  }
  return res.json() as Promise<T>
}

// --- Types mirroring backend/app.py ---
export type LiveCandle = { ts: string; open: number; high: number; low: number; close: number }
export type LiveMarket = { symbol: string; price: number; timestamp: string; source: string; stale: boolean; candles: LiveCandle[] }
export type LivePrediction = {
  id: string
  symbol: string
  duration: number
  chart_frame: number
  direction: 'UP' | 'DOWN' | 'NO SIGNAL'
  up_probability: number
  down_probability: number
  entry_price: number
  created_at: string
  expires_at: string
  model_version: string
  source: string
  explanation: string
}
export type LiveAnalytics = {
  total: number
  resolved_directional: number
  correct: number
  incorrect: number
  accuracy: number | null
  draw: number
  invalid: number
  no_signal: number
  pending: number
}

export const liveApi = {
  market: (symbol: string, opts?: FetchOpts) => api<LiveMarket>(`/market/${encodeURIComponent(symbol)}`, opts),
  predictAuto: (symbol: string, opts?: FetchOpts) => api<LivePrediction>(`/predictions/auto/${encodeURIComponent(symbol)}`, { method: 'POST', ...opts }),
  predict: (symbol: string, duration: number, opts?: FetchOpts) =>
    api<LivePrediction>(`/predictions`, { method: 'POST', body: JSON.stringify({ symbol, duration, chart_frame: 1 }), ...opts }),
  history: (symbol?: string, limit = 50, opts?: FetchOpts) =>
    api<LivePrediction[]>(`/predictions?limit=${limit}${symbol ? `&symbol=${encodeURIComponent(symbol)}` : ''}`, opts),
  analytics: (opts?: FetchOpts) => api<LiveAnalytics>(`/analytics`, opts),
  health: (opts?: FetchOpts) => api<{ service: string; market_candles: number; market_connected: boolean }>(`/health`, opts),
}

// Supabase direct (fallback if backend not deployed)
export function supabaseEnabled() {
  return Boolean(import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_ANON_KEY)
}

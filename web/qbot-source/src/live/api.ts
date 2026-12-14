/**
 * Live API client — Vektor prediction backend
 * LIVE_MODE is now ALWAYS true — no env toggle needed.
 * Uses same-origin Vercel proxy /api/backend?path=... -> Railway
 */
export const LIVE_MODE = true

const RAW_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.trim() || ''

function buildUrl(path: string): string {
  const clean = path.replace(/^\/+/, '')
  if (RAW_BASE) {
    const base = RAW_BASE.replace(/\/+$/, '')
    return `${base}/${clean}`
  }
  const [route, qs] = clean.split('?')
  const suffix = qs ? `&${qs}` : ''
  return `/api/backend?path=${encodeURIComponent(route)}${suffix}`
}

type FetchOpts = { signal?: AbortSignal }

async function api<T>(path: string, opts: RequestInit & FetchOpts = {}): Promise<T> {
  const url = buildUrl(path)
  const isPost = opts.method === 'POST'
  const headers: Record<string, string> = { accept: 'application/json', ...(opts.headers as any || {}) }
  if (isPost && !headers['content-type']) headers['content-type'] = 'application/json'
  try {
    const tok = localStorage.getItem('qpoxy_qbot_access_token') || localStorage.getItem('vektor_access_token') || localStorage.getItem('sb-access-token') || ''
    if (tok && !headers['authorization'] && !headers['Authorization']) headers['authorization'] = `Bearer ${tok}`
  } catch {}
  const res = await fetch(url, { ...opts, headers } as any)
  if (!res.ok) {
    const body = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${body.slice(0, 400)}`)
  }
  const text = await res.text()
  if (!text) return null as any
  return JSON.parse(text) as T
}

export type LiveCandleRaw = { candle_time: string; open: number | string; high: number | string; low: number | string; close: number | string; volume?: number | null; source: string; time?: number }
export type LiveMarketCandles = { symbol: string; candles: LiveCandleRaw[]; latest_at: string; stale: boolean; source: string }
export type LiveMarketAnalysis = { symbol: string; price: number; timestamp: string; source: string; stale: boolean; rsi: number | null; sentiment: string; volatility_regime: string }
export type LivePrediction = {
  id: string
  symbol: string
  duration_minutes?: number
  duration?: number
  chart_frame_minutes?: number
  direction: 'UP' | 'DOWN' | 'NO SIGNAL' | 'INVALID SOURCE'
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
  draw?: number
  invalid?: number
  no_signal?: number
  pending?: number
  total_resolved?: number
  last_24h?: { total: number; correct: number; incorrect: number; accuracy: number | null; resolved_directional: number }
}

export const liveApi = {
  marketCandles: (symbol: string, limit = 300, opts?: FetchOpts) =>
    api<LiveMarketCandles>(`market/${encodeURIComponent(symbol)}/candles?limit=${limit}`, opts),
  marketAnalysis: (symbol: string, opts?: FetchOpts) =>
    api<LiveMarketAnalysis>(`market/${encodeURIComponent(symbol)}/analysis`, opts),
  predictAuto: (symbol: string, duration = 3, opts?: FetchOpts) =>
    api<LivePrediction & { reason?: string; status?: string }>(`predictions/auto/${encodeURIComponent(symbol)}?duration_minutes=${duration}&chart_frame=1`, { method: 'POST', ...opts }),
  predict: (symbol: string, duration: number, opts?: FetchOpts) =>
    api<LivePrediction>(`predictions`, { method: 'POST', body: JSON.stringify({ symbol, duration, chart_frame: 1 }), ...opts }),
  history: (symbol?: string, limit = 50, opts?: FetchOpts) =>
    api<LivePrediction[]>(`predictions?limit=${limit}${symbol ? `&symbol=${encodeURIComponent(symbol)}` : ''}`, opts),
  analytics: (opts?: FetchOpts) => api<LiveAnalytics>(`analytics`, opts),
  analyticsByHorizon: (window_hours = 24, opts?: FetchOpts) => api<{ horizons: any[] }>(`analytics/by-horizon?window_hours=${window_hours}`, opts),
  diagnostics: (opts?: FetchOpts) => api<any>(`predictions/diagnostics`, opts),
  health: (opts?: FetchOpts) => api<{ status: string; market_candles?: number; last_candle_at?: string; market_source?: string; providers?: any[] }>(`health`, opts),
}

export function supabaseEnabled() {
  return Boolean(import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_ANON_KEY)
}

// Helper: convert LiveCandleRaw → Candle shape — uses correct decimals per pair
import { toPoints as toPts } from '../data'
export function toChartCandles(raw: LiveCandleRaw[], symbol: string = 'EUR/USD'): { open: number; high: number; low: number; close: number; index: number; time: number }[] {
  return raw.map((r, i) => ({
    open: toPts(symbol, Number(r.open)),
    high: toPts(symbol, Number(r.high)),
    low: toPts(symbol, Number(r.low)),
    close: toPts(symbol, Number(r.close)),
    index: i,
    time: (r as any).time ?? new Date(r.candle_time).getTime(),
  }))
}

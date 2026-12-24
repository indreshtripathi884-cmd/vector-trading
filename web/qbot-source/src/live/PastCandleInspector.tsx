import { useEffect, useMemo, useState } from 'react'
import { Clock3, History, Database, Search } from 'lucide-react'
import { liveApi, LIVE_MODE } from './api'
import { formatPrice } from '../data'

type CandleLike = { open:number; high:number; low:number; close:number; index:number; time:number; source?:string }

export function PastCandleInspector({ candle, pair, allCandles }: { candle: CandleLike | null; pair: string; allCandles: CandleLike[] }) {
  const [extra, setExtra] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [pastPredictions, setPastPredictions] = useState<any[]>([])
  if (!candle) return null
  const time = new Date(candle.time)
  const prev = allCandles.find(c=> c.index===candle.index-1) || null
  const changePts = candle.close - (prev?.close ?? candle.open)
  const pct = prev ? (changePts / prev.close)*100 : 0

  const fetchMore = async () => {
    if (!LIVE_MODE) return
    setLoading(true)
    try {
      const rows = await liveApi.marketCandles(pair, 500)
      const hist = await liveApi.history(pair, 100)
      // keep last 100 past predictions
      setExtra(rows.candles as any)
      setPastPredictions(hist as any)
    } catch {} finally { setLoading(false)}
  }

  return (
    <div style={{ marginTop:8, background:'rgba(9,16,32,0.96)', border:'1px solid rgba(255,255,255,0.08)', borderRadius:12, padding:10 }}>
      <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center' }}>
        <strong style={{ display:'flex', gap:6, alignItems:'center' }}><Clock3 size={14}/> Past candle · {time.toUTCString().replace(' GMT',' UTC')} <span style={{ fontWeight:400, opacity:0.6 }}>index {candle.index}</span></strong>
        <button onClick={fetchMore} disabled={loading} style={{ background:'#1a2742', color:'#cfe0ff', border:'1px solid rgba(255,255,255,0.12)', padding:'6px 10px', borderRadius:8, display:'flex', gap:6, alignItems:'center' }}>
          <Database size={14}/> {loading ? 'Fetching…' : 'Fetch Past Data'}
        </button>
      </div>

      <div style={{ display:'grid', gridTemplateColumns:'repeat(4, 1fr)', gap:8, marginTop:8, fontSize:12 }}>
        {(['open','high','low','close'] as const).map(k=> (
          <div key={k} style={{ background:'rgba(255,255,255,0.06)', padding:'8px 10px', borderRadius:8 }}>
            <div style={{ opacity:0.6, textTransform:'capitalize' }}>{k}</div>
            <div style={{ fontWeight:700 }}>{formatPrice(pair, candle[k])}</div>
          </div>
        ))}
      </div>
      <div style={{ display:'flex', gap:8, marginTop:8, fontSize:12, flexWrap:'wrap' }}>
        <span style={{ background: changePts>=0 ? 'rgba(32,228,154,0.15)' : 'rgba(255,90,110,0.15)', padding:'6px 10px', borderRadius:999 }}>
          Move {changePts>=0?'+':''}{ (changePts/10).toFixed(1)} pips ({pct.toFixed(2)}%)
        </span>
        <span style={{ background:'rgba(255,255,255,0.07)', padding:'6px 10px', borderRadius:999 }}>Source: {candle.source ?? 'Live SiftingIO'}</span>
        <span style={{ background:'rgba(255,255,255,0.07)', padding:'6px 10px', borderRadius:999 }}>High-Low Range {(candle.high-candle.low)/10} pips</span>
      </div>

      {!!extra.length && (
        <div style={{ marginTop:10 }}>
          <div style={{ fontSize:12, fontWeight:700, display:'flex', gap:6, alignItems:'center' }}><History size={14}/> Fetched {extra.length} historical candles from Supabase (live feed)</div>
          <div style={{ maxHeight:160, overflow:'auto', marginTop:6, background:'rgba(0,0,0,0.18)', borderRadius:8, padding:6 }}>
            <table style={{ width:'100%', fontSize:11 }}>
              <thead><tr style={{ opacity:0.6 }}><th align="left">Time (UTC)</th><th align="right">Open</th><th align="right">High</th><th align="right">Low</th><th align="right">Close</th></tr></thead>
              <tbody>
                {extra.slice(-30).map((r:any,i:number)=> (
                  <tr key={i}><td>{new Date(r.candle_time).toUTCString()}</td><td align="right">{Number(r.open).toFixed(5)}</td><td align="right">{Number(r.high).toFixed(5)}</td><td align="right">{Number(r.low).toFixed(5)}</td><td align="right">{Number(r.close).toFixed(5)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!!pastPredictions.length && (
        <div style={{ marginTop:10 }}>
          <div style={{ fontSize:12, fontWeight:700, display:'flex', gap:6, alignItems:'center' }}><Search size={14}/> Predictions emitted around this candle window (last 100)</div>
          <div style={{ display:'flex', gap:6, overflowX:'auto', marginTop:6, paddingBottom:4 }}>
            {pastPredictions.slice(0,12).map((p:any)=> (
              <div key={p.id} style={{ minWidth:150, background:'rgba(255,255,255,0.06)', padding:'8px 10px', borderRadius:8, fontSize:11 }}>
                <div style={{ fontWeight:700, color: p.direction==='UP' ? '#20e49a' : p.direction==='DOWN' ? '#ff5a6e' : '#8ea0c0' }}>{p.direction} {p.duration_minutes}m</div>
                <div>Entry {Number(p.entry_price).toFixed(5)}</div>
                <div style={{ opacity:0.7 }}>{new Date(p.created_at).toUTCString()}</div>
                <div style={{ opacity:0.7 }}>{p.model_version}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div style={{ marginTop:8, fontSize:11, opacity:0.65 }}>
        Tap any candle to inspect. Use <b>Fetch Past Data</b> to load older history beyond the visible 300 bars via <code>/market/EUR/USD/candles?limit=500</code> and <code>/predictions</code>. AI can reason over this history.
      </div>
    </div>
  )
}

// Helper to paginate older candles by increasing limit (simple) — backend currently supports limit up to 1000
export function usePastCandlesPage(pair: string) {
  const [limit, setLimit] = useState(300)
  const [rows, setRows] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const canLoadMore = limit < 1000

  const load = async (nextLimit?: number) => {
    if (!LIVE_MODE) return
    setLoading(true)
    try {
      const res = await liveApi.marketCandles(pair, nextLimit ?? limit)
      setRows(res.candles as any)
    } catch {} finally { setLoading(false)}
  }

  useEffect(()=>{ load() }, [pair, limit])

  const pageInfo = useMemo(()=> ({ total: rows.length, limit }), [rows, limit])

  return { rows, loading, limit, setLimit: (n:number)=>setLimit(n), loadMore: () => setLimit(l=> Math.min(1000, l+200)), canLoadMore, pageInfo }
}

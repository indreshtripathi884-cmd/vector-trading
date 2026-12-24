import { useMemo, useState } from 'react'
import { BrainCircuit, ChevronDown, ChevronUp, Eye, Target, Activity, Clock3 } from 'lucide-react'
import { analyzeChart } from './AiAnalyst'
import { useLiveSignal } from './useLiveSignal'
import { useLiveAnalytics } from './useLiveAnalytics'
import { formatPrice } from '../data'

type Props = {
  raw: any[]
  analysis: any | null
  plot: { W: number; H: number; x: (idx:number)=>number; y:(v:number)=>number; compact: boolean }
  pair: string
  variant?: 'overlay' | 'card' | 'both'
}

export function AiLiveReadout({ analysis, pair }: { analysis: any; pair: string }) {
  if (!analysis) return null
  const items = [
    { k: 'Price', v: formatPrice(pair, Math.round(analysis.price*100000)) },
    { k: 'RSI', v: analysis.rsi?.toFixed(1) ?? '—' },
    { k: 'Sentiment', v: analysis.sentiment ?? '—' },
    { k: 'Volatility', v: analysis.volatility_regime ?? analysis.volatility ?? '—' },
    { k: 'Source', v: analysis.source ?? '—' },
  ]
  return (
    <div className="ai-live-readout" style={{ display:'flex', gap:8, flexWrap:'wrap', fontSize:11 }}>
      {items.map(i=> (
        <span key={i.k} style={{ background:'rgba(255,255,255,0.06)', padding:'4px 7px', borderRadius:8 }}>
          <b style={{ opacity:0.7, marginRight:4 }}>{i.k}</b>{i.v}
        </span>
      ))}
    </div>
  )
}

export function AiDrawOverlay({ raw, analysis, plot, pair, variant='both' }: Props) {
  // AI auto-draws without user click — always ON for live chart
  const [on, setOn] = useState(true)
  const [open, setOpen] = useState(false)
  const market = { pair } as any
  const liveSig = useLiveSignal(market, true)
  const liveAnalytics = useLiveAnalytics(true)

  const insight = useMemo(() => {
    if (!raw?.length) return null
    // AI reads current time se last 3 days tak saare markets — map raw to CandleLike
    const bars = raw.map((c:any,i:number)=> ({
      open: c.open, high: c.high, low: c.low, close: c.close, index: c.index ?? i, time: c.time ?? Date.now() - (raw.length-1-i)*60000
    }))
    const pred = liveSig.ticket as any
    return analyzeChart(bars, analysis, pred)
  }, [raw, analysis, liveSig.ticket])

  if (!insight) return null

  const { levels, trend } = insight
  const biasColor = insight.bias==='BULLISH' ? '#1ede9b' : insight.bias==='BEARISH' ? '#ff5a6e' : '#8ea0c0'

  const showOverlay = variant==='both' || variant==='overlay'
  const showCard = variant==='both' || variant==='card'
  return (
    <div style={variant==='overlay' ? { width: plot.W, height: plot.H, position:'relative' } : undefined}>
      {/* SVG overlay — AI auto-draws trend + S/R + 3-day range without user click */}
      {on && showOverlay && (
        <svg width={plot.W} height={plot.H} style={{ position:'absolute', left:0, top:0, pointerEvents:'none', overflow:'hidden' }} aria-hidden>
          {/* 3-day high/low channel (AI reads last 3 days) */}
          {insight.meta.threeDayHigh != null && (
            <>
              <line x1={0} x2={plot.W} y1={plot.y(insight.meta.threeDayHigh)} y2={plot.y(insight.meta.threeDayHigh)} stroke="#a78bfa" strokeWidth={0.8} strokeDasharray="8 6" opacity={0.25} />
              <line x1={0} x2={plot.W} y1={plot.y(insight.meta.threeDayLow!)} y2={plot.y(insight.meta.threeDayLow!)} stroke="#a78bfa" strokeWidth={0.8} strokeDasharray="8 6" opacity={0.25} />
            </>
          )}
          {/* trend line across AI window */}
          <line x1={plot.x(trend.x1)} y1={plot.y(trend.y1)} x2={plot.x(trend.x2)} y2={plot.y(trend.y2)} stroke={biasColor} strokeWidth={plot.compact?1.2:1.5} strokeDasharray="7 5" opacity={0.45} />
          <circle cx={plot.x(trend.x1)} cy={plot.y(trend.y1)} r={plot.compact?2.2:3.2} fill={biasColor} stroke="#0b1321" strokeWidth={1} />
          <circle cx={plot.x(trend.x2)} cy={plot.y(trend.y2)} r={plot.compact?2.2:3.2} fill={biasColor} stroke="#0b1321" strokeWidth={1} />
          {/* support/resistance — limit to 2 strongest to avoid overlapping BUY/SELL prediction line */}
          {levels.slice(0,2).map((l, i)=> (
            <g key={i} opacity={0.95}>
              <line x1={0} x2={plot.W} y1={plot.y(l.price)} y2={plot.y(l.price)} stroke={l.kind==='support' ? '#20e49a' : '#ff5a6e'} strokeWidth={1.3} strokeDasharray={l.strength>1 ? '0' : '6 4'} opacity={0.85} />
              {(() => { const ly = Math.max(10, Math.min(plot.H - 10, plot.y(l.price))); return (<>
              <rect x={plot.W- (plot.compact?46:62)} y={ly- (plot.compact?8:10)} width={plot.compact?44:60} height={plot.compact?16:20} rx={6} fill={l.kind==='support' ? '#0b241a' : '#2b1420'} stroke={l.kind==='support' ? '#20e49a' : '#ff5a6e'} strokeOpacity={0.7} />
              <text x={plot.W- (plot.compact?24:32)} y={ly+ (plot.compact?4:5)} textAnchor="middle" fontSize={plot.compact?8:10} fill={l.kind==='support' ? '#8ff0c8' : '#ffb3be'} fontWeight={700}>{(l.price/100000).toFixed(5)}</text></>)})()}
            </g>
          ))}
        </svg>
      )}

      {/* Insight card */}
      {showCard && (
      <div className="ai-insight-card" style={{
        marginTop:8, background:'linear-gradient(180deg, rgba(15,22,40,0.98), rgba(10,16,30,0.96))',
        border:'1px solid rgba(120,140,200,0.18)', borderRadius:12, padding:10, color:'#e6ebf7'
      }}>
        <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', gap:8, flexWrap:'wrap' }}>
          <div style={{ display:'flex', alignItems:'center', gap:8, flexWrap:'wrap', minWidth:0, flex:'1 1 180px' }}>
            <span style={{ background:biasColor, color:'#081018', padding:'4px 8px', borderRadius:999, fontSize:11, fontWeight:800, flexShrink:0 }}>{insight.bias}</span>
            <strong style={{ fontSize:13, display:'flex', alignItems:'center', gap:6, minWidth:0, flexWrap:'wrap' }}><BrainCircuit size={15} style={{ flexShrink:0 }}/> <span style={{ minWidth:0 }}>{insight.headline}</span></strong>
            <span style={{ fontSize:11, opacity:0.7, whiteSpace:'nowrap' }}>{insight.confidence}% AI confidence</span>
            <span style={{ fontSize:10, background:'rgba(167,139,250,0.16)', color:'#c4b5fd', padding:'3px 7px', borderRadius:999, fontWeight:700 }}>{insight.meta.windowLabel}</span>
            {(() => {
              const a = liveAnalytics.data
              const acc = a?.last_24h?.accuracy ?? a?.accuracy
              const txt = acc != null ? `${(acc*100).toFixed(1)}% accuracy` : null
              const total = a?.last_24h?.total ?? a?.resolved_directional ?? a?.total
              return txt ? <span style={{ fontSize:11, background:'rgba(32,228,154,0.14)', color:'#7af0c0', padding:'3px 7px', borderRadius:999, fontWeight:700, whiteSpace:'nowrap' }}>{txt}{total ? ` · ${total} preds` : ''}</span> : null
            })()}
          </div>
          <div style={{ display:'flex', gap:6, flexShrink:0 }}>
            <button type="button" onClick={()=>setOn(v=>!v)} title="Toggle AI drawings" style={{ background:on?'#1a2740':'#0f1a30', border:'1px solid rgba(255,255,255,0.1)', color:'#cfe0ff', padding:'6px 10px', borderRadius:8, display:'flex', alignItems:'center', gap:6 }}>
              <Eye size={14}/> {on?'AI Draw: On':'AI Draw: Off'}
            </button>
            <button type="button" onClick={()=>setOpen(v=>!v)} style={{ background:'transparent', border:'1px solid rgba(255,255,255,0.12)', color:'#cfe0ff', padding:'6px 8px', borderRadius:8 }}>
              {open ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
            </button>
          </div>
        </div>

        {open && (
          <>
            <AiLiveReadout analysis={analysis} pair={pair} />
            <ul style={{ margin:'8px 0 6px', paddingLeft:16, fontSize:12, lineHeight:1.5, opacity:0.95 }}>
              {insight.reasoning.map((r,i)=>(<li key={i}>{r}</li>))}
            </ul>
            <div style={{ background:'rgba(255,255,255,0.06)', borderRadius:8, padding:'8px 10px', fontSize:12, display:'flex', gap:8, alignItems:'center' }}>
              <Target size={14} color={biasColor}/> <span><b>AI Plan:</b> {insight.suggestion}</span>
            </div>
            <div style={{ display:'flex', gap:6, marginTop:8, flexWrap:'wrap' }}>
              <span style={{ fontSize:11, background:'rgba(255,255,255,0.07)', padding:'4px 8px', borderRadius:999, display:'flex', alignItems:'center', gap:6 }}><Activity size={12}/> Trend: {trend.kind} slope {trend.slope.toFixed(2)}</span>
              {levels.map(l=> (
                <span key={l.price} style={{ fontSize:11, background:l.kind==='support' ? 'rgba(32,228,154,0.15)' : 'rgba(255,90,110,0.15)', padding:'4px 8px', borderRadius:999 }}>
                  {l.kind==='support'?'Support':'Resistance'} {(l.price/100000).toFixed(5)} ×{l.touchCount}
                </span>
              ))}
              {liveSig.ticket ? <span style={{ fontSize:11, background:'rgba(168,120,255,0.18)', padding:'4px 8px', borderRadius:999, display:'flex', alignItems:'center', gap:6 }}><Clock3 size={12}/> Live { (liveSig.ticket.direction||'').toString()} { (liveSig.ticket as any).duration|| (liveSig.ticket as any).duration_minutes}m · {(liveSig.ticket as any).confidence ? `${(liveSig.ticket as any).confidence}% conf` : `${Math.round(((liveSig.ticket as any).up_probability||0.5)*100)}%`}</span> : <span style={{ fontSize:11, background:'rgba(255,255,255,0.07)', padding:'4px 8px', borderRadius:999 }}>No live model signal — abstaining (AI still draws 3-day levels)</span>}
              {(() => {
                const a = liveAnalytics.data
                if (!a) return null
                // Real data: last_24h is truth, fallback to overall
                const d = a.last_24h || a
                const acc = d.accuracy ?? a.accuracy
                if (acc == null) return null
                const w = d.correct ?? a.correct ?? 0
                const l = d.incorrect ?? a.incorrect ?? 0
                const tot = d.total ?? d.resolved_directional ?? (w+l)
                return <span style={{ fontSize:11, background:'rgba(16,185,129,0.18)', color:'#a7f3d0', padding:'4px 8px', borderRadius:999, fontWeight:700 }}>Real 24h: {w}W/{l}L · {tot} preds · {(acc*100).toFixed(1)}% win</span>
              })()}
            </div>
          </>
        )}
      </div>
      )}
    </div>
  )
}

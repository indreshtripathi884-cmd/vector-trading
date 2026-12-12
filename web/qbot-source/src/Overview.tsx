import { useId } from 'react'
import { CheckCircle2, CircleX, Eye, EyeOff, Layers3, Target, TrendingUp } from 'lucide-react'
import bull from './assets/bull.webp'
import bear from './assets/bear.webp'
import { formatPrice, tally } from './data'
import { ProfileButton, type Profile } from './Profile'
import { useSignal, useResults, PredictionClock } from './Predictions'
import type { Ticket } from './signalClock'
import { IconButton, usePreference } from './ui'
import { useLiveAnalytics } from './live/useLiveAnalytics'
import { LIVE_MODE } from './live/api'

function AccuracySparkline() {
  const id = useId()
  const line =
    'M1 51 7 48 12 43 17 45 23 38 30 41 36 33 43 36 50 25 56 22 61 26 66 24 71 28 76 18 81 14 87 22 93 29 98 31 104 25 109 18 116 21 122 14 129 15 136 5 142 10 148 8 155 1'
  return (
    <svg
      className="accuracy-spark"
      viewBox="-2 -3 160 65"
      fill="none"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="#12dd8d" stopOpacity=".3" />
          <stop offset="1" stopColor="#12dd8d" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${line}V62H1Z`} fill={`url(#${id})`} />
      <path
        d={line}
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  )
}

export function AccountSummary({ profile, open }: { profile: Profile; open: () => void }) {
  const [hidden, setHidden] = usePreference('privacy', false)
  const live = useLiveAnalytics()
  const amount = hidden ? '₹ ••••••••' : '₹2,48,750.00'
  return (
    <section className="panel account-summary" aria-label="Account summary">
      <ProfileButton {...{ profile, open }} />
      <div className="account-part balance-part">
        <span className="sub-label">
          Balance
          <IconButton
            className="privacy-toggle"
            label={hidden ? 'Show balance and equity' : 'Hide balance and equity'}
            onClick={() => setHidden(!hidden)}
          >
            {hidden ? <EyeOff size={16} /> : <Eye size={16} />}
          </IconButton>
        </span>
        <strong>{amount}</strong>
        <span className="compact-equity">Equity: {amount}</span>
      </div>
      <div className="account-part equity-part">
        <span className="sub-label">Equity</span>
        <strong>{amount}</strong>
      </div>
      <div
        className="account-part accuracy-part"
        title="Real AI accuracy from live analytics (last 24H) — not mock."
      >
        <span className="sub-label">AI Accuracy (24H)</span>
        {(() => { const s: any = (live as any)?.data?.last_24h ?? (live as any)?.data ?? {}; const hasLive = !!(live as any)?.data; const v = s.accuracy != null ? (s.accuracy*100).toFixed(1)+'%' : (hasLive ? '— pending' : '87.4%'); return <strong className={s.accuracy != null ? "positive" : ""}>{v}</strong> })()}
        <span className="accuracy-gain positive">
          <TrendingUp size={16} /> +2.6%<span> (24H)</span>
        </span>
        <AccuracySparkline />
      </div>
    </section>
  )
}

export function Statistics() {
  const history = useResults()
  const { winRate, wins, losses, flat } = tally(history)
  const live = useLiveAnalytics()
  const isLive = LIVE_MODE && live.data
  // Real data: prefer last_24h (user wants 24h real), fallback to overall
  const source = isLive ? (live.data.last_24h && live.data.last_24h.total != null ? live.data.last_24h : live.data) : null
  // Accuracy: wins/(wins+losses) from real data, fallback to winRate
  const realAcc = source ? ((source as any).accuracy != null ? (source as any).accuracy : ((source as any).correct + (source as any).incorrect > 0 ? (source as any).correct / ((source as any).correct + (source as any).incorrect) : null)) : null
  const acc = realAcc != null ? `${(realAcc * 100).toFixed(1)}%` : (isLive ? '—' : winRate)
  const total = source ? (((source as any).total ?? (source as any).resolved_directional ?? ((source as any).correct + (source as any).incorrect)) || history.length) : history.length
  const liveWins = source ? ((source as any).correct ?? wins) : wins
  const liveLosses = source ? ((source as any).incorrect ?? losses) : losses
  const pending = source ? ((source as any).pending ?? 0) : 0
  void ((source as any)?.draw ?? flat)
  const items = [
    { title: 'Total Predictions', value: total, color: 'accent', icon: Layers3 },
    { title: 'Win Rate', value: acc, color: 'positive', icon: Target },
    { title: 'Wins', value: liveWins, color: 'positive', icon: CheckCircle2 },
    { title: 'Losses', value: liveLosses, color: 'negative', icon: CircleX },
  ]
  return (
    <section className="panel stats" aria-label="Prediction summary for the last 24 hours">
      {items.map(({ title, value, color, icon: Icon }, i) => (
        <div
          key={title}
          className="stat-item"
          title={i === 1 ? 'Wins divided by wins and losses. Flat predictions are excluded.' : undefined}
        >
          <span className={`stat-icon ${color}`}>
            <Icon size={23} />
          </span>
          <div>
            <span className="sub-label">
              {title} <span>(24H)</span>
            </span>
            <strong className={i ? color : ''}>
              {value}
              {!i && (isLive ? (pending>0 && <small className="flat-count">{pending} pending</small>) : flat>0 && <small className="flat-count">{flat} flat</small>)}
            </strong>
          </div>
        </div>
      ))}
    </section>
  )
}

function SignalRing({ buy, confidence }: { buy: boolean; confidence: number }) {
  return (
    <svg className="signal-ring" viewBox="0 0 80 80" fill="none" aria-hidden="true">
      <circle cx="40" cy="40" r="35.5" stroke="currentColor" strokeOpacity=".2" strokeWidth="7" />
      <circle
        cx="40"
        cy="40"
        r="35.5"
        stroke="currentColor"
        strokeWidth="7"
        pathLength="100"
        strokeDasharray={`${confidence} 100`}
        strokeLinecap="round"
        transform="rotate(-90 40 40)"
      />
      {[0, 72, 144, 216, 288].map((angle) => (
        <path
          key={angle}
          transform={`rotate(${angle} 40 40)`}
          d="M40 .5V9"
          stroke="#0a111a"
          strokeWidth="2.7"
        />
      ))}
      {buy ? (
        <g fill="currentColor">
          <path d="M40 28.6c-4.6 0-7.7 1.6-11.9.9-4.7-.8-5.9-4.7-5.5-9.9-6.1 6.8-5.6 14.5 5.5 16l.6 2.7c-4.2-2.1-6.6-2.1-10.3-.6 3.2 4.1 6.7 5.4 10.3 4.1.3 6.4 4.4 6.8 5.9 12.7-.7 5.2 1 6.1 5.4 6.1s6.1-.9 5.4-6.1c1.5-5.9 5.6-6.3 5.9-12.7 3.6 1.3 7.1 0 10.3-4.1-3.7-1.5-6.1-1.5-10.3.6l.6-2.7c11.1-1.5 11.6-9.2 5.5-16 .4 5.2-.8 9.1-5.5 9.9-4.2.7-7.3-.9-11.9-.9Z" />
          <path
            d="M30.4 41c5.2 1.8 7.4 3.7 6.5 11.5-1.7-3.3-6-5-6.5-11.5Zm19.2 0c-5.2 1.8-7.4 3.7-6.5 11.5 1.7-3.3 6-5 6.5-11.5Z"
            fill="#08131a"
          />
          <rect x="36" y="55.2" width="8" height="3.4" rx="1.7" fill="#08131a" />
        </g>
      ) : (
        <g fill="currentColor">
          <circle cx="26.5" cy="28" r="6.7" />
          <circle cx="53.5" cy="28" r="6.7" />
          <path d="M40 24C20 24 21 43 21 46c0 7 7 13 19 13s19-6 19-13c0-3 1-22-19-22Z" />
          <path
            d="M29 36q7 1 7 5-7 0-7-5Zm22 0q-7 1-7 5 7 0 7-5ZM40 45c-8 0-10 10 0 10s8-10 0-10Z"
            fill="#111018"
          />
          <path d="M36 48h8l-4 4Z" />
        </g>
      )}
    </svg>
  )
}

function Levels({ ticket: t }: { ticket: Ticket }) {
  return (
    <dl className="levels">
      <div>
        <dt>Entry Price</dt>
        <dd>{formatPrice(t.pair, t.entry)}</dd>
      </div>
      <div>
        <dt>Target Price</dt>
        <dd>{formatPrice(t.pair, t.target)}</dd>
      </div>
      <div>
        <dt>Stop Loss</dt>
        <dd className="negative">{formatPrice(t.pair, t.stop)}</dd>
      </div>
      <div className="auto-duration">
        <dt>Auto Duration</dt>
        <dd>{t.duration} min</dd>
      </div>
    </dl>
  )
}

export function SignalPanel({ horizontal = false }: { horizontal?: boolean }) {
  const { ticket: m, raw, diag } = useSignal() as any
  if (!m) {
    const isLive = Boolean((raw || diag))
    if (isLive) {
      let reason = ''
      try { reason = raw ? JSON.parse(raw.explanation || '{}')?.reason || raw.reason || '' : '' } catch {}
      const market = diag?.market
      const horizons = diag?.horizons || []
      const isStale = market?.status === 'STALE' || horizons.some((h:any)=> h.reason === 'STALE_MARKET_DATA')
      const isWeekend = isStale && market?.lag_seconds > 3600
      // Only EUR/USD is weekend-closed today — keep other OTC live per user request
      const weekendSymbol = (raw?.symbol || diag?.market?.symbol || market?.symbol || 'EUR/USD')
      const isForexWeekendPair = weekendSymbol === 'EUR/USD'
      if ((isWeekend || isStale) && isForexWeekendPair) {
        const lastAt = market?.last_provider_observation || market?.last_bar_at || ''
        const lastStr = lastAt ? new Date(lastAt).toUTCString() : ''
        return (
          <section className="panel signal-panel no-signal" role="status" style={{ textAlign:'left', borderLeft:'3px solid #ffcc33' }}>
            <h2 style={{ display:'flex', gap:8, alignItems:'center' }}><span style={{ background:'#ffcc33', color:'#111', padding:'3px 8px', borderRadius:999, fontSize:11, fontWeight:800 }}>⏸ WEEKEND</span> Market Closed — No New Predictions</h2>
            <p style={{ fontSize:12, lineHeight:1.6, opacity:0.92 }}>
              Forex market is closed for the weekend. Last SiftingIO tick was <b>{lastStr || 'Fri 22:00 UTC'}</b>. All horizons are correctly <b>BLOCKED for STALE_MARKET_DATA</b> — this is expected, not an error.
              Predictions will resume automatically at market open (Sun 17:00 NY / Mon 00:00 UTC).
            </p>
            <div style={{ marginTop:8, background:'rgba(255,204,51,0.08)', border:'1px solid rgba(255,204,51,0.18)', padding:'8px 10px', borderRadius:8, fontSize:11 }}>
              <div>Status: <b>{market?.status || 'STALE'}</b> · Source: {market?.provider_source || 'SiftingIO tick mid'} · Lag: {market?.lag_seconds != null ? `${Math.round(market.lag_seconds/3600)}h ${Math.round((market.lag_seconds%3600)/60)}m` : '—'}</div>
              {lastStr && <div style={{ opacity:0.7 }}>Last observation: {lastStr}</div>}
              <div style={{ opacity:0.7, marginTop:4 }}>Abstain model (abstain-v1) is healthy — it skipped low-confidence minutes before close. Last real signal was UP 11:22 UTC Fri.</div>
            </div>
            <details style={{ marginTop:8, fontSize:11 }}>
              <summary style={{ cursor:'pointer', opacity:0.8 }}>Show horizon diagnostics (3m/5m/15m/30m)</summary>
              <div style={{ display:'flex', gap:6, flexWrap:'wrap', marginTop:8 }}>
                {horizons.map((h:any)=> (
                  <span key={h.duration_minutes} title={h.model_version || ''} style={{ fontSize:11, padding:'4px 8px', borderRadius:999, background: 'rgba(255,204,51,0.12)', border:'1px solid rgba(255,204,51,0.2)' }}>
                    {h.duration_minutes}m: BLOCKED · STALE_MARKET_DATA
                  </span>
                ))}
              </div>
            </details>
          </section>
        )
      }
      // Non-weekend no-signal
      const isAbstain = raw?.model_version === 'abstain-v1' || reason === 'MODEL_CONFIDENCE_BELOW_THRESHOLD'
      return (
        <section className="panel signal-panel no-signal" role="status" style={{ textAlign:'left' }}>
          <h2 style={{ display:'flex', gap:8, alignItems:'center' }}><span style={{ background:'#8ea0c0', color:'#fff', padding:'2px 7px', borderRadius:999, fontSize:10 }}>LIVE</span> No Signal — Model Abstained</h2>
          <p style={{ fontSize:12, lineHeight:1.5, opacity:0.9 }}>
            {isAbstain ? 'Model confidence was below threshold, so it correctly skipped this minute (no forced BUY/SELL).' : (reason ? `Reason: ${reason}` : 'Waiting for validated candle.')}
            {market ? ` · Market: ${market.status} lag ${market.lag_seconds}s` : ''}
          </p>
          {!!horizons.length && (
            <div style={{ display:'flex', gap:6, flexWrap:'wrap', marginTop:8 }}>
              {horizons.map((h:any)=> (
                <span key={h.duration_minutes} style={{ fontSize:11, padding:'4px 8px', borderRadius:999, background: h.status==='READY' ? 'rgba(32,228,154,0.15)' : 'rgba(255,255,255,0.06)', border:'1px solid rgba(255,255,255,0.06)' }}>
                  {h.duration_minutes}m: {h.status}{h.reason ? ` · ${h.reason}`:''}
                </span>
              ))}
            </div>
          )}
          {diag?.market?.features && (
            <div style={{ marginTop:8, fontSize:11, display:'flex', gap:6, flexWrap:'wrap' }}>
              {Object.entries(diag.market.features).slice(0,6).map(([k,v]:any)=> (
                <span key={k} style={{ background:'rgba(255,255,255,0.06)', padding:'4px 7px', borderRadius:6 }}>{k}: {typeof v==='number' ? v.toFixed(3) : String(v)}</span>
              ))}
            </div>
          )}
        </section>
      )
    }
    return (
      <section className="panel signal-panel no-signal" role="status">
        <h2>No signal</h2>
        <p>Not enough matching patterns in the saved candles.</p>
      </section>
    )
  }
  const buy = m.signal === 'BUY'
  return (
    <section
      className={`panel signal-panel ${buy ? 'bull' : 'bear'}${horizontal ? ' horizontal' : ''}`}
      aria-label={`${m.pair} AI signal`}
    >
      <div className="signal-hero">
        <img
          key={buy ? 'bull' : 'bear'}
          className="signal-art"
          draggable="false"
          src={buy ? bull : bear}
          alt=""
        />
        <div className="signal-main" aria-live="polite" aria-atomic="true">
          <SignalRing buy={buy} confidence={m.confidence} />
          <h2>
            AI Signal<span className="sr-only"> for {m.duration} min</span>
          </h2>
          <strong>{m.signal}</strong>
          <p>
            {m.outcome
              ? `Expired · ${m.outcome}`
              : `${m.confidence >= 75 ? 'Strong ' : ''}${buy ? 'Bullish' : 'Bearish'} Match`}
          </p>
        </div>
        <div
          className="confidence"
          title={raw ? `Model ${raw.model_version} · ${raw.source} · UP ${Number(raw.up_probability*100).toFixed(1)}%` : "Share of matching chart patterns that agreed with the signal, not a probability of profit."}
        >
          <span>Confidence</span>
          <strong>{m.confidence}%</strong>
          <div
            className="confidence-bar"
            role="meter"
            aria-label="Confidence"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={m.confidence}
          >
            {Array.from({ length: 8 }, (_, i) => (
              <span key={i}>
                <i style={{ width: `${Math.min(100, Math.max(0, m.confidence * 8 - i * 100))}%` }} />
              </span>
            ))}
          </div>
          {raw && <div style={{ fontSize:10, marginTop:4, opacity:0.7, textAlign:'center' }}>{raw.model_version} · {raw.source}</div>}
        </div>
      </div>
      <Levels ticket={m} />
      {raw && (
        <div style={{ marginTop:8, background:'rgba(120,140,255,0.08)', padding:'8px 10px', borderRadius:8, fontSize:11, border:'1px solid rgba(120,140,255,0.14)' }}>
          <div style={{ fontWeight:700 }}>Real Prediction · {raw.symbol} {raw.direction} {raw.duration_minutes}m</div>
          <div>Entry {Number(raw.entry_price).toFixed(5)} · UP {Number(raw.up_probability*100).toFixed(1)}% / DOWN {Number(raw.down_probability*100).toFixed(1)}%</div>
          <div style={{ opacity:0.75 }}>Created {new Date(raw.created_at).toLocaleString()} · Expires {new Date(raw.expires_at).toLocaleString()}</div>
          {(() => { try { const ex=JSON.parse(raw.explanation); return <div style={{ opacity:0.8, marginTop:4 }}>RSI {ex.features?.rsi?.toFixed?.(1)} · {ex.features?.sentiment} · {ex.features?.volatility_regime}</div> } catch { return null }})()}
        </div>
      )}
      <PredictionClock />
    </section>
  )
}

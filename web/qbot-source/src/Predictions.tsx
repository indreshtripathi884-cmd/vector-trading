import { createContext, useContext, useLayoutEffect, useState, type ReactNode } from 'react'
import { ArrowRight, BrainCircuit, Check, CircleHelp, Clock3, RefreshCw, X } from 'lucide-react'
import { history, formatPrice, toPoints, type Market, type Prediction } from './data'
import { advance, type Ticket, type ClosedTicket, type Schedule } from './signalClock'
import { IconButton, Modal } from './ui'
import { LIVE_MODE, liveApi } from './live/api'

type SignalState = {
  ticket: Ticket | null
  auto: boolean
  setAuto: (v: boolean) => void
  next: () => void
  explain: () => void
  raw?: any
  diag?: any
}
const SignalContext = createContext<SignalState | null>(null)
const RecordsContext = createContext<ClosedTicket[]>([])
export function useSignal() {
  const ctx = useContext(SignalContext)
  if(!ctx) return { ticket: null, auto: false, setAuto: ()=>{}, next: ()=>{}, explain: ()=>{} } as SignalState
  return ctx
}
export function useSessionRecords() {
  return useContext(RecordsContext)
}
export function useResults(): Prediction[] {
  const closed = useSessionRecords()
  return closed.length ? [...closed, ...history] : history
}
export function clockText(seconds: number) {
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}
const localTime = new Intl.DateTimeFormat('en-GB', { timeStyle: 'medium', hour12: false }).format

function TimeframeDetails({ ticket: t, close }: { ticket: Ticket; close: () => void }) {
  const tone = t.signal === 'BUY' ? 'positive' : 'negative'
  const selected = t.comparisons.find((c) => c.duration === t.duration)!
  const tied = t.comparisons.some((c) => c !== selected && c.agreement === selected.agreement)
  return (
    <Modal name="AI timeframe" className="timeframe-modal" close={close}>
      <div className="timeframe-details">
        <div className="modal-heading">
          <h2>
            <BrainCircuit size={21} />
            AI timeframe
          </h2>
          <IconButton label="Close timeframe details" onClick={close}>
            <X />
          </IconButton>
        </div>
        <div className="timeframe-summary">
          <div>
            <strong>
              {t.pair} <span className={tone}>{t.signal}</span>
            </strong>
            <span>
              {t.duration} min · {t.outcome || clockText(t.remaining)}
            </span>
          </div>
          <div className="signal-times">
            <div>
              <span>Start</span>
              <strong>{localTime(t.startedAt)}</strong>
            </div>
            <div>
              <span>Entry</span>
              <strong>{formatPrice(t.pair, t.entry)}</strong>
            </div>
            <div>
              <span>Expiry</span>
              <strong>{localTime(t.endsAt)}</strong>
            </div>
          </div>
        </div>
        <div className="comparison-section">
          <h3>
            Why {t.duration} {t.duration === 1 ? 'minute' : 'minutes'}?
          </h3>
          <p>
            {Math.max(selected.up, selected.down)} of {selected.total} similar patterns in the saved 1m
            candles ended {t.signal === 'BUY' ? 'higher' : 'lower'} after {t.duration} min.{' '}
            {tied
              ? 'Ties go to closer matches, then shorter durations.'
              : `That’s the strongest agreement across all seven durations.`}
          </p>
          <ul className="duration-comparison" aria-label="Pattern agreement by duration">
            {t.comparisons.map(({ duration, agreement, up, down, total }) => {
              const isSelected = duration === t.duration
              const rate = `${Math.round(100 * agreement)}%`
              return (
                <li key={duration} aria-current={isSelected ? 'true' : undefined} data-duration={duration}>
                  <span>{duration} min</span>
                  <span className="agreement-track" aria-hidden="true">
                    <i style={{ width: `${total ? (up / total) * 100 : 0}%` }} />
                  </span>
                  <span className="match-counts" aria-label={`${up} higher, ${down} lower`}>
                    <span className="positive">↑ {up}</span>
                    <span className="negative">↓ {down}</span>
                  </span>
                  <strong>{rate}</strong>
                  {isSelected && <Check aria-label="Selected" size={15} />}
                </li>
              )
            })}
          </ul>
          <p className="comparison-note">
            Each row counts higher and lower closes. A new analysis can repeat the same direction. Agreement
            is not a win probability.
          </p>
        </div>
        <p className="timing-note">
          <Clock3 size={16} />
          The solid line shows elapsed time. The dashed line shows time left, not a future price. Times are
          local.
        </p>
      </div>
    </Modal>
  )
}

export function Predictions({
  market,
  showing,
  children,
}: {
  market: Market
  showing: boolean
  children: ReactNode
}) {
  const [auto, setAuto] = useState(true)
  const [details, setDetails] = useState(false)
  const [schedule, setSchedule] = useState<Schedule>(() =>
    advance({ ticket: null, closed: [] }, market, showing, Date.now(), false),
  )
  const [liveTicket, setLiveTicket] = useState<Ticket | null>(null)
  const [liveClosed, setLiveClosed] = useState<ClosedTicket[]>([])
  const [liveRaw, setLiveRaw] = useState<any>(null)
  const [diag, setDiag] = useState<any>(null)
  useLayoutEffect(() => {
    if (!showing) setDetails(false)
    if (LIVE_MODE) {
      // Pure live: all OTC pairs stay live, only EUR/USD may show weekend banner (handled in SignalPanel)
      // No early return for other pairs — try live history for every market
      let dead = false
      const mapToTicket = (r: any): Ticket | null => {
        if (!r || r.direction === 'NO SIGNAL' || r.direction === 'INVALID SOURCE') return null
        const ends = new Date(r.expires_at).getTime()
        const starts = new Date(r.created_at).getTime()
        const now = Date.now()
        if (ends <= now) return null
        const remaining = Math.max(0, Math.ceil((ends - now) / 1000))
        const progress = Math.max(0, Math.min(1, 1 - (ends - now) / (ends - starts)))
        const dur = r.duration_minutes ?? r.duration ?? 3
        try { JSON.parse(r.explanation || '{}') } catch {}
        return {
          pair: r.symbol || market.pair,
          signal: (r.direction === 'UP' ? 'BUY' : 'SELL') as any,
          entry: toPoints(r.symbol || market.pair, Number(r.entry_price)),
          entryIndex: 0,
          target: toPoints(r.symbol || market.pair, Number(r.entry_price)) + 120,
          stop: toPoints(r.symbol || market.pair, Number(r.entry_price)) - 120,
          confidence: Math.round(Math.max(Number(r.up_probability||0.5), Number(r.down_probability||0.5)) * 100),
          duration: dur as any,
          comparisons: [],
          startedAt: starts,
          endsAt: ends,
          remaining,
          progress,
        }
      }
      const poll = async () => {
        try {
          const rows: any[] = await liveApi.history(market.pair, 20)
          if (dead) return
          if (!rows.length) { setLiveTicket(null); return }
          const now = Date.now()
          let activeRow: any = null
          const closedRows: any[] = []
          for (const r of rows) {
            const exp = new Date(r.expires_at).getTime()
            if ((r.direction === 'UP' || r.direction === 'DOWN') && exp > now && !activeRow) activeRow = r
            else if (r.direction === 'UP' || r.direction === 'DOWN') closedRows.push(r)
          }
          if (activeRow) {
            const mapped = mapToTicket(activeRow)
            if (mapped) { setLiveTicket(mapped); setLiveRaw(activeRow) }
            else { setLiveTicket(null); setLiveRaw(activeRow) }
          } else {
            setLiveTicket(null)
            // keep last NO SIGNAL raw for banner
            const noSig = rows.find((r:any)=> r.direction==='NO SIGNAL')
            if (noSig) setLiveRaw(noSig)
          }
          try {
            const d = await liveApi.diagnostics()
            if (!dead) setDiag(d)
          } catch {}
          // Map closed rows to ClosedTicket shape for History
          const mappedClosed = closedRows.slice(0, 20).map((r: any) => ({
            pair: r.symbol,
            signal: (r.direction === 'UP' ? 'BUY' : 'SELL') as any,
            entry: toPoints(r.symbol, Number(r.entry_price)),
            exit: r.actual_price != null ? toPoints(r.symbol, Number(r.actual_price)) : toPoints(r.symbol, Number(r.entry_price)),
            pips: r.actual_price != null ? (r.direction === 'UP' ? Math.round((Number(r.actual_price)-Number(r.entry_price))*10000*10)/10 : Math.round((Number(r.entry_price)-Number(r.actual_price))*10000*10)/10) : 0,
            outcome: (r.outcome === 'CORRECT' ? 'WIN' : r.outcome === 'INCORRECT' ? 'LOSS' : r.outcome === 'DRAW' ? 'FLAT' : undefined) as any,
            time: new Date(r.created_at).toLocaleTimeString(),
            id: r.id,
            duration: r.duration_minutes ?? r.duration,
            finishedAt: new Date(r.expires_at).getTime(),
            source: r.source,
            model_version: r.model_version,
          }))
          setLiveClosed(mappedClosed as any)
        } catch {}
      }
      poll()
      const h = window.setInterval(poll, 8000)
      const tick = window.setInterval(() => {
        setLiveTicket((t) => {
          if (!t || (t as any).outcome) return t
          const left = t.endsAt - Date.now()
          if (left <= 0) {
            // Let next poll replace with closed from backend; keep as expired until then
            return { ...t, remaining: 0, progress: 1, outcome: 'FLAT' as any }
          }
          const remaining = Math.ceil(left / 1000)
          const progress = 1 - left / (t.endsAt - t.startedAt)
          return { ...t, remaining, progress }
        })
      }, 1000)
      return () => {
        dead = true
        clearInterval(h)
        clearInterval(tick)
      }
    }
    const refresh = () => {
      const now = Date.now()
      const renew = auto && !document.hidden
      setSchedule((s) => advance(s, market, showing, now, renew))
    }
    refresh()
    const handle = window.setInterval(refresh, 250)
    document.addEventListener('visibilitychange', refresh)
    window.addEventListener('pageshow', refresh)
    return () => {
      clearInterval(handle)
      document.removeEventListener('visibilitychange', refresh)
      window.removeEventListener('pageshow', refresh)
    }
  }, [showing, market, auto])
  const next = () => {
    const now = Date.now()
    setSchedule((s) => (s.ticket?.outcome ? advance(s, market, showing, now, false, true) : s))
  }
  // Use live data when LIVE_MODE, otherwise mock — UI identical
  const ticket = LIVE_MODE ? liveTicket : schedule.ticket
  const closed = LIVE_MODE ? liveClosed : schedule.closed
  return (
    <RecordsContext.Provider value={closed}>
      <SignalContext.Provider value={{ ticket, auto, setAuto, next, explain: () => setDetails(true), raw: liveRaw, diag }}>
        {children}
        {ticket && details && showing && <TimeframeDetails ticket={ticket} close={() => setDetails(false)} />}
      </SignalContext.Provider>
    </RecordsContext.Provider>
  )
}

export function PredictionClock() {
  const { ticket: t, auto, setAuto, next, explain } = useSignal()
  if (!t) return null
  const expired = Boolean(t.outcome)
  const title = `How Q bot chose ${t.duration} ${t.duration === 1 ? 'minute' : 'minutes'}`
  return (
    <div
      className={`prediction-state${expired ? ' expired' : ''}`}
      data-duration={t.duration}
      data-signal={t.signal}
    >
      <div className="clock-heading">
        <button
          type="button"
          className="timeframe-heading"
          aria-label="AI timeframe details"
          aria-haspopup="dialog"
          onClick={explain}
          title={title}
        >
          <BrainCircuit size={20} /> AI Timeframe <CircleHelp size={15} />
        </button>
        <button
          type="button"
          className="auto-clock"
          role="switch"
          aria-label="Auto next signal"
          title="Start the next signal three seconds after expiry"
          aria-checked={auto}
          onClick={() => setAuto(!auto)}
        >
          Auto next <i className="switch" />
        </button>
      </div>
      <div className="timing-body">
        <button
          type="button"
          className="timeframe-scale"
          aria-label={`AI selected ${t.duration} min. Compare timeframes`}
          aria-haspopup="dialog"
          title={title}
          onClick={explain}
        >
          {t.comparisons.map(({ duration }) => (
            <span
              key={duration}
              className="duration-step"
              aria-current={duration === t.duration ? 'true' : undefined}
              data-duration={duration}
            >
              <span>{duration}m</span>
              <i />
            </span>
          ))}
        </button>
        <div className="expiry-clock">
          {expired && !auto ? (
            <button className="next-call-btn" type="button" onClick={next} aria-label="Start next signal">
              Next signal
              <ArrowRight size={14} />
            </button>
          ) : (
            <span className="time-caption">
              {expired ? (
                <>
                  <RefreshCw size={12} /> Next signal
                </>
              ) : (
                'Expires in'
              )}
            </span>
          )}
          <strong className="time-left" role="timer" aria-label="Time until expiry">
            {clockText(t.remaining)}
          </strong>
        </div>
      </div>
      <div className="timer-progress" aria-hidden="true">
        <i style={{ width: `${(1 - t.progress) * 100}%` }} />
      </div>
    </div>
  )
}

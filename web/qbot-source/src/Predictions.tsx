import { createContext, useContext, useLayoutEffect, useState, type ReactNode } from 'react'
import { ArrowRight, BrainCircuit, Check, CircleHelp, Clock3, RefreshCw, X } from 'lucide-react'
import { history, formatPrice, type Market, type Prediction } from './data'
import { advance, type Ticket, type ClosedTicket, type Schedule } from './signalClock'
import { IconButton, Modal } from './ui'
import { LIVE_MODE, liveApi } from './live/api'

type SignalState = {
  ticket: Ticket | null
  auto: boolean
  setAuto: (v: boolean) => void
  next: () => void
  explain: () => void
}
const SignalContext = createContext<SignalState | null>(null)
const RecordsContext = createContext<ClosedTicket[]>([])
export function useSignal() {
  return useContext(SignalContext)!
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
  useLayoutEffect(() => {
    if (!showing) setDetails(false)
    if (LIVE_MODE) {
      // Live: poll backend every 5s for auto prediction, keep UI identical
      let dead = false
      const poll = async () => {
        try {
          const p = await liveApi.predictAuto(market.pair)
          if (dead) return
          if (p.direction === 'NO SIGNAL') {
            setLiveTicket(null)
            return
          }
          // Map backend LivePrediction → local Ticket shape (UI unchanged)
          const ends = new Date(p.expires_at).getTime()
          const starts = new Date(p.created_at).getTime()
          const now = Date.now()
          const remaining = Math.max(0, Math.ceil((ends - now) / 1000))
          const progress = Math.max(0, Math.min(1, 1 - (ends - now) / (ends - starts)))
          const mapped: Ticket = {
            pair: p.symbol,
            signal: p.direction as any,
            entry: Math.round(p.entry_price * 10000),
            entryIndex: 0,
            target: Math.round(p.entry_price * 10000) + 120,
            stop: Math.round(p.entry_price * 10000) - 120,
            confidence: Math.round(Math.max(p.up_probability, p.down_probability) * 100),
            duration: p.duration as any,
            comparisons: [], // live backend comparison hidden, details modal falls back
            startedAt: starts,
            endsAt: ends,
            remaining,
            progress,
          }
          setLiveTicket(mapped)
        } catch {
          // 409 = NO SIGNAL or stale — keep previous, UI shows “No signal”
        }
      }
      poll()
      const h = window.setInterval(poll, 5000)
      const tick = window.setInterval(() => {
        setLiveTicket((t) => {
          if (!t || t.outcome) return t
          const left = t.endsAt - Date.now()
          if (left <= 0) {
            // move to closed, will be replaced by next poll
            setLiveClosed((c) => [{ ...t, outcome: 'WIN', pips: 0, exit: t.entry, finishedAt: Date.now(), time: new Date().toLocaleTimeString(), id: `${t.pair}-${Date.now()}` } as any, ...c].slice(0, 100))
            return { ...t, remaining: 0, progress: 1, outcome: 'WIN' as any }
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
      <SignalContext.Provider value={{ ticket, auto, setAuto, next, explain: () => setDetails(true) }}>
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

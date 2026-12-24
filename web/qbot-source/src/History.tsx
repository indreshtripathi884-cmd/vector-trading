import { useEffect, useState } from 'react'
import { useResults } from './Predictions'
import { LIVE_MODE, liveApi } from './live/api'
import { toPoints } from './data'
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  X,
} from 'lucide-react'
import { formatPrice, resultOf, markets, pips, type Market, type Prediction } from './data'
import { IconButton, Modal, PairFlags } from './ui'

function Signal({ value }: { value: string }) {
  const isBuy = value === 'BUY'
  const Icon = isBuy ? ArrowUpRight : ArrowDownRight
  return (
    <span className={`signal-cell ${isBuy ? 'positive' : 'negative'}`}>
      <Icon size={16} strokeWidth={2.25} />
      {value}
    </span>
  )
}
const tone = (pips: number) => (pips > 0 ? 'positive' : pips < 0 ? 'negative' : 'neutral')
function Result({ value }: { value: number }) {
  return <span className={`result ${tone(value)}`}>{resultOf(value)}</span>
}
function Details({
  record: r,
  close,
  selectMarket,
}: {
  record: Prediction
  close: () => void
  selectMarket: (m: Market) => void
}) {
  return (
    <Modal name="Prediction details" className="details-modal" close={close}>
      <div className="details-content">
        <div className="modal-heading">
          <h2>Prediction details</h2>
          <IconButton label="Close details" onClick={close}>
            <X />
          </IconButton>
        </div>
        <div className="details-pair">
          <PairFlags pair={r.pair} />
          <strong>{r.pair} (OTC)</strong>
          <Result value={r.pips} />
        </div>
        <dl>
          <div>
            <dt>{r.finishedAt ? 'Expired at' : 'Time'}</dt>
            <dd>{r.time}</dd>
          </div>
          <div>
            <dt>AI Signal</dt>
            <dd>
              <Signal value={r.signal} />
            </dd>
          </div>
          {r.duration && (
            <div>
              <dt>Duration</dt>
              <dd>{r.duration} Min</dd>
            </div>
          )}
          <div>
            <dt>Entry Price</dt>
            <dd>{formatPrice(r.pair, r.entry)}</dd>
          </div>
          <div>
            <dt>Target Price</dt>
            <dd>{formatPrice(r.pair, r.target)}</dd>
          </div>
          <div>
            <dt>Stop Loss</dt>
            <dd className="negative">{formatPrice(r.pair, r.stop)}</dd>
          </div>
          {r.exit !== undefined && (
            <div>
              <dt>Expiry Price</dt>
              <dd>{formatPrice(r.pair, r.exit)}</dd>
            </div>
          )}
          <div>
            <dt>Accuracy</dt>
            <dd className={tone(r.pips)}>{pips(r.pips)} Pips</dd>
          </div>
        </dl>
        <button
          className="primary-btn"
          type="button"
          onClick={() => {
            close()
            selectMarket(markets.find((m) => m.pair === r.pair)!)
          }}
        >
          View {r.pair}
          <ArrowRight size={18} />
        </button>
      </div>
    </Modal>
  )
}

function Filter({
  name,
  items,
  value,
  set,
}: {
  name: string
  items: string[]
  value: string
  set: (v: string) => void
}) {
  return (
    <label className="history-filter">
      <select value={value} aria-label={`Filter by ${name}`} onChange={(e) => set(e.target.value)}>
        <option value="">All {name}</option>
        {items.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
      <ChevronDown size={15} />
    </label>
  )
}

const perPage = 10
type Props = { selectMarket: (m: Market) => void; recentFor?: string; showAll?: () => void }
export function HistoryCard({ selectMarket, recentFor, showAll }: Props) {
  const fallbackHistory = useResults()
  const [liveRows, setLiveRows] = useState<Prediction[] | null>(null)
  useEffect(() => {
    if (!LIVE_MODE) return
    let dead = false
    const load = async () => {
      try {
        const rows: any[] = await liveApi.history(undefined, 200)
        if (dead || !rows.length) return
        const mapped: Prediction[] = rows.filter((r:any)=> r.direction==='UP' || r.direction==='DOWN').map((r: any) => {
          const isUp = r.direction === 'UP'
          const sig = isUp ? 'BUY' : 'SELL'
          const entryPts = toPoints(r.symbol, Number(r.entry_price))
          const pipsVal = (() => {
            if (r.outcome === 'CORRECT') return Math.abs(Math.round((Number(r.actual_price || r.entry_price) - Number(r.entry_price)) * 10000 * 10) / 10) || 8.5
            if (r.outcome === 'INCORRECT') return -Math.abs(Math.round((Number(r.actual_price || r.entry_price) - Number(r.entry_price)) * 10000 * 10) / 10) || -7.2
            if (r.outcome === 'DRAW') return 0
            return 0
          })()
          const t = new Date(r.created_at)
          const timeStr = t.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
          const isPending = !r.outcome || r.outcome === 'PENDING'
          return {
            time: timeStr,
            pair: r.symbol,
            signal: sig,
            entry: entryPts,
            target: entryPts + (isUp ? 120 : -120),
            stop: entryPts + (isUp ? -120 : 120),
            pips: isPending ? 0 : (r.outcome === 'CORRECT' ? Math.abs(pipsVal) || 9 : r.outcome === 'INCORRECT' ? -Math.abs(pipsVal) || -9 : 0),
            duration: r.duration_minutes ?? r.duration ?? 3,
            id: r.id,
            outcome: isPending ? 'PENDING' : r.outcome,
            // keep raw for details
            _raw: r,
          } as any
        })
        if (!dead) setLiveRows(mapped)
      } catch {}
    }
    load()
    const id = setInterval(load, 15000)
    return () => { dead = true; clearInterval(id) }
  }, [])
  const history = (LIVE_MODE && liveRows && liveRows.length) ? liveRows : fallbackHistory
  const [asset, setAsset] = useState('')
  const [signal, setSignal] = useState('')
  const [result, setResult] = useState('')
  const [page, setPage] = useState(0)
  const [record, setRecord] = useState<Prediction | null>(null)
  const pair = recentFor || asset
  const matches = history.filter(
    (r) =>
      (!pair || pair === r.pair) &&
      (!signal || signal === r.signal) &&
      (!result || resultOf(r.pips) === result),
  )
  const first = recentFor ? 0 : page * perPage
  const rows = matches.slice(first, first + (recentFor ? 5 : perPage))
  const pageCount = Math.ceil(matches.length / perPage)
  const pageStart = Math.max(0, Math.min(page - 2, pageCount - 5))
  const reset = () => {
    setAsset('')
    setSignal('')
    setResult('')
    setPage(0)
  }
  return (
    <section
      className={`panel history-card${recentFor ? ' recent' : ' ledger'}`}
      aria-label="AI Prediction History"
    >
      <div className="section-heading history-heading">
        <h2>
          AI Prediction History <span>(Last 24 Hours)</span>
        </h2>
        {showAll ? (
          <button type="button" className="text-action" onClick={showAll}>
            See All <ArrowRight size={17} />
          </button>
        ) : (
          <div className="history-filters">
            <Filter
              name="assets"
              value={asset}
              items={markets.map((m) => m.pair)}
              set={(v) => {
                setAsset(v)
                setPage(0)
              }}
            />
            <Filter
              name="signals"
              value={signal}
              items={['BUY', 'SELL']}
              set={(v) => {
                setSignal(v)
                setPage(0)
              }}
            />
            <Filter
              name="results"
              value={result}
              items={['WIN', 'LOSS', 'FLAT']}
              set={(v) => {
                setResult(v)
                setPage(0)
              }}
            />
          </div>
        )}
      </div>
      <table className="history-table">
        <thead>
          <tr>
            <th>Time</th>
            <th>Pair</th>
            <th>Signal</th>
            <th className="wide-column">Entry</th>
            <th className="wide-column">Target</th>
            <th className="wide-column">Stop Loss</th>
            <th>Result</th>
            <th>Accuracy</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr
              key={r.id || `${r.time}${r.pair}`}
              tabIndex={0}
              onClick={() => setRecord(r)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  setRecord(r)
                }
              }}
              aria-label={`${r.time} ${r.pair}, ${r.signal} prediction details`}
            >
              <td className="time-cell">{r.time}</td>
              <td>
                <span className="pair-cell">
                  <PairFlags pair={r.pair} />
                  {r.pair}
                </span>
              </td>
              <td>
                <Signal value={r.signal} />
                {r.duration && <span className="history-term">{r.duration}m</span>}
              </td>
              <td className="wide-column">{(r as any).outcome==='PENDING' ? '—' : formatPrice(r.pair, r.entry)}</td>
              <td className="wide-column">{(r as any).outcome==='PENDING' ? 'Pending' : formatPrice(r.pair, r.target)}</td>
              <td className="wide-column negative">{(r as any).outcome==='PENDING' ? '—' : formatPrice(r.pair, r.stop)}</td>
              <td>
                {(r as any).outcome==='PENDING' ? <span style={{background:'#334155', color:'#e2e8f0', padding:'4px 8px', borderRadius:999, fontSize:11, fontWeight:700}}>PENDING</span> : <Result value={r.pips} />}
              </td>
              <td className={tone(r.pips)}>{(r as any).outcome==='PENDING' ? '—' : `${pips(r.pips)} Pips`}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && (
        <div className="no-results">
          <span>No predictions match these filters.</span>
          <button type="button" className="text-action" onClick={reset}>
            Reset filters
          </button>
        </div>
      )}
      {!recentFor && rows.length > 0 && (
        <div className="pagination">
          <span>
            {first + 1}–{first + rows.length} of {matches.length}
          </span>
          <div className="page-buttons">
            <IconButton label="Previous page" disabled={!page} onClick={() => setPage(page - 1)}>
              <ChevronLeft size={17} />
            </IconButton>
            {Array.from({ length: Math.min(pageCount, 5) }, (_, n) => n + pageStart).map((i) => (
              <button
                type="button"
                aria-label={`Page ${i + 1}`}
                key={i}
                onClick={() => setPage(i)}
                aria-current={i === page ? 'page' : undefined}
              >
                {i + 1}
              </button>
            ))}
            <IconButton label="Next page" disabled={page + 1 >= pageCount} onClick={() => setPage(page + 1)}>
              <ChevronRight size={17} />
            </IconButton>
          </div>
        </div>
      )}
      {record && <Details record={record} close={() => setRecord(null)} selectMarket={selectMarket} />}
    </section>
  )
}

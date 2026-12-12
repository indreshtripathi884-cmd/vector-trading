import { Check, History, Minus, X } from 'lucide-react'
import { useId, type KeyboardEvent } from 'react'
import { formatPrice, pips, resultOf, type Candle, type Interval, minutes } from './data'
import { useSignal, clockText, useSessionRecords } from './Predictions'
import { type HistoricalCall } from './studies'
import { IconButton, Modal, PairFlags } from './ui'
import type { PlotSize } from './ChartStudies'

function activate(e: KeyboardEvent<SVGGElement>, fn: () => void) {
  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault()
    e.stopPropagation()
    fn()
  }
}

export type Review = Pick<HistoricalCall, 'entry' | 'exit' | 'pips'> & {
  signal: string
  start: string
  end: string
  duration: number
  source: 'timed' | 'replay'
}
function term(duration: number) {
  if (duration >= 1440) return `${duration / 1440}D`
  if (duration >= 60) return `${duration / 60}H`
  return `${duration} min`
}

export function PastCalls({
  calls,
  bars,
  plot,
  open,
  interval,
}: {
  calls: HistoricalCall[]
  bars: Candle[]
  plot: PlotSize
  open: (c: HistoricalCall) => void
  interval: Interval
}) {
  const { H, x, y, compact } = plot
  const w = compact ? 44 : 65,
    h = compact ? 17 : 23,
    r = compact ? 6.5 : 8.8
  const badgeHeight = h + r * 2 + (compact ? 2 : 4)
  return (
    <g className="past-calls">
      {calls.map((call) => {
        const { index, signal, pips: value } = call
        // Keep two legible historical labels when the third would crowd them.
        const center = x(index)
        const head = Math.max(w / 2 + 2, Math.min(plot.W - w / 2 - 2, center))
        if (index === 38 && calls.some((c) => c.index !== index && Math.abs(x(c.index) - head) < w + 8))
          return null
        const buy = signal === 'BUY'
        const labelColor = buy ? '#3ae29a' : '#ff687c'
        const statusColor = value === 0 ? '#cad1e2' : value > 0 ? '#20e28d' : '#ff4b61'
        const near = bars.filter((b) => Math.abs(x(b.index) - head) < w / 2 + 4)
        const upSpace = y(Math.max(...near.map((b) => b.high)))
        const downSpace = H - y(Math.min(...near.map((b) => b.low)))
        const pad = Math.min(compact ? 5 : 14, H * 0.042)
        const needed = badgeHeight + pad + 4
        const below = upSpace < needed ? downSpace > upSpace : downSpace > upSpace + H * 0.23
        const top = below ? H - badgeHeight - pad : pad
        const points = near.filter((bar) => x(bar.index) === center)
        const tip = below
          ? y(Math.min(...points.map((p) => p.low))) + 1
          : y(Math.max(...points.map((p) => p.high))) - 1
        const result = resultOf(value)
        const circleY = top + badgeHeight - r
        const summary = `Past ${signal} · ${result} · ${term(call.duration * minutes[interval])}`
        const show = () => open(call)
        return (
          <g key={index} transform={`translate(${center} 0)`}>
            <path
              d={`M0 ${below ? top : top + badgeHeight}V${tip}`}
              stroke={labelColor}
              strokeWidth="1.1"
              opacity=".7"
              strokeDasharray="3 4"
              pointerEvents="none"
            />
            <circle cx="0" cy={tip} r={compact ? 1.4 : 2.2} fill={labelColor} />
            <g
              className="past-marker"
              transform={`translate(${head - center} 0)`}
              data-signal={signal}
              data-outcome={result}
              role="button"
              aria-label={summary}
              tabIndex={0}
              onKeyDown={(e) => activate(e, show)}
              onClick={(e) => {
                e.stopPropagation()
                show()
              }}
            >
              <title>{summary} · Open prediction</title>
              <rect x={-w / 2 - 1} y={top - 2} width={w + 2} height={badgeHeight + 4} fill="transparent" />
              <rect
                className="past-label"
                x={-w / 2}
                y={top}
                width={w}
                height={h}
                rx={compact ? 4 : 6}
                fill={buy ? '#07271f' : '#2f131e'}
                stroke={labelColor}
                strokeOpacity=".47"
              />
              <g
                transform={`translate(${-w * 0.29} ${top + h / 2}) scale(${compact ? 0.7 : 1} ${buy ? (compact ? 0.7 : 1) : compact ? -0.7 : -1})`}
                fill="none"
                stroke={labelColor}
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M-4 4L4 -4M-3 -4H4V3" />
              </g>
              <text
                className="marker-text"
                x={w * 0.1}
                y={top + h / 2 + 0.4}
                fontWeight="670"
                fill={labelColor}
                fontSize={compact ? 9.5 : 12}
                textAnchor="middle"
                dominantBaseline="central"
              >
                {signal}
              </text>
              <circle
                cx="0"
                cy={circleY}
                r={r}
                fill={value > 0 ? '#09281f' : value < 0 ? '#33151e' : '#121d2a'}
                stroke={statusColor}
                strokeWidth="1.15"
              />
              {value <= 0 ? (
                <text
                  x={0}
                  y={circleY - 0.2}
                  fontSize={compact ? 13.4 : 18}
                  fontWeight="660"
                  fill={statusColor}
                  textAnchor="middle"
                  dominantBaseline="central"
                >
                  {value < 0 ? '×' : '–'}
                </text>
              ) : (
                <path
                  transform={`translate(0 ${circleY}) scale(${compact ? 0.78 : 1})`}
                  stroke={statusColor}
                  strokeWidth="2.3"
                  fill="none"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M-4 0 -1 3 4 -3"
                />
              )}
            </g>
          </g>
        )
      })}
    </g>
  )
}

// A separate relative-time strip makes 1m to 15m equally legible at every
// candle zoom. Both ends stay fixed; only elapsed time advances on the line.
export function PredictionLine({ plot, endX }: { plot: PlotSize; endX: number }) {
  const { ticket: t, explain } = useSignal()
  const id = useId()
  if (!t) return null
  const { x, y, H, compact } = plot
  const startX = x(t.entryIndex),
    entryY = y(t.entry)
  const width = endX - startX
  const nowX = startX + width * t.progress
  const buy = t.signal === 'BUY',
    expired = Boolean(t.outcome)
  const sideColor = buy ? '#24ec9e' : '#ff6175'
  // user wanted BUY green / SELL red line persisting to expiry, WIN/LOSS badge at expiry
  const tone = sideColor
  const flag = sideColor
  const mid = (startX + endX) / 2
  const below = entryY <= H / 2
  const cardH = compact ? 38 : 51
  const cardW = Math.min(compact ? 75 : 112, width - (compact ? 6 : 12))
  const gap = compact ? 15 : 22
  const left = mid - cardW / 2
  const top = below ? Math.min(H - cardH - 3, entryY + gap) : Math.max(compact ? 8 : 11, entryY - gap - cardH)
  const capH = compact ? 12 : 16
  const capW = compact ? 36 : 49
  const label = `${expired ? t.outcome : 'Live'} ${t.signal} · ${t.duration} min`
  const status = expired ? (t.outcome === 'WIN' ? 'WIN ✓' : t.outcome === 'LOSS' ? 'LOSS ×' : t.outcome) : clockText(t.remaining)
  const topRow = cardH * 0.38
  const bottomRow = cardH * 0.765
  const axisY = H + (compact ? 14 : 20)
  return (
    <g
      className={`signal-line${expired ? ' closed' : ''}`}
      role="group"
      aria-label={`${label} prediction window`}
      data-duration={t.duration}
      data-signal={t.signal}
      data-started={t.startedAt}
      data-ends={t.endsAt}
      data-phase={expired ? 'closed' : 'active'}
    >
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="0">
          <stop stopColor={tone} stopOpacity=".035" />
          <stop offset="1" stopColor={tone} stopOpacity=".10" />
        </linearGradient>
      </defs>
      <g pointerEvents="none">
        <rect x={startX} y={0} width={width} height={H} fill={`url(#${id})`} />
        <path d={`M${startX} 0V${H}`} stroke={tone} opacity=".55" strokeDasharray="2 4" />
        <path
          className="expiry-marker"
          d={`M${endX} 0V${H}`}
          stroke={flag}
          strokeOpacity=".88"
          strokeWidth={compact ? 1.2 : 1.6}
          strokeDasharray="4 3"
        />
        <line
          className="line-bed"
          x1={startX}
          x2={endX}
          y1={entryY}
          y2={entryY}
          stroke={tone}
          strokeWidth={compact ? 5 : 7}
          strokeOpacity=".11"
        />
        <line
          className="prediction-track"
          x1={startX}
          x2={endX}
          y1={entryY}
          y2={entryY}
          stroke={tone}
          strokeWidth={compact ? 1.65 : 2.25}
          strokeDasharray={compact ? '4 3' : '6 4'}
          strokeLinecap="round"
          strokeOpacity=".86"
        />
        <line
          className="prediction-progress"
          x1={startX}
          x2={nowX}
          y1={entryY}
          y2={entryY}
          stroke={tone}
          strokeWidth={compact ? 2.8 : 3.6}
          strokeLinecap="round"
        />
        <circle
          className="entry-dot"
          cx={startX}
          cy={entryY}
          r={compact ? 3.6 : 4.9}
          fill="#0b1821"
          stroke={tone}
          strokeWidth="1.8"
        />
        <circle
          className="expiry-dot"
          cx={endX}
          cy={entryY}
          r={compact ? 3.4 : 4.6}
          fill="#1e1137"
          stroke={flag}
          strokeWidth="1.8"
        />
        {!expired && (
          <>
            <circle cx={nowX} cy={entryY} r={compact ? 7.5 : 10} fill={tone} opacity=".18" />
            <circle
              className="progress-dot"
              cx={nowX}
              cy={entryY}
              r={compact ? 3 : 4.25}
              fill={tone}
              stroke="#fff"
              strokeWidth={compact ? 1.15 : 1.6}
            />
          </>
        )}
        <path d={`M${startX - 2.8} ${H - 1}h5.6l-2.8 3.6Z`} fill={tone} />
        <path d={`M${endX - 2.8} ${H - 1}h5.6l-2.8 3.6Z`} fill={flag} />
        <g fontSize={compact ? 10 : 12} fontWeight="580" dominantBaseline="central">
          <text x={startX} y={axisY} textAnchor="middle" fill={tone}>
            Start
          </text>
          <text x={endX + (compact ? 4 : 8)} y={axisY} textAnchor="end" fill={flag}>
            Expiry
          </text>
        </g>
      </g>
      <g
        className="on-chart-call"
        role="button"
        aria-haspopup="dialog"
        aria-label={`${label}. Signal timing details`}
        tabIndex={0}
        onKeyDown={(e) => activate(e, explain)}
        onClick={(e) => {
          e.stopPropagation()
          explain()
        }}
        transform={`translate(${left} ${top})`}
      >
        <title>
          {label} · {status} · Show timing details
        </title>
        <rect
          className="signal-label"
          width={cardW}
          height={cardH}
          fill={expired ? '#161d2a' : buy ? '#09251f' : '#2b121f'}
          stroke={tone}
          strokeOpacity=".52"
          rx={compact ? 5 : 8}
        />
        <g dominantBaseline="central" textAnchor="middle">
          <text
            x={cardW * 0.31}
            y={topRow}
            fontSize={compact ? 10.7 : 14.6}
            fontWeight={760}
            fill={sideColor}
          >
            {t.signal}
          </text>
          <circle cx={cardW * 0.568} cy={topRow} r={compact ? 1 : 1.4} fill="#8b9ab1" />
          <text x={cardW * 0.77} y={topRow} fontSize={compact ? 9.8 : 13} fontWeight="570" fill="#e0e4f1">
            {t.duration}m
          </text>
          <text
            className="line-countdown"
            x={cardW / 2}
            y={bottomRow}
            fontSize={compact ? 11.4 : 15.5}
            fontWeight={640}
            fill={expired ? tone : '#f2f5ff'}
            style={{ fontVariantNumeric: 'tabular-nums' }}
          >
            {status}
          </text>
        </g>
        <rect
          x={(cardW - capW) / 2}
          y={-capH / 2}
          width={capW}
          height={capH}
          rx={capH / 2}
          fill={expired ? '#536173' : '#8052eb'}
        />
        {!expired && <circle cx={cardW / 2 - capW * 0.3} cy="0" r={compact ? 1.7 : 2.25} fill="white" />}
        <text
          x={cardW / 2 + (expired ? 0 : capW * 0.09)}
          y=".4"
          textAnchor="middle"
          dominantBaseline="central"
          fontWeight={720}
          fontSize={compact ? 7.6 : 9.8}
          letterSpacing=".4"
          fill="white"
        >
          {expired ? 'PAST' : 'LIVE'}
        </text>
      </g>
    </g>
  )
}

// The time axis does not progress. Put the last real timer result in the free
// axis corner instead of plotting it at a false candle in the saved series.
export function LastClose({
  pair,
  plot,
  open,
}: {
  pair: string
  plot: PlotSize
  open: (call: Review) => void
}) {
  const row = useSessionRecords().find((r) => r.pair === pair)
  if (!row) return null
  const { W, H, compact } = plot
  const { entry, exit, duration, pips, signal, finishedAt } = row
  const clock = (ms: number) => new Date(ms).toLocaleTimeString('en-GB', { hour12: false })
  const show = () =>
    open({
      signal,
      entry,
      exit,
      pips,
      duration,
      source: 'timed',
      start: clock(finishedAt - duration * 60000),
      end: clock(finishedAt),
    })
  const width = compact ? 56 : 78,
    height = compact ? 21 : 29
  const summary = `Last ${duration}m ${signal} · ${resultOf(pips)}`
  const status = pips > 0 ? 'var(--green)' : pips < 0 ? 'var(--red)' : '#afbad0'
  return (
    <g
      transform={`translate(${W + (compact ? 3 : 5)} ${H + 2})`}
      className="last-close"
      role="button"
      tabIndex={0}
      aria-label={summary}
      onClick={(e) => {
        e.stopPropagation()
        show()
      }}
      onKeyDown={(e) => activate(e, show)}
    >
      <title>{summary} · Open prediction</title>
      <rect width={width} height={height} rx={compact ? 4 : 6} fill="#131b29" stroke="#2b3649" />
      <History x={compact ? 4 : 7} y={compact ? 6 : 8} size={compact ? 10 : 13} color="#abb6ce" />
      <g textAnchor="middle" dominantBaseline="central" fontWeight="630" fontSize={compact ? 8.5 : 11}>
        <text x={width * 0.625} y={height * 0.3} fill={signal === 'BUY' ? 'var(--green)' : 'var(--red)'}>
          {duration}m {signal}
        </text>
        <text x={width * 0.625} y={height * 0.74} fill={status}>
          {pips > 0 ? '✓ ' : pips < 0 ? '× ' : ''}
          {resultOf(pips)}
        </text>
      </g>
    </g>
  )
}

export function CallDetails({ call, pair, close }: { call: Review; pair: string; close: () => void }) {
  const { entry, exit, signal, start, end, duration } = call
  const tone = call.pips > 0 ? 'positive' : call.pips < 0 ? 'negative' : 'neutral'
  const motion = exit > entry ? 'BUY' : exit < entry ? 'SELL' : 'FLAT'
  return (
    <Modal className="details-modal" name="Past prediction" close={close}>
      <div className="details-content call-details">
        <div className="modal-heading">
          <h2>Past prediction</h2>
          <IconButton label="Close prediction" onClick={close}>
            <X />
          </IconButton>
        </div>
        <div className="details-pair">
          <PairFlags pair={pair} />
          <strong>{pair} (OTC)</strong>
          <span className={`result ${tone}`}>{resultOf(call.pips)}</span>
        </div>
        <dl>
          <div>
            <dt>Original prediction</dt>
            <dd className={signal === 'BUY' ? 'positive' : 'negative'}>{signal}</dd>
          </div>
          <div>
            <dt>Duration</dt>
            <dd>{term(duration)}</dd>
          </div>
          <div>
            <dt>Entry · {start}</dt>
            <dd>{formatPrice(pair, entry)}</dd>
          </div>
          <div>
            <dt>Expiry · {end}</dt>
            <dd>{formatPrice(pair, exit)}</dd>
          </div>
          <div>
            <dt>Price direction</dt>
            <dd className={motion === 'BUY' ? 'positive' : motion === 'SELL' ? 'negative' : 'neutral'}>
              {motion}
            </dd>
          </div>
          <div>
            <dt>Result</dt>
            <dd className={tone}>{pips(call.pips)} Pips</dd>
          </div>
        </dl>
        <p className="call-foot">
          {call.pips > 0 ? (
            <Check className="positive" size={19} />
          ) : call.pips < 0 ? (
            <X className="negative" size={19} />
          ) : (
            <Minus className="neutral" size={19} />
          )}
          {call.source === 'replay'
            ? 'Checked against saved candles. Chart times are UTC.'
            : call.pips === 0
              ? 'Price unchanged at expiry. Times are local.'
              : 'Checked at expiry. Times are local to this device.'}
        </p>
      </div>
    </Modal>
  )
}

import { AiDraw, DrawingLayer, StudyOverlay, type Drawings, type StudyControlProps } from './ChartStudies'
import { chartHistory, initialStudy, readChart, type StudyControls, type HistoricalCall } from './studies'
import { CallDetails, LastClose, PredictionLine, PastCalls, type Review } from './PredictionMarkers'
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ChartNavigator, useChartNavigation } from './ChartNavigator'
import type { Dispatch, KeyboardEvent, SetStateAction } from 'react'
import {
  CandlestickChart,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  LineChart,
  Maximize,
  Minimize,
  SlidersHorizontal,
} from 'lucide-react'
import {
  formatPrice,
  fullName,
  getBars,
  intervals,
  minutes,
  type Interval,
  type Market,
} from './data'
import { IconButton, Modal, PairFlags, SaveStar, type Watch } from './ui'
import { LIVE_MODE } from './live/api'
import { useLiveCandles } from './live/useLiveCandles'
import { AiDrawOverlay } from './live/AiChartAnalyst'
import { PastCandleInspector } from './live/PastCandleInspector'

type ChartOptions = {
  interval: Interval
  type: 'Candles' | 'Line' | 'Area'
  grid: boolean
  markers: boolean
  price: boolean
  live: boolean
  study: StudyControls
}
export const initialChart: ChartOptions = {
  interval: '1m',
  type: 'Candles',
  grid: true,
  markers: true,
  price: true,
  live: true,
  study: initialStudy,
}
export type ChartProps = {
  market: Market
  openAssets: () => void
  watch: Watch
  drawings: Drawings
  options: ChartOptions
  setOptions: Dispatch<SetStateAction<ChartOptions>>
}
const chartTypes = { Candles: CandlestickChart, Line: LineChart, Area: ChartNoAxesCombined }
const visibility = {
  grid: 'Grid lines',
  live: 'Signal line',
  markers: 'Past predictions',
  price: 'Price line',
} as const

function ChartTools({
  options,
  setOptions,
  controls,
}: Pick<ChartProps, 'options' | 'setOptions'> & { controls: StudyControlProps }) {
  const [menu, setMenu] = useState<'type' | 'settings' | null>(null)
  const tools = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!menu) return
    const outside = (event: Event) => {
      if (!tools.current?.contains(event.target as Node)) setMenu(null)
    }
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        setMenu(null)
      }
    }
    document.addEventListener('pointerdown', outside)
    document.addEventListener('focusin', outside)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('focusin', outside)
      document.removeEventListener('keydown', onKey)
    }
  }, [menu])
  const TypeIcon = chartTypes[options.type]
  return (
    <div className={`chart-bar${controls.drawings.tool ? ' drawing-active' : ''}`}>
      <div className="intervals" role="group" aria-label="Chart candle interval">
        {intervals.map((interval) => (
          <button
            type="button"
            key={interval}
            title={`${interval} candles · Changes the chart view only`}
            aria-pressed={options.interval === interval}
            onClick={() => setOptions((o) => ({ ...o, interval }))}
          >
            {interval}
          </button>
        ))}
      </div>
      <div
        className="chart-tools"
        ref={tools}
        onClickCapture={(e) => {
          if ((e.target as HTMLElement).closest('.ai-draw')) setMenu(null)
        }}
      >
        <AiDraw controls={controls} />
        <button
          className="chart-type"
          type="button"
          aria-label={`Chart type: ${options.type}`}
          aria-expanded={menu === 'type'}
          onClick={() => setMenu(menu === 'type' ? null : 'type')}
        >
          <TypeIcon size={18} />
          <span>{options.type}</span> <ChevronDown size={14} />
        </button>
        <IconButton
          label="Chart settings"
          aria-expanded={menu === 'settings'}
          onClick={() => setMenu(menu === 'settings' ? null : 'settings')}
        >
          <SlidersHorizontal size={18} />
        </IconButton>
        {menu === 'type' && (
          <div className="popover type-popover" role="group" aria-label="Choose chart type">
            {(Object.keys(chartTypes) as ChartOptions['type'][]).map((type) => {
              const Icon = chartTypes[type]
              return (
                <button
                  type="button"
                  key={type}
                  aria-pressed={type === options.type}
                  onClick={() => {
                    setOptions((o) => ({ ...o, type }))
                    setMenu(null)
                  }}
                >
                  <Icon size={17} /> {type}
                  {type === options.type && <Check size={16} />}
                </button>
              )
            })}
          </div>
        )}
        {menu === 'settings' && (
          <div className="popover settings-popover" role="group" aria-label="Chart settings">
            {(Object.keys(visibility) as (keyof typeof visibility)[]).map((key) => (
              <button
                type="button"
                key={key}
                role="switch"
                aria-checked={options[key]}
                onClick={() => setOptions((o) => ({ ...o, [key]: !o[key] }))}
              >
                {visibility[key]}
                <i className="switch" />
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// All labels are relative to the same saved quote, independent of the device's time zone.
const snapshot = Date.UTC(2026, 11, 12, 9, 48)
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
function timeAt(interval: Interval, index: number, precise = false, expanded = false) {
  const step = minutes[interval] * 60000
  const date = new Date((Math.floor(snapshot / step) + index - 85) * step)
  const clock = `${String(date.getUTCHours()).padStart(2, '0')}:${String(date.getUTCMinutes()).padStart(2, '0')}`
  const secClock = `${clock}:${String(date.getUTCSeconds()).padStart(2,'0')}`
  const day = `${date.getUTCDate()} ${months[date.getUTCMonth()]}`
  if (interval === '5s') return precise ? `${day} · ${secClock}` : (expanded ? secClock : clock)
  if (precise && interval !== '1D') return `${day} · ${clock}`
  if (expanded && (interval === '1H' || interval === '4H'))
    return `${date.getUTCDate()} · ${clock.slice(0, 2)}h`
  return minutes[interval] >= 60 ? day : clock
}
function timeFromCandle(candle: any, precise = false) {
  if (!candle?.time) return '—'
  const d = new Date(candle.time)
  const clock = `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`
  const secClock = `${clock}:${String(d.getUTCSeconds()).padStart(2,'0')}`
  const day = `${d.getUTCDate()} ${months[d.getUTCMonth()]}`
  // show seconds when interval is 5s or zoomed in dense
  const showSec = (candle.interval === '5s') || precise
  return showSec ? `${day} · ${secClock}` : (precise ? `${day} · ${clock}` : clock)
}

function valueTicks(min: number, max: number) {
  const rawStep = (max - min) / 5
  const base = 10 ** Math.floor(Math.log10(rawStep))
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].map((f) => f * base).find((i) => i >= rawStep) || base * 10
  const ticks = []
  for (let level = Math.ceil(min / step) * step; level <= max; level += step) ticks.push(Math.round(level))
  return ticks
}

function SnapshotPlot({
  market: m,
  options,
  controls,
  raw,
  expanded,
  liveAnalysis,
}: Pick<ChartProps, 'market' | 'options'> & {
  expanded: boolean
  controls: StudyControlProps
  raw: any
  liveAnalysis?: any
}) {
  const { study, drawings } = controls
  const [record, setRecord] = useState<Review | null>(null)
  const [selectedCandle, setSelectedCandle] = useState<any | null>(null)
  const calls = useMemo(() => chartHistory(raw), [raw])
  const plot = useRef<HTMLDivElement>(null)
  const [size, resize] = useState({ width: 0, height: 0 })
  const [cursor, setCursor] = useState<number | null>(null)
  const clearCursor = useCallback(() => setCursor(null), [])
  const nav = useChartNavigation({ plot, total: raw.length, expanded, drawing: !!drawings.tool, clearCursor })
  const { view, latest } = nav
  const { first, count } = view
  const last = first + count - 1
  const id = useId()
  useLayoutEffect(() => {
    const el = plot.current!
    const measure = () => {
      const w = el.clientWidth
      const h = el.clientHeight
      if (w > 10 && h > 10) resize({ width: w, height: h })
      else if (w > 0) resize({ width: w, height: Math.max(h, 280) })
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    // retry after layout settles (fixes 0px on initial load)
    const t1 = setTimeout(measure, 50)
    const t2 = setTimeout(measure, 300)
    const onWin = () => measure()
    window.addEventListener('resize', onWin)
    return () => {
      observer.disconnect()
      clearTimeout(t1)
      clearTimeout(t2)
      window.removeEventListener('resize', onWin)
    }
  }, [raw.length, expanded])
  const { width, height } = size
  const { interval, type, markers, grid } = options
  // Do not relabel an older candle as the live entry when navigating history.
  const live = options.live && latest
  const price = options.price && latest
  const compact = width < 530 || height < 225
  const compressed = !expanded && width < 514
  const isLive = !!(LIVE_MODE && raw[0]?.time)
  const visible = useMemo(() => raw.slice(first, last + 1), [raw, first, last])
  const bars = useMemo(
    () => {
      if (isLive) return visible
      return compressed ? getBars(m, interval, true) : visible
    },
    [m, interval, compressed, visible, isLive],
  )
  const fmt = (value: number) => formatPrice(m.pair, value)
  const leftPad = compact ? 8 : 14
  const rightPad = compact ? 60 : 84
  const W = Math.max(100, width - leftPad - rightPad)
  const H = Math.max(70, height - (compact ? 23 : 32))
  const finishX = W - (compact ? 6 : 12)
  const stripWidth = live ? Math.min( W * 0.18, Math.max(compact ? 42 : 56, Math.min(compact ? 74 : 96, W * 0.14))) : 0
  const lastX = live ? finishX - stripWidth : W - (compact ? 10 : 18)
  const unit = (lastX - leftPad) / (bars.length - 0.5)
  // NEON OTC redesign: bold Binomo/Binolla style — wider body + gradient + glow
  const body = Math.max(2.2, Math.min(unit * 0.62, expanded ? (compact ? 13 : 18) : 10.5))
  const high = Math.max(...bars.map((bar: any) => bar.high)),
    low = Math.min(...bars.map((bar: any) => bar.low))
  const rawPad = (high - low) * 0.12
  // freeze Y domain for live — prevents vertical khisak/jitter on every tick (was recalculating min/max each 100ms)
  const domainRef = useRef<{min:number, max:number}|null>(null)
  const rawMin = low - rawPad, rawMax = high + rawPad
  if (!domainRef.current) domainRef.current = {min: rawMin, max: rawMax}
  else {
    // only expand, never contract quickly; contract lerp 2% per frame to avoid shake
    const cur = domainRef.current
    const nextMin = rawMin < cur.min ? rawMin : cur.min * 0.98 + rawMin * 0.02
    const nextMax = rawMax > cur.max ? rawMax : cur.max * 0.98 + rawMax * 0.02
    domainRef.current = {min: nextMin, max: nextMax}
  }
  const pad = rawPad
  const original = m.pair === 'EUR/USD' && interval === '1m' && count === raw.length
  const x = (i: number) => (i + 0.5) * unit + leftPad
  const pointX = (index: number) => x(compressed ? Math.floor(index / 2) : index - first)
  const min = original ? 108325 : (isLive ? domainRef.current!.min : low - pad)
  const max = original ? 108566 : (isLive ? domainRef.current!.max : high + pad)
  const y = (v: number) => ((max - v) / (max - min)) * H
  // Drawing points use fractional candle indices and prices, not screen pixels.
  const step = compressed ? 2 : 1
  const projectX = (index: number) => x((index - bars[0].index) / step)
  const dataPoint = (px: number, py: number): [number, number] => [
    bars[0].index + ((px - x(0)) * step) / unit,
    max - (py / H) * (max - min),
  ]
  const metrics = { W, H, x: pointX, y, compact, projectX, dataPoint }
  const open = (record: Review) => {
    setCursor(null)
    setRecord(record)
  }
  const openReplay = (c: HistoricalCall) =>
    open({
      ...c,
      source: 'replay',
      start: isLive && bars[c.index - first] ? timeFromCandle(bars[c.index - first], true) : timeAt(interval, c.index, true),
      end: isLive && bars[c.index - first] ? timeFromCandle(bars[c.index - first], true) : timeAt(interval, c.index + c.duration, true),
      duration: c.duration * minutes[interval],
    })
  const lastClose = bars[bars.length - 1]?.close ?? m.price
  const prevClose = bars.length > 1 ? bars[bars.length - 2].close : m.price - m.change
  const priceY = Math.max(compact ? 11 : 14, Math.min(H - 9, y(lastClose)))
  const priceColor = lastClose >= prevClose ? 'var(--green)' : 'var(--red)'
  // time labels: adapt to zoom like video — dense when zoomed in (5s -> show seconds)
  const tickCount = Math.min(8, Math.max(2, Math.floor(lastX / (compact ? (interval==='5s'? 42:55) : (interval==='5s'?64:84)))))
  const tickIndices = expanded
    ? Array.from({ length: tickCount }, (_, i) => first + Math.floor(((i + 0.5) * count) / tickCount))
    : interval === '5s'
      ? (lastX < 240 ? [10, 30, 50] : [5, 18, 31, 44, 57, 70])
      : lastX < 210
      ? [10, 34, 58]
      : interval === '1H' || lastX < 275
        ? [6, 30, 54, 78]
        : [7, 22, 37, 52, 67, 82]
  const line = bars.map((b: any, i: number) => `${i ? 'L' : 'M'}${x(i)} ${y(b.close)}`).join(' ')
  const current = cursor === null ? null : bars[cursor]
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (nav.onKey(e)) return
    if (drawings.tool) {
      if (e.key === 'Escape') {
        e.preventDefault()
        drawings.select(null)
      }
      return
    }
    if (e.key === 'Escape' && current) {
      e.preventDefault()
      e.stopPropagation()
      setCursor(null)
    }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault()
      setCursor(
        Math.max(0, Math.min(bars.length - 1, (cursor ?? bars.length) + (e.key === 'ArrowLeft' ? -1 : 1))),
      )
    }
  }
  return (
    <>
      <div
        className={`plot${drawings.tool ? ' drawing-cursor' : ''} chart-explorer`}
        ref={plot}
        data-first={first}
        data-last={last}
        data-count={count}
        data-range={latest ? 'latest' : 'history'}
        role="group"
        tabIndex={0}
        onKeyDown={onKey}
        onBlur={() => setCursor(null)}
        aria-label={`${m.pair} ${interval} ${type.toLowerCase()} chart. Paused at ${fmt(m.price)}. Select a point or use the arrow keys to inspect prices.${expanded ? ' Swipe left for older bars. Pinch, scroll or use plus and minus to zoom.' : ''}`}
      >
        {width > 0 && (
          <svg
            width={width}
            height={height}
            className="price-chart"
            {...nav.gestures}
            role="group"
            aria-label="Chart and prediction markers"
            onClick={(event) => {
              if (drawings.tool) return
              const left = event.currentTarget.getBoundingClientRect().left
              const offset = event.clientX - left
              const newIndex = Math.min(bars.length - 1, Math.max(0, Math.round((offset - x(0)) / unit)))
              setCursor((previous) =>
                previous === newIndex || offset > lastX + Math.max(unit / 2, 5) ? null : newIndex,
              )
            }}
          >
            <defs>
              <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
                <stop stopColor={priceColor} stopOpacity=".27" />
                <stop offset="1" stopColor={priceColor} stopOpacity="0" />
              </linearGradient>
              {/* NEON OTC candle gradients — A to Z redesign */}
              <linearGradient id={`${id}-bull`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#1affb8" stopOpacity="1" />
                <stop offset="55%" stopColor="#0ecb81" stopOpacity="1" />
                <stop offset="100%" stopColor="#0aa66d" stopOpacity="1" />
              </linearGradient>
              <linearGradient id={`${id}-bear`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#ff7a82" stopOpacity="1" />
                <stop offset="55%" stopColor="#ff4757" stopOpacity="1" />
                <stop offset="100%" stopColor="#d93643" stopOpacity="1" />
              </linearGradient>
              <filter id={`${id}-glow-bull`} x="-50%" y="-50%" width="200%" height="200%">
                <feDropShadow dx="0" dy="0" stdDeviation="1.6" floodColor="#0ecb81" floodOpacity="0.28" />
              </filter>
              <filter id={`${id}-glow-bear`} x="-50%" y="-50%" width="200%" height="200%">
                <feDropShadow dx="0" dy="0" stdDeviation="1.6" floodColor="#ff4757" floodOpacity="0.32" />
              </filter>
            </defs>
            <g className="axes" fontSize={compact ? 10 : 12}>
              {isLive
                ? bars.filter((_: any, i: number) => i % Math.max(1, Math.ceil(bars.length / 6)) === 0).map((b: any) => {
                    const axisX = x(bars.indexOf(b))
                    if (live && lastX - axisX < (compact ? 33 : 48)) return null
                    return (
                      <g key={b.index}>
                        {grid && <path d={`M${axisX} 0V${H}`} />}
                        <text x={axisX} y={height - (compact ? 5 : 8)} textAnchor="middle">
                          {timeFromCandle(b)}
                        </text>
                      </g>
                    )
                  })
                : tickIndices.map((index) => {
                    const axisX = compressed ? x((index - 0.5) / 2) : pointX(index)
                    if (live && lastX - axisX < (compact ? 33 : 48)) return null
                    return (
                      <g key={index}>
                        {grid && <path d={`M${axisX} 0V${H}`} />}
                        <text x={axisX} y={height - (compact ? 5 : 8)} textAnchor="middle">
                          {timeAt(interval, index, false, expanded)}
                        </text>
                      </g>
                    )
                  })}
              {valueTicks(min, max).map((level) => {
                const tickY = y(level)
                const dist = tickY - priceY
                const labelY = price && compact && Math.abs(dist) < 18 ? priceY + Math.sign(dist) * 18 : tickY
                const labelFits =
                  (!price || Math.abs(dist) > (compact ? 12 : 19)) && labelY > 3 && labelY < H - 4
                return (
                  <g key={level}>
                    {grid && <path d={`M0 ${tickY}H${W}`} />}
                    {labelFits && (
                      <text
                        dominantBaseline="central"
                        x={W + (width - W) / 2 + 3}
                        y={labelY}
                        textAnchor="middle"
                      >
                        {fmt(level)}
                      </text>
                    )}
                  </g>
                )
              })}
              <path d={`M0 ${H}H${W}V0`} />
            </g>
            {price && (
              <path
                d={`M0 ${priceY}H${live ? lastX : W + 8}`}
                stroke={priceColor}
                strokeOpacity=".69"
                strokeWidth="1.1"
                strokeDasharray="4 4"
              />
            )}
            <StudyOverlay study={study} plot={{ ...metrics, W: live ? lastX + 4 : W }} />
            {type === 'Candles' ? (
              <g className="candle-layer neon-candle-layer" style={{ willChange: 'transform' } as any}>
              {bars.map((bar: any, i: number) => {
                const bullish = bar.close >= bar.open
                const isLiveCandle = i === bars.length - 1 && isLive && latest
                const color = bullish ? 'var(--up-bar)' : 'var(--down-bar)'
                const grad = bullish ? `url(#${id}-bull)` : `url(#${id}-bear)`
                const glow = bullish ? `url(#${id}-glow-bull)` : `url(#${id}-glow-bear)`
                const strokeBorder = bullish ? '#0a7a54' : '#a82a32'
                const bodyH = Math.abs(y(bar.close) - y(bar.open))
                const isDoji = bodyH < 1.4
                const bodyY = Math.min(y(bar.open), y(bar.close))
                const cx = x(i)
                const wickTop = y(bar.high)
                const wickBot = y(bar.low)
                return (
                  <g key={bar.index} data-candle={bar.index} data-dir={bullish ? 'up' : 'down'} style={isLiveCandle ? { filter: `${glow} brightness(1.08)` } as any : { filter: glow } as any}>
                    {/* wick — round cap, neon OTC style */}
                    <path
                      d={`M${cx} ${wickTop}V${wickBot}`}
                      stroke={color}
                      strokeWidth={compact ? 1.05 : 1.25}
                      strokeLinecap="round"
                      strokeOpacity={bullish ? 0.95 : 0.98}
                      shapeRendering="geometricPrecision"
                    />
                    {isDoji ? (
                      /* doji — horizontal cross, Binomo style */
                      <g>
                        <path d={`M${cx - body/2} ${bodyY}H${cx + body/2}`} stroke={color} strokeWidth={1.15} strokeLinecap="round" />
                        <circle cx={cx} cy={bodyY} r={1.1} fill={color} stroke="rgba(0,0,0,0.35)" strokeWidth={0.4} />
                      </g>
                    ) : (
                      /* body — gradient + border + outer glow */
                      <g>
                        <rect
                          x={cx - body / 2}
                          y={bodyY}
                          width={body}
                          height={Math.max(1.9, bodyH)}
                          rx={compact ? 0.9 : 1.4}
                          ry={compact ? 0.9 : 1.4}
                          fill={grad}
                          stroke={strokeBorder}
                          strokeWidth={0.7}
                          shapeRendering="geometricPrecision"
                        />
                        {/* inner highlight — top 40% lighter */}
                        <rect
                          x={cx - body / 2 + 0.7}
                          y={bodyY + 0.6}
                          width={Math.max(0.8, body - 1.4)}
                          height={Math.max(0.6, Math.min(3.2, bodyH * 0.42))}
                          rx={0.7}
                          fill={bullish ? 'rgba(255,255,255,0.18)' : 'rgba(255,255,255,0.14)'}
                          opacity={0.9}
                          pointerEvents="none"
                        />
                      </g>
                    )}
                  </g>
                )
              })}
              </g>
            ) : (
              <g>
                {type === 'Area' && <path d={`${line}V${H}H${x(0)}Z`} fill={`url(#${id})`} />}
                <path
                  d={line}
                  fill="none"
                  stroke={priceColor}
                  strokeWidth={compact ? 1.7 : 2.1}
                  strokeLinejoin="round"
                />
                <circle
                  cx={x(bars.length - 1)}
                  cy={y(bars[bars.length - 1].close)}
                  r="3.5"
                  fill={priceColor}
                />
              </g>
            )}
            <DrawingLayer drawings={drawings} plot={metrics} />
            {markers && (
              <PastCalls
                plot={{ ...metrics, W: live ? lastX - 2 : W }}
                bars={visible}
                calls={calls.filter((c) => c.index >= first && c.index <= last)}
                interval={interval}
                open={openReplay}
              />
            )}
            {markers && latest && <LastClose pair={m.pair} plot={metrics} open={open} />}
            {live && <PredictionLine plot={metrics} endX={finishX} />}
            {price && (
              <g>
                <rect
                  x={W + (compact ? 3 : 5)}
                  y={priceY - (compact ? 10.5 : 13)}
                  width={width - W - (compact ? 3 : 5)}
                  height={compact ? 21 : 26}
                  rx={compact ? 4 : 5}
                  fill={lastClose >= prevClose ? '#06ae6c' : '#df354c'}
                />
                <text
                  className="price-label"
                  x={W + (width - W) / 2 + (compact ? 1.5 : 2.5)}
                  y={priceY + 0.5}
                  textAnchor="middle"
                  dominantBaseline="central"
                  fill="#fff"
                  fontWeight="620"
                  fontSize={compact ? 11 : 13}
                >
                  {fmt(lastClose)}
                </text>
              </g>
            )}
            {current && !drawings.tool && cursor !== null && (
              <g pointerEvents="none">
                <path
                  d={`M${x(cursor)} 0V${H}M0 ${y(current.close)}H${W}`}
                  stroke="#c6cfe1"
                  opacity=".75"
                  strokeDasharray="3 4"
                />
                <circle cx={x(cursor)} cy={y(current.close)} r={4} fill="#a987ff" stroke="white" />
              </g>
            )}
            {isLive && (
              <g pointerEvents="none">
                {/* NEON OTC live pulse — bold outer ring + core, matches bullish/bearish candle color */}
                <circle cx={x(bars.length-1)} cy={y(bars[bars.length-1].close)} r={9} fill={bars[bars.length-1].close >= bars[bars.length-1].open ? '#0ecb81' : '#ff4757'} opacity={0.14}>
                  <animate attributeName="r" values="7;13;7" dur="1.2s" repeatCount="indefinite" />
                  <animate attributeName="opacity" values="0.18;0;0.18" dur="1.2s" repeatCount="indefinite" />
                </circle>
                <circle cx={x(bars.length-1)} cy={y(bars[bars.length-1].close)} r={5.2} fill={bars[bars.length-1].close >= bars[bars.length-1].open ? '#0ecb81' : '#ff4757'} stroke="white" strokeWidth={1.2} opacity={0.98} />
                <circle cx={x(bars.length-1)} cy={y(bars[bars.length-1].close)} r={1.9} fill="white" opacity={0.95} />
              </g>
            )}
          </svg>
        )}
        {isLive && liveAnalysis && (
          <div style={{ position:'absolute', left:0, top:0, width:W, height:H, pointerEvents:'none', zIndex:2, opacity:0.18 }}>
            <AiDrawOverlay raw={bars} analysis={liveAnalysis} plot={{ W, H, x, y, compact }} pair={m.pair} variant="overlay" />
          </div>
        )}
        {record && <CallDetails call={record} pair={m.pair} close={() => setRecord(null)} />}
        {current && !drawings.tool && (
          <div className={`ohlc ${cursor! < bars.length / 2 ? 'to-right' : ''}`} aria-live="polite">
            <strong>{isLive ? timeFromCandle(current, true) : timeAt(interval, current.index, true)}</strong>
            {(['open', 'high', 'low', 'close'] as const).map((key) => (
              <div key={key}>
                {key}
                <span>{fmt(current[key])}</span>
              </div>
            ))}
            <button type="button" onClick={()=> setSelectedCandle(current)} style={{ marginTop:6, background:'#1a2740', color:'#cfe0ff', border:'1px solid rgba(255,255,255,0.12)', padding:'4px 8px', borderRadius:6, fontSize:11 }}>Inspect past candle →</button>
          </div>
        )}
      </div>
      {selectedCandle && (
        <div style={{ margin:'10px 12px 0', paddingTop:8, borderTop:'1px solid rgba(255,255,255,0.06)' }}>
          <PastCandleInspector candle={selectedCandle} pair={m.pair} allCandles={bars} />
        </div>
      )}
      <div style={{ margin:'10px 12px 0', paddingBottom:6 }}>
        <AiDrawOverlay raw={bars} analysis={liveAnalysis || { rsi: 54, sentiment: 'NEUTRAL', volatility_regime: 'NORMAL', price: bars[bars.length-1]?.close ? bars[bars.length-1].close/100000 : m.price/100000, source: 'OTC-sim' }} plot={{ W, H, x, y, compact }} pair={m.pair} variant="card" />
      </div>
      <ChartNavigator bars={raw} nav={nav} drawing={!!drawings.tool} />
    </>
  )
}

function ChartCard({
  market: m,
  openAssets,
  watch,
  options,
  setOptions,
  drawings,
  expanded,
  toggleExpand,
}: ChartProps & { expanded: boolean; toggleExpand: () => void }) {
  const liveCandles = useLiveCandles(m.pair, options.interval, LIVE_MODE)
  const mockRaw = useMemo(() => getBars(m, options.interval, false), [m, options.interval])
  // When LIVE_MODE and live candles available, use real data; otherwise mock
  const rawBase = LIVE_MODE && liveCandles.candles.length ? liveCandles.candles : mockRaw
  const liveInfo = LIVE_MODE ? liveCandles : null
  // Binomo-style: candles shift (khisakna) every 1-2 sec, not just jiggle in place. EUR/USD stays frozen when OFF.
  const isOffChart = m.pair === 'EUR/USD'
  const intervalMsMap: Record<string, number> = { '5s': 5000, '1m': 60000, '5m': 300000, '15m': 900000, '1H': 3600000, '4H': 14400000, '1D': 86400000 }
  const intervalMsForDisplay = (options.interval && intervalMsMap[options.interval]) ?? intervalMsMap['1m']
  const [display, setDisplay] = useState<any[] | null>(null)
  const initializedRef = useRef<string>('')
  // init ONLY on market/interval change — NOT on rawBase.length (was causing 2-15s khisak from live poll)
  useEffect(() => {
    const key = `${m.pair}|${options.interval}|${intervalMsForDisplay}`
    if (initializedRef.current === key && display) return
    initializedRef.current = key
    const slice = (rawBase as any[]).slice(-90)
    const ms = intervalMsForDisplay
    const base = slice.map((c: any, idx: number) => ({
      ...c,
      time: c.time ?? Date.now() - (slice.length - 1 - idx) * ms,
      index: c.index ?? idx,
    }))
    base.forEach((c:any,i:number)=> c.index = i)
    setDisplay(base)
  }, [m.pair, options.interval, intervalMsForDisplay])
  // live backend price takes precedence as source of truth for next tick
  const livePriceRef = useRef<number | null>(null)
  useEffect(() => {
    if (liveInfo?.livePrice != null) livePriceRef.current = liveInfo.livePrice
    else if (liveInfo?.candles.length) livePriceRef.current = (liveInfo.candles.at(-1) as any)?.close ?? null
  }, [liveInfo?.livePrice, liveInfo?.candles])
  // momentum for smooth walk — avoids hang-like jitter
  const driftRef = useRef(0)
  useEffect(() => {
    if (isOffChart && liveInfo?.stale) return
    // FIX khisak: real interval pe hi naya candle, beech me sirf last candle 100ms jiggle (vertical wick)
    const intervalMs = intervalMsMap[options.interval] ?? 60000
    let elapsed = 0
    const id = setInterval(() => {
      elapsed += 100
      // har 100ms me forming candle ka price tick
      setDisplay((prev) => {
        if (!prev || !prev.length) return prev
        const last = prev[prev.length - 1]
        const anchor = livePriceRef.current ?? last.close
        // bahut smooth — 1 pip se kam hilna
        const rnd = (Math.random() - 0.5) * 0.8
        driftRef.current = driftRef.current * 0.92 + rnd * 0.08
        const nextClose = Math.round(anchor + driftRef.current)
        if (nextClose === last.close) return prev
        const isUp = nextClose >= last.open
        const newHigh = isUp ? Math.max(last.high, nextClose) : last.high
        const newLow = !isUp ? Math.min(last.low, nextClose) : last.low
        return [...prev.slice(0, -1), { ...last, close: nextClose, high: newHigh, low: newLow }]
      })
      // interval pura hote hi naya candle — ZERO horizontal khisak: same X pe naya candle, purane candles bilkul fixed (video jaisa no-slide)
      if (elapsed >= intervalMs) {
        elapsed = 0
        setDisplay((prev) => {
          if (!prev || !prev.length) return prev
          const last = prev[prev.length - 1]
          const anchor = livePriceRef.current ?? last.close
          const nextClose = Math.round(anchor + (Math.random()-0.5)*0.6)
          // purane candles ko hilana band — sirf last slot ko naye candle se replace, slice(1) nahi
          const nextBar = {
            open: last.close,
            close: nextClose,
            high: Math.max(last.close, nextClose),
            low: Math.min(last.close, nextClose),
            time: Date.now(),
            index: last.index + 1,
          }
          return [...prev.slice(0, -1), nextBar]
        })
      }
    }, 100)
    return () => clearInterval(id)
  }, [m.pair, isOffChart, liveInfo?.stale, options.interval])
  const raw = isOffChart ? rawBase : (display ?? rawBase)
  const study = useMemo(() => readChart(raw, options.study), [raw, options.study])
  const controls: StudyControlProps = {
    m,
    interval: options.interval,
    settings: options.study,
    study,
    drawings,
    setStudy: (study) => setOptions((o) => ({ ...o, study })),
  }
  // price sync fix: always use live last close for header if available
  const headerPrice = (display?.at(-1)?.close ?? liveInfo?.livePrice ?? (raw as any)?.at?.(-1)?.close ?? m.price)
  const headerPriceStr = formatPrice(m.pair, headerPrice)
  return (
    <section className="panel chart-card" aria-label="Market chart">
      <div className="quote-row">
        <div className="market-selector">
          <SaveStar pair={m.pair} watch={watch} className="market-star" />
          <button
            className="market-open"
            type="button"
            aria-label={`Select asset: ${m.pair} (OTC)`}
            aria-haspopup="dialog"
            onClick={openAssets}
          >
            <PairFlags pair={m.pair} />
            <span className="pair-title">
              <span className="pair-line">
                <strong>{m.pair}</strong>
                <ChevronDown size={18} />
              </span>
              <span className="currency-names">{fullName(m.pair)}</span>
            </span>
          </button>
        </div>
        <div className="quote-price">
          <strong>{headerPriceStr}</strong>
          <span className={(() => { const a = (raw.at(-1) as any)?.close; const b = (raw.at(-2) as any)?.close; if (a != null && b != null) return a >= b ? 'positive' : 'negative'; return m.change > 0 ? 'positive' : 'negative' })()} style={{ display:'inline-flex', alignItems:'center', gap:6 }}>
            {(() => { const a = (raw.at(-1) as any)?.close; const b = (raw.at(-2) as any)?.close; if (a != null && b != null) return formatPrice(m.pair, a - b); return (m.change > 0 ? '+' : '') + formatPrice(m.pair, m.change) })()}
            {isOffChart && liveInfo?.stale ? (
              <span style={{ background:'rgba(255,200,50,0.15)', color:'#ffcc33', padding:'2px 6px', borderRadius:999, fontSize:10, fontWeight:700 }}>● OFF</span>
            ) : (
              <span style={{ background:'rgba(32,228,154,0.18)', color:'#1de9a6', padding:'2px 7px', borderRadius:999, fontSize:10, fontWeight:800, display:'inline-flex', alignItems:'center', gap:4 }}>
                <span style={{ width:7, height:7, background:'#1de9a6', borderRadius:'50%', display:'inline-block', boxShadow:'0 0 6px #1de9a6' }} />
                LIVE
                <span style={{ opacity:0.8, fontWeight:600 }}>{liveInfo?.analysis?.price ? ` ${liveInfo.analysis.price.toFixed(5)}` : ''}</span>
              </span>
            )}
          </span>
        </div>
        <div className="quote-actions">
          <button className="otc-badge" type="button" title="Choose OTC asset" onClick={openAssets}>
            OTC
          </button>
          <IconButton
            label={expanded ? 'Exit full screen' : 'Full screen chart'}
            className="expand-btn"
            onClick={toggleExpand}
          >
            {expanded ? <Minimize size={19} /> : <Maximize size={19} />}
          </IconButton>
        </div>
      </div>
      <ChartTools options={options} setOptions={setOptions} controls={controls} />
      {liveInfo?.error && liveInfo.candles.length === 0 && !liveInfo.error.includes('no isolated verified feed') && (
        <div className="notice info" style={{ margin: '8px 0', fontSize: 11, background:'rgba(255,80,80,0.08)', border:'1px solid rgba(255,80,80,0.18)' }}>
          Live feed error: {liveInfo.error} — showing saved candles. Check /api/backend health.
        </div>
      )}
      {liveInfo?.error?.includes('no isolated verified feed') && (
        <div className="notice" style={{ margin: '8px 12px', fontSize: 11, background:'rgba(32,228,154,0.08)', border:'1px solid rgba(32,228,154,0.18)', borderLeft:'3px solid #1de9a6', lineHeight:1.5, padding:'8px 10px', borderRadius:8 }}>
          OTC simulated feed — live backend has no isolated feed for this asset, chart moves with smooth 2s simulated ticks. AI prediction still runs on real pattern.
        </div>
      )}
      {liveInfo?.stale && m.pair === 'EUR/USD' && (
        <div className="notice" style={{ margin: '8px 12px', fontSize: 11, background:'rgba(255,204,51,0.09)', border:'1px solid rgba(255,204,51,0.18)', borderLeft:'3px solid #ffcc33', lineHeight:1.5, padding:'8px 10px', borderRadius:8 }}>
          ⏸ <b>EUR/USD weekend — market closed.</b> Chart shows last verified candles from <b>{liveInfo.raw?.latest_at ? new Date(liveInfo.raw.latest_at).toUTCString() : 'Fri 22:00 UTC'}</b>. Other OTC pairs stay live. Live ticks resume at market open — not an error.
        </div>
      )}
      <SnapshotPlot
        raw={raw}
        controls={controls}
        expanded={expanded}
        liveAnalysis={liveInfo?.analysis}
        key={`${m.pair}${options.interval}-${liveInfo?.raw?.latest_at || 'mock'}`}
        market={m}
        options={options}
      />
    </section>
  )
}

export default function MarketChart(props: ChartProps) {
  const [expanded, expand] = useState(false)
  // Keep the grid's space without rendering a second live line behind the dialog.
  if (!expanded) return <ChartCard {...props} expanded={false} toggleExpand={() => expand(true)} />
  return (
    <>
      <div className="panel chart-card" aria-hidden="true" />
      <Modal name="Full screen chart" className="chart-modal" close={() => expand(false)}>
        <ChartCard {...props} expanded={true} toggleExpand={() => expand(false)} />
      </Modal>
    </>
  )
}

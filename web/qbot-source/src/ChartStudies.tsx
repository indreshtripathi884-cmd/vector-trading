import { useEffect, useId, useRef, useState, type PointerEvent } from 'react'
import {
  ChartSpline,
  Check,
  ChevronDown,
  Minus,
  MoveUpRight,
  Pencil,
  RectangleHorizontal,
  Slash,
  Sparkles,
  Trash2,
  Undo2,
  X,
} from 'lucide-react'
import { formatPrice, type Interval, type Market } from './data'
import { initialStudy, layerLabels, type Layer, type Study, type StudyControls } from './studies'
import { IconButton, Modal } from './ui'

const tools = {
  pen: { icon: Pencil, name: 'Pen' },
  line: { icon: Slash, name: 'Line' },
  arrow: { icon: MoveUpRight, name: 'Arrow' },
  level: { icon: Minus, name: 'Level' },
  box: { icon: RectangleHorizontal, name: 'Box' },
}
type Tool = keyof typeof tools
const colors = { Violet: '#ae87ff', Golden: '#f8cd6b', Blue: '#54c6ff', Green: '#26df94', Red: '#ff5972' }
type Point = [number, number]
type Drawing = { kind: Tool; points: Point[]; color: string }
export function useDrawings(pair: string, interval: Interval) {
  const key = `${pair}-${interval}`
  const [book, setBook] = useState<Record<string, Drawing[]>>({})
  const [tool, select] = useState<Tool | null>(null)
  const [color, setColor] = useState(colors.Golden)
  useEffect(() => {
    select(null)
  }, [key])
  const update = (fn: (items: Drawing[]) => Drawing[]) => setBook((b) => ({ ...b, [key]: fn(b[key] || []) }))
  return {
    tool,
    select,
    color,
    setColor,
    items: book[key] || [],
    save: (shape: Drawing) => update((items) => [...items, shape].slice(-50)),
    undo: () => update((items) => items.slice(0, -1)),
    clear: () => update(() => []),
  }
}
export type Drawings = ReturnType<typeof useDrawings>
export type StudyControlProps = {
  m: Market
  interval: Interval
  study: Study
  settings: StudyControls
  setStudy: (s: StudyControls) => void
  drawings: Drawings
}
function StudyPanel({
  m,
  interval,
  study,
  settings,
  setStudy,
  drawings,
  close,
}: StudyControlProps & { close: () => void }) {
  const manual = { auto: false, period: study.period, layers: study.layers }
  const setLayer = (layer: Layer) => {
    const next = study.layers.includes(layer)
      ? study.layers.filter((l) => l !== layer)
      : [...study.layers, layer]
    setStudy({ ...manual, layers: next })
  }
  const setPeriod = (period: number) =>
    setStudy({
      ...manual,
      period,
      layers: study.layers.includes('average') ? study.layers : [...study.layers, 'average'],
    })
  return (
    <Modal className="study-dialog" name="AI chart tools" close={close}>
      <div className="study-content">
        <div className="modal-heading">
          <h2>
            <Sparkles size={19} />
            AI chart tools
          </h2>
          <IconButton label="Close chart tools" onClick={close}>
            <X />
          </IconButton>
        </div>
        <div className="study-summary">
          <div>
            <span>
              {m.pair} · {interval}
            </span>
            <strong>{study.caption}</strong>
          </div>
          <div>
            <span>Support</span>
            <strong className="positive">{formatPrice(m.pair, study.support)}</strong>
          </div>
          <div>
            <span>Resistance</span>
            <strong className="negative">{formatPrice(m.pair, study.resistance)}</strong>
          </div>
        </div>
        <div className="layer-controls">
          <button
            type="button"
            className="auto-study layer-control"
            role="switch"
            aria-checked={settings.auto}
            aria-label="Auto draw"
            onClick={() => setStudy(settings.auto ? manual : initialStudy)}
          >
            <span>
              <strong>Auto draw</strong>
              <small>Q bot picks layers and the EMA period from this chart.</small>
            </span>
            <i className="switch" />
          </button>
          {(Object.keys(layerLabels) as Layer[]).map((key) => (
            <div className={`layer-row layer-${key}`} key={key}>
              <button
                className="layer-control"
                type="button"
                role="switch"
                aria-checked={study.layers.includes(key)}
                onClick={() => setLayer(key)}
              >
                <span className="line-key" />
                {layerLabels[key]}
                <i className="switch" />
              </button>
              {key === 'average' && (
                <label className="ema-period">
                  <select
                    aria-label="EMA period"
                    value={study.period}
                    onChange={(e) => setPeriod(+e.target.value)}
                  >
                    {[5, 9, 13, 21, 34, 50].map((n) => (
                      <option value={n} key={n}>
                        EMA {n}
                      </option>
                    ))}
                  </select>
                  <ChevronDown size={13} />
                </label>
              )}
            </div>
          ))}
        </div>
        <div className="manual-tools">
          <strong>Draw on chart</strong>
          <div>
            {(Object.keys(tools) as Tool[]).map((key) => {
              const { icon: Icon, name } = tools[key]
              return (
                <button
                  type="button"
                  key={key}
                  aria-pressed={drawings.tool === key}
                  onClick={() => {
                    drawings.select(key)
                    close()
                  }}
                >
                  <Icon size={18} />
                  {name}
                </button>
              )
            })}
          </div>
        </div>
        <div className="study-hint">
          <ChartSpline size={15} />
          Timed signals use saved 1m candles. Confidence measures agreement among similar patterns, not the
          chance of a win.
        </div>
        <div className="study-actions">
          <button
            className="text-action"
            type="button"
            onClick={() => {
              drawings.clear()
              drawings.select(null)
              setStudy({ ...manual, layers: [] })
            }}
          >
            Clear drawings
          </button>
          <button type="button" className="primary-btn" onClick={close}>
            <Check size={16} /> Done
          </button>
        </div>
      </div>
    </Modal>
  )
}

export function AiDraw({ controls }: { controls: StudyControlProps }) {
  const [open, setOpen] = useState(false)
  const { drawings: d, study } = controls
  const current = d.tool && tools[d.tool]
  return (
    <>
      {current ? (
        <div className="drawing-tray">
          <button type="button" className="selected-pen" onClick={() => setOpen(true)}>
            <current.icon size={16} />
            {current.name}
            <ChevronDown size={14} />
          </button>
          <div className="swatches">
            {Object.entries(colors).map(([label, color]) => (
              <button
                key={color}
                aria-label={`${label} ink`}
                title={`${label} ink`}
                aria-pressed={d.color === color}
                type="button"
                style={{ color }}
                onClick={() => d.setColor(color)}
              >
                <i />
              </button>
            ))}
          </div>
          <small>{d.tool === 'level' ? 'Tap a price to mark it' : 'Drag on the chart to draw'}</small>
          <IconButton label="Undo last drawing" disabled={!d.items.length} onClick={d.undo}>
            <Undo2 size={17} />
          </IconButton>
          <IconButton label="Clear manual drawings" disabled={!d.items.length} onClick={d.clear}>
            <Trash2 size={16} />
          </IconButton>
          <IconButton label="Finish drawing" className="drawing-done" onClick={() => d.select(null)}>
            <Check size={18} />
          </IconButton>
        </div>
      ) : (
        <button
          type="button"
          aria-label="AI Draw"
          className={`ai-draw${study.layers.length ? ' enabled' : ''}`}
          onClick={() => setOpen(true)}
          title="AI Draw · chart analysis and tools"
          aria-haspopup="dialog"
        >
          <Sparkles size={16} />
          <span>
            AI<span> Draw</span>
          </span>
        </button>
      )}
      {open && <StudyPanel {...controls} close={() => setOpen(false)} />}
    </>
  )
}

export type PlotSize = {
  W: number
  H: number
  compact: boolean
  x: (idx: number) => number
  y: (price: number) => number
  projectX: (index: number) => number
  dataPoint: (px: number, py: number) => Point
}
export function StudyOverlay({ study, plot }: { study: Study; plot: PlotSize }) {
  const { W, H, x, y, compact } = plot
  const { reg, layers, average, rising, support, resistance, envelope } = study
  const line = (delta: number) => `M${x(reg.start)} ${y(reg.left + delta)}L${x(85)} ${y(reg.right + delta)}`
  const path = average.map((p, i) => `${i ? 'L' : 'M'}${x(i)} ${y(p)}`).join(' ')
  const delta = rising ? reg.bottom : reg.top
  const shift = Math.abs(y(support + envelope) - y(support))
  return (
    <svg
      x="0"
      y="0"
      width={W}
      height={H}
      overflow="hidden"
      pointerEvents="none"
      aria-hidden="true"
      className="chart-study"
    >
      {layers.includes('zones') && (
        <g className="study-zones">
          {[support, resistance].map((n, i) => (
            <g key={i} fill={i ? '#ff4960' : '#18d996'}>
              <rect x={0} y={y(n) - shift * 0.5} width={W} height={shift} opacity=".11" />
              <path
                d={`M0 ${y(n)}H${W}`}
                fill="none"
                stroke={i ? '#ff6d7d' : '#2cf6a6'}
                strokeWidth="1.2"
                strokeDasharray="5 4"
                opacity=".69"
              />
            </g>
          ))}
        </g>
      )}
      {layers.includes('channel') && (
        <g className="study-channel" stroke="#53bdff" strokeOpacity=".78" fill="#4696ff" fillOpacity=".065">
          <path
            d={`${line(reg.top)} L${x(85)} ${y(reg.right + reg.bottom)} L${x(reg.start)} ${y(reg.left + reg.bottom)}Z`}
          />
          <path d={line(0)} strokeDasharray="3 4" />
        </g>
      )}
      {layers.includes('average') && (
        <path
          className="study-ema"
          d={path}
          stroke="#a478ff"
          fill="none"
          strokeLinejoin="round"
          opacity=".85"
          strokeWidth={compact ? 1.12 : 1.65}
        />
      )}
      {layers.includes('trend') && (
        <g
          className="study-trend"
          stroke="#61cafa"
          fill="#0b1321"
          opacity=".88"
          strokeWidth={compact ? 1.2 : 1.6}
        >
          <path d={line(delta)} strokeDasharray="6 3" />
          <circle r={compact ? 2 : 3} cx={x(reg.start)} cy={y(reg.left + delta)} />
          <circle r={compact ? 2 : 3} cx={x(85)} cy={y(reg.right + delta)} />
        </g>
      )}
    </svg>
  )
}

function Mark({ drawing, plot }: { drawing: Drawing; plot: PlotSize }) {
  const { kind, points, color } = drawing
  const { W } = plot
  const pixels = points.map(([index, price]) => [plot.projectX(index), plot.y(price)])
  const [x0, y0] = pixels[0],
    [x1, y1] = pixels[pixels.length - 1]
  const angle = Math.atan2(y1 - y0, x1 - x0)
  const wing = (d: number) => `${x1 - 10 * Math.cos(angle + d)} ${y1 - 10 * Math.sin(angle + d)}`
  let d = `M${x0} ${y0}L${x1} ${y1}`
  if (kind === 'pen') d = `M${pixels.map((p) => p.join(' ')).join('L')}`
  if (kind === 'level') d = `M0 ${y0}H${W}`
  if (kind === 'arrow') d += `M${wing(-0.48)}L${x1} ${y1} ${wing(0.48)}`
  if (kind === 'box') d = `M${x0} ${y0}H${x1}V${y1}H${x0}Z`
  return (
    <path
      className="user-stroke"
      d={d}
      fill={kind === 'box' ? color : 'none'}
      fillOpacity=".1"
      stroke={color}
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth={plot.compact ? 1.7 : 2}
      pointerEvents="none"
    />
  )
}

export function DrawingLayer({ drawings, plot }: { drawings: Drawings; plot: PlotSize }) {
  const id = useId()
  const [pending, setPending] = useState<Drawing | null>(null)
  const activePointer = useRef<number | null>(null)
  const { W, H } = plot
  const toPoint = (e: PointerEvent<SVGRectElement>): Point => {
    const rect = e.currentTarget.getBoundingClientRect()
    const clamp = (v: number) => Math.max(0, Math.min(1, v))
    return plot.dataPoint(
      clamp((e.clientX - rect.left) / rect.width) * W,
      clamp((e.clientY - rect.top) / rect.height) * H,
    )
  }
  function extend(shape: Drawing, point: Point) {
    if (shape.kind === 'pen' && shape.points.length < 800)
      return { ...shape, points: [...shape.points, point] }
    if (shape.kind === 'pen') return shape
    return { ...shape, points: [shape.points[0], point] }
  }
  return (
    <g className="drawing-layer" aria-hidden="true">
      <defs>
        <clipPath id={id}>
          <rect width={W} height={H} />
        </clipPath>
      </defs>
      <g clipPath={`url(#${id})`}>
        {drawings.items.map((d, i) => (
          <Mark key={i} drawing={d} plot={plot} />
        ))}
        {pending && drawings.tool && <Mark drawing={pending} plot={plot} />}
      </g>
      {drawings.tool && (
        <rect
          className="draw-surface"
          width={W}
          height={H}
          fill="transparent"
          onPointerDown={(e) => {
            if (e.button !== 0 || !e.isPrimary || !drawings.tool) return
            e.stopPropagation()
            e.currentTarget.setPointerCapture(e.pointerId)
            activePointer.current = e.pointerId
            const start = toPoint(e)
            setPending({ kind: drawings.tool, color: drawings.color, points: [start, start] })
          }}
          onPointerMove={(e) => {
            if (activePointer.current !== e.pointerId) return
            const next = toPoint(e)
            setPending((shape) => (shape ? extend(shape, next) : null))
          }}
          onPointerUp={(e) => {
            if (activePointer.current !== e.pointerId || !pending) return
            const result = extend(pending, toPoint(e))
            const a = result.points[0],
              b = result.points[result.points.length - 1]
            if (
              result.kind === 'level' ||
              result.kind === 'pen' ||
              Math.hypot(plot.projectX(a[0]) - plot.projectX(b[0]), plot.y(a[1]) - plot.y(b[1])) > 3
            )
              drawings.save(result)
            activePointer.current = null
            setPending(null)
          }}
          onPointerCancel={() => {
            setPending(null)
            activePointer.current = null
          }}
        />
      )}
    </g>
  )
}

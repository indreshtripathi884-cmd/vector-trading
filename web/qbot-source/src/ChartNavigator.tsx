import { useCallback, useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent, MouseEvent, PointerEvent, RefObject } from 'react'
import { ChevronLeft, ChevronRight, ChevronsRight, History, Minus, Plus, RotateCcw } from 'lucide-react'
import { minBars, windowFor, panWindow, zoomWindow, type Viewport } from './chartViewport'
import type { Candle } from './data'
import { IconButton } from './ui'

type Position = { x: number; y: number }
const distance = (p: Position, q: Position) => Math.max(1, Math.hypot(p.x - q.x, p.y - q.y))

type Options = {
  plot: RefObject<HTMLDivElement | null>
  total: number
  expanded: boolean
  drawing: boolean
  clearCursor: () => void
}

export function useChartNavigation({ plot, total, expanded, drawing, clearCursor }: Options) {
  const [defaultCount] = useState(() => (expanded ? (window.innerWidth <= 620 ? 36 : 56) : total))
  const [view, setView] = useState(() => windowFor(total, defaultCount))
  const latest = view.first + view.count === total
  const active = expanded && !drawing
  const points = useRef(new Map<number, Position>())
  const start = useRef({ view, x: 0, span: 0, focus: 0, width: 1 })
  const moved = useRef(false)
  const update = useCallback(
    (change: Viewport | ((v: Viewport) => Viewport)) => {
      clearCursor()
      setView(change)
    },
    [clearCursor],
  )
  const go = (first: number) => update((v) => windowFor(total, v.count, first))
  const shift = (step: number) => update((v) => panWindow(v, total, step))
  const zoom = (factor: number) => update((v) => zoomWindow(v, total, factor))
  const reset = () => update(windowFor(total, defaultCount))
  const jump = Math.max(1, Math.round(view.count * 0.65))
  const onKey = (e: KeyboardEvent) => {
    if (!active || e.metaKey || e.ctrlKey || e.altKey) return false
    switch (e.key) {
      case '+':
      case '=':
        zoom(1.35)
        break
      case '-':
      case '_':
        zoom(1 / 1.35)
        break
      case 'PageUp':
        shift(-jump)
        break
      case 'PageDown':
        shift(jump)
        break
      case 'Home':
        go(0)
        break
      case 'End':
        go(total)
        break
      case '0':
        reset()
        break
      default:
        return false
    }
    e.preventDefault()
    return true
  }
  useEffect(() => {
    const el = plot.current
    if (!active || !el) return
    const wheel = (e: WheelEvent) => {
      if (!e.deltaX && !e.deltaY) return
      e.preventDefault()
      if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
        update((v) =>
          panWindow(
            v,
            total,
            Math.sign(e.deltaX) * Math.max(1, Math.round((Math.abs(e.deltaX) * v.count) / el.clientWidth)),
          ),
        )
      } else {
        const factor = Math.exp(
          -Math.sign(e.deltaY) * Math.min(0.32, Math.max(0.09, Math.abs(e.deltaY) / 360)),
        )
        const focus = (e.clientX - el.getBoundingClientRect().left) / el.clientWidth
        update((v) => zoomWindow(v, total, factor, focus))
      }
    }
    el.addEventListener('wheel', wheel, { passive: false })
    return () => {
      el.removeEventListener('wheel', wheel)
      points.current.clear()
      moved.current = false
    }
  }, [active, plot, total, update])

  function begin(target: SVGSVGElement) {
    const [a, b] = points.current.values()
    if (!a) return
    const { left, width } = target.getBoundingClientRect()
    start.current = {
      view,
      x: a.x,
      span: b ? distance(a, b) : 0,
      focus: ((b ? (a.x + b.x) / 2 : a.x) - left) / width,
      width: Math.max(1, width - 65),
    }
  }
  const down = (e: PointerEvent<SVGSVGElement>) => {
    if (!points.current.size) moved.current = false
    if (e.button !== 0 || points.current.size >= 2) return
    const hit = (e.target as Element).closest('[role=button]')
    // Preserve unmodified taps on marker badges, but allow a second finger
    // to land anywhere in the plot when starting a pinch.
    if (hit && e.pointerType !== 'touch' && !points.current.size) return
    const target = hit && e.pointerType === 'touch' && !points.current.size ? hit : e.currentTarget
    target.setPointerCapture(e.pointerId)
    points.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    if (points.current.size === 2) moved.current = true
    begin(e.currentTarget)
  }
  const move = (e: PointerEvent<SVGSVGElement>) => {
    if (!points.current.has(e.pointerId)) return
    points.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    const [a, b] = points.current.values()
    const initial = start.current
    if (b && initial.span) {
      moved.current = true
      update(zoomWindow(initial.view, total, distance(a, b) / initial.span, initial.focus))
    } else {
      const dx = a.x - initial.x
      if (Math.abs(dx) < 5 && !moved.current) return
      moved.current = true
      // A left swipe goes to earlier bars. Right goes back toward the latest.
      update(panWindow(initial.view, total, (dx * initial.view.count) / initial.width))
    }
  }
  const up = (e: PointerEvent<SVGSVGElement>) => {
    if (!points.current.delete(e.pointerId)) return
    if (points.current.size) begin(e.currentTarget)
  }
  const gestures = active
    ? {
        onPointerDown: down,
        onPointerMove: move,
        onPointerUp: up,
        onPointerCancel: up,
        onLostPointerCapture: up,
        onClickCapture: (e: MouseEvent<SVGSVGElement>) => {
          if (moved.current && e.detail > 0) {
            e.stopPropagation()
            e.preventDefault()
            moved.current = false
          }
        },
      }
    : {}
  return { view, latest, zoom, shift, jump, go, reset, onKey, gestures }
}

type Navigation = ReturnType<typeof useChartNavigation>

function OverviewStrip({ bars, nav }: { bars: Candle[]; nav: Navigation }) {
  const { view, go } = nav
  const n = bars.length
  const limit = n - view.count
  const prices = bars.map((b) => b.close)
  const lo = Math.min(...prices),
    hi = Math.max(...prices)
  const d = prices
    .map((v, i) => `${i ? 'L' : 'M'}${((i + 0.5) / n) * 600} ${32 - (28 * (v - lo)) / Math.max(1, hi - lo)}`)
    .join(' ')
  const id = useId()
  const drag = useRef<{ id: number; offset: number } | null>(null)
  const pos = (e: PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    return ((e.clientX - rect.left) / rect.width) * n
  }
  const stop = () => {
    drag.current = null
  }
  return (
    <div
      className="range-preview"
      role="slider"
      aria-label="Visible candle range"
      tabIndex={limit ? 0 : -1}
      aria-valuemin={1}
      aria-valuemax={limit + 1}
      aria-valuenow={view.first + 1}
      aria-disabled={!limit}
      aria-valuetext={`${view.first + 1} to ${view.first + view.count} of ${n} candles`}
      onPointerDown={(e) => {
        if (e.button !== 0 || !limit || !e.isPrimary) return
        const p = pos(e)
        const offset = p >= view.first && p <= view.first + view.count ? p - view.first : view.count / 2
        drag.current = { id: e.pointerId, offset }
        e.currentTarget.setPointerCapture(e.pointerId)
        go(p - offset)
      }}
      onPointerMove={(e) => {
        if (drag.current?.id === e.pointerId) go(pos(e) - drag.current.offset)
      }}
      onLostPointerCapture={stop}
      onPointerUp={stop}
      onPointerCancel={stop}
      onKeyDown={(e) => {
        if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
          e.preventDefault()
          nav.shift(e.key === 'ArrowLeft' ? -1 : 1)
        } else nav.onKey(e)
      }}
    >
      <svg width="100%" height="100%" viewBox="0 0 600 36" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="#9c76ff" stopOpacity=".34" />
            <stop offset="1" stopColor="#9c76ff" stopOpacity=".02" />
          </linearGradient>
        </defs>
        <path d={`${d}L600 36H0Z`} fill={`url(#${id})`} />
        <path d={d} stroke="#9483cb" strokeWidth="1.25" fill="none" vectorEffect="non-scaling-stroke" />
      </svg>
      <span
        className="range-window"
        style={{ left: `${(100 * view.first) / n}%`, width: `${(100 * view.count) / n}%` }}
      />
    </div>
  )
}

export function ChartNavigator({
  bars,
  nav,
  drawing,
}: {
  bars: Candle[]
  nav: Navigation
  drawing: boolean
}) {
  const { view, latest, zoom, jump, shift, go, reset } = nav
  const total = bars.length
  const zoomLevel = total / view.count
  return (
    <div className="chart-navigator" role="group" aria-label="Chart navigation">
      <div className="chart-range">
        <div>
          <strong className={latest ? 'at-latest' : ''}>
            {latest ? <i /> : <History size={13} />}
            {latest ? 'Latest' : 'History'}
          </strong>
          <span>
            {view.first + 1}–{view.first + view.count} of {total}
          </span>
        </div>
        {drawing ? (
          <small>Finish drawing to swipe</small>
        ) : (
          <>
            <small className="touch-guide">Swipe left for older · Pinch to zoom</small>
            <small className="mouse-guide">Drag left for older · Scroll to zoom</small>
          </>
        )}
      </div>
      <OverviewStrip bars={bars} nav={nav} />
      <div className="range-buttons">
        <div>
          <IconButton label="Older candles" disabled={view.first === 0} onClick={() => shift(-jump)}>
            <ChevronLeft />
          </IconButton>
          <IconButton label="Newer candles" disabled={latest} onClick={() => shift(jump)}>
            <ChevronRight />
          </IconButton>
        </div>
        <div>
          <IconButton label="Zoom out" disabled={view.count === total} onClick={() => zoom(1 / 1.35)}>
            <Minus />
          </IconButton>
          <span className="zoom-factor" title={`${view.count} visible candles`}>
            {zoomLevel.toFixed(1)}×
          </span>
          <IconButton label="Zoom in" disabled={view.count <= minBars} onClick={() => zoom(1.35)}>
            <Plus />
          </IconButton>
        </div>
        <IconButton label="Reset chart view" onClick={reset}>
          <RotateCcw />
        </IconButton>
        <button
          type="button"
          className="latest-button"
          aria-label="Latest candle"
          title="Jump to latest candle"
          disabled={latest}
          onClick={() => go(total)}
        >
          <ChevronsRight size={17} />
          Latest
        </button>
      </div>
    </div>
  )
}

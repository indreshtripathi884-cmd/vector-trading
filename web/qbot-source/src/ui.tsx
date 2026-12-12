import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Star, X } from 'lucide-react'
import qpoxyLogo from './assets/qpoxy.svg?inline'
import au from 'flag-icons/flags/4x3/au.svg'
import ca from 'flag-icons/flags/4x3/ca.svg'
import ch from 'flag-icons/flags/4x3/ch.svg'
import eu from 'flag-icons/flags/4x3/eu.svg'
import gb from 'flag-icons/flags/4x3/gb.svg'
import jp from 'flag-icons/flags/4x3/jp.svg'
import nz from 'flag-icons/flags/4x3/nz.svg'
import us from 'flag-icons/flags/4x3/us.svg'
import { markets, type Market } from './data'

const flags: Record<string, string> = {
  AUD: au,
  CAD: ca,
  CHF: ch,
  EUR: eu,
  GBP: gb,
  JPY: jp,
  NZD: nz,
  USD: us,
}

export function usePreference<T>(key: string, initial: T) {
  const storageKey = `qbot:${key}`
  const [value, update] = useState<T>(() => {
    try {
      const json = localStorage.getItem(storageKey)
      return json === null ? initial : JSON.parse(json)
    } catch {
      return initial
    }
  })
  useEffect(() => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(value))
    } catch {
      /* Preferences remain in memory if the browser blocks storage. */
    }
  }, [value, storageKey])
  return [value, update] as const
}

export function Logo() {
  return (
    <span className="brand">
      <img className="brand-icon" src={qpoxyLogo} alt="" draggable={false} />
      <span className="brand-text">
        <strong className="wordmark">Q bot</strong>
        <span className="brand-credit">by Qpoxy</span>
      </span>
    </span>
  )
}

export function Pulse({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 26 24" fill="none" aria-hidden="true">
      <path
        d="M1 13.6c1.5 0 1.7 3.4 3 3.4 2.1 0 2-9.5 4-9.5S9.6 22 12 22s2.2-20 4.6-20c2.2 0 1.7 14.1 3.6 14.1 1.5 0 1.6-5.4 3-5.4.9 0 1.2 1.4 1.8 1.4"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function IconButton({
  label,
  className = '',
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button type="button" title={label} aria-label={label} className={`icon-button ${className}`} {...props}>
      {children}
    </button>
  )
}

export function PairFlags({ pair, square = false }: { pair: string; square?: boolean }) {
  const [base, quote] = pair.split('/')
  return (
    <span className={`flags${square ? ' flags-square' : ''}`} aria-hidden="true">
      <img src={flags[base]} alt="" draggable="false" />
      <img src={flags[quote]} alt="" draggable="false" />
    </span>
  )
}

export type Watch = { pairs: string[]; toggle: (pair: string) => void }
export function SaveStar({
  pair,
  watch,
  className = '',
}: {
  pair: string
  watch: Watch
  className?: string
}) {
  const saved = watch.pairs.includes(pair)
  return (
    <IconButton
      className={`watch-star ${className}`}
      label={saved ? `Remove ${pair} from watchlist` : `Add ${pair} to watchlist`}
      aria-pressed={saved}
      onClick={() => watch.toggle(pair)}
    >
      <Star fill={saved ? 'currentColor' : 'none'} />
    </IconButton>
  )
}

export function Modal({
  className,
  name,
  close,
  children,
}: {
  className: string
  name: string
  close: () => void
  children: ReactNode
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const node = dialog.current!
    node.showModal()
    return () => node.close()
  }, [])
  return (
    <dialog
      ref={dialog}
      aria-label={name}
      className={`modal ${className}`}
      onClick={(event) => {
        if (event.target === event.currentTarget) close()
      }}
      onCancel={(event) => {
        event.preventDefault()
        close()
      }}
    >
      {children}
    </dialog>
  )
}

type AssetProps = { market: Market; selectMarket: (m: Market) => void; watch: Watch; close: () => void }
const OFF_PAIRS = new Set<string>(['EUR/USD'])
function isOffMarket(pair: string) {
  return OFF_PAIRS.has(pair)
}
export function AssetPicker({ market, selectMarket, watch, close }: AssetProps) {
  const hasOff = markets.some((m) => isOffMarket(m.pair))
  return (
    <Modal name="Select an asset" className="asset-picker" close={close}>
      <div className="asset-sheet">
        <div className="modal-heading">
          <h2>Asset</h2>
          <IconButton label="Close asset list" onClick={close}>
            <X />
          </IconButton>
        </div>
        {hasOff && (
          <div style={{ padding:'8px 16px', fontSize:11, color:'#ffb86b', background:'rgba(255,180,80,0.08)', borderBottom:'1px solid rgba(255,180,80,0.14)', textAlign:'center', lineHeight:1.4 }}>
            EUR/USD is closed for the weekend — back Monday. Other OTC pairs stay live.
          </div>
        )}
        <div className="asset-head">
          <span>Asset</span>
          <span>Profit</span>
        </div>
        <div className="asset-list">
          {markets.map((m) => {
            const off = isOffMarket(m.pair)
            return (
              <div key={m.pair} className={`asset-row${market.pair === m.pair ? ' selected' : ''}${off ? ' off-market' : ''}`}>
                <button
                  type="button"
                  className="asset-choice"
                  aria-label={`${m.pair} (OTC)${off ? ' — off, back Monday' : ''}`}
                  aria-current={market.pair === m.pair}
                  aria-disabled={off ? 'true' : undefined}
                  onClick={() => { if (!off) selectMarket(m) }}
                  style={off ? { opacity: 0.55 } : undefined}
                >
                  <span className="asset-symbol" style={{ minWidth:0, overflow:'hidden', flex:'1 1 auto' }}>
                    <PairFlags pair={m.pair} square />
                    <span style={{ whiteSpace:'nowrap' }}>{m.pair} (OTC)</span>
                    {off ? <span style={{ fontSize:10, background:'rgba(255,255,255,0.10)', color:'#a1acc0', padding:'2px 6px', borderRadius:999, marginLeft:6, flexShrink:0 }}>Off</span> : <span style={{ width:7, height:7, background:'#1de9a6', borderRadius:'50%', display:'inline-block', boxShadow:'0 0 6px #1de9a6', marginLeft:6, flexShrink:0 }} title="Live" />}
                  </span>
                  <span className="asset-profit" style={off ? { background:'#3a3d45', color:'#7a808f' } : undefined} title="Payout 80%">80%</span>
                </button>
                <SaveStar pair={m.pair} watch={watch} />
              </div>
            )
          })}
        </div>
      </div>
    </Modal>
  )
}

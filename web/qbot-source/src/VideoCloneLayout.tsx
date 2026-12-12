import { Plus } from 'lucide-react'
import { useSignal } from './Predictions'
import { formatPrice, type Market } from './data'
import { useLiveCandles } from './live/useLiveCandles'
import { LIVE_MODE } from './live/api'

export function CloneHeader({ market, onMarketPick }: { market: Market; onMarketPick: () => void }) {
  const { ticket } = useSignal() as any
  const liveCandles = LIVE_MODE ? useLiveCandles(market.pair, '1m', true) : null
  const livePrice = liveCandles?.livePrice ?? liveCandles?.candles?.at(-1)?.close ?? market.price
  // Pure prediction header — no Demo, no Deposit, no Time-to-buy trading lingo
  const confidence = ticket ? Math.round((ticket.confidence ?? 0) * 100) : null
  return (
    <div className="clone-top">
      <div className="clone-asset-row">
        <button className="clone-add" type="button" aria-label="Select market"><Plus size={18} /></button>
        <button className="clone-asset-pill" type="button" onClick={onMarketPick}>
          <span className="clone-asset-flags" aria-hidden>🇬🇧🇳🇿</span>
          <strong>{market.pair}</strong>
          {confidence !== null && <span className="clone-payout" style={{ color: ticket?.signal==='BUY' ? '#24ec9e' : '#ff4d67' }}>{confidence}% AI</span>}
        </button>
        <span className="clone-price-side" style={{ marginLeft: 'auto' }}>{formatPrice(market.pair, livePrice)}</span>
      </div>
      {ticket && (
        <div className="clone-timer-row" style={{ justifyContent: 'space-between' }}>
          <span style={{ fontSize: 11, color: '#8a909e' }}>AI Signal <strong style={{ color: ticket.signal==='BUY' ? '#24ec9e' : '#ff4d67', marginLeft: 6 }}>{ticket.signal}</strong></span>
          <span style={{ fontSize: 11, color: '#8a909e' }}>{ticket.duration}m horizon</span>
        </div>
      )}
    </div>
  )
}

export function CloneBottomBar({ market: _market }: { market: Market }) {
  const { ticket } = useSignal() as any
  if (!ticket) return null
  const color = ticket.signal === 'BUY' ? '#24ec9e' : '#ff4d67'
  return (
    <div className="clone-bottom" style={{ borderColor: color + '55' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
        <span style={{ color }}>● {ticket.signal} {ticket.duration}m</span>
        <span style={{ color: '#cbd5e1' }}>{ticket.outcome ? ticket.outcome : `${Math.ceil(ticket.remaining/60)}m left`}</span>
      </div>
      <div style={{ marginTop: 8, fontSize: 11, color: '#8a909e' }}>Prediction only — does not place trades. Verify with your broker chart.</div>
    </div>
  )
}

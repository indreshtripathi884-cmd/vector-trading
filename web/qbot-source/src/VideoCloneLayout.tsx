import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import { useSignal } from './Predictions'
import { formatPrice, type Market } from './data'
import { useLiveCandles } from './live/useLiveCandles'
import { LIVE_MODE } from './live/api'

export function CloneHeader({ market, onMarketPick }: { market: Market; onMarketPick: () => void }) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [])
  const { ticket } = useSignal() as any
  const liveCandles = LIVE_MODE ? useLiveCandles(market.pair, '1m', true) : null
  const livePrice = liveCandles?.livePrice ?? liveCandles?.candles?.at(-1)?.close ?? market.price
  // mimic video timers: Time to buy / Until expiration
  const timeToBuy = ticket ? Math.max(0, Math.ceil((ticket.endsAt - ticket.startedAt - (now - ticket.startedAt)) % 60000 / 1000)) : 8
  const untilExp = ticket ? Math.max(0, Math.ceil((ticket.endsAt - now) / 1000)) : 38
  const fmt = (s: number) => `00:${String(s).padStart(2, '0')}`
  return (
    <div className="clone-top">
      <div className="clone-balance-row">
        <button className="clone-balance" type="button">
          <span className="clone-demo-label">Demo account</span>
          <span className="clone-balance-val">₹800,730.00 <span className="clone-dd">▾</span></span>
        </button>
        <button className="clone-deposit" type="button">Deposit</button>
      </div>
      <div className="clone-asset-row">
        <button className="clone-add" type="button" aria-label="Add market"><Plus size={18} /></button>
        <button className="clone-asset-pill" type="button" onClick={onMarketPick}>
          <span className="clone-asset-flags" aria-hidden>🇬🇧🇳🇿</span>
          <strong>{market.pair} (OTC)</strong><span className="clone-payout">80%</span>
        </button>
      </div>
      <div className="clone-timer-row">
        <div className="clone-timer"><span>Time to buy</span><strong>{fmt(Math.min(10, timeToBuy))}</strong></div>
        <div className="clone-timer"><span>Until expiration</span><strong>{fmt(untilExp)}</strong></div>
        <div className="clone-price-side">{formatPrice(market.pair, livePrice)}</div>
      </div>
    </div>
  )
}

export function CloneBottomBar({ market: _market }: { market: Market }) {
  const { ticket } = useSignal() as any
  const upWin = ticket?.signal === 'BUY' ? '#24ec9e' : '#ff4d67'
  return (
    <div className="clone-bottom">
      <div className="clone-amount-row">
        <div className="clone-field"><span>Amount</span><strong>₹100</strong></div>
        <div className="clone-field clone-time-field"><span>Time</span><strong>15:45</strong></div>
        <div className="clone-icon-row">
          <button type="button" className="clone-icon-btn">⚙</button>
          <button type="button" className="clone-icon-btn">5s</button>
          <button type="button" className="clone-icon-btn">✏️</button>
        </div>
      </div>
      <div className="clone-trade-row">
        <button className="clone-trade-btn clone-buy" type="button">△ ₹180.00</button>
        <button className="clone-trade-btn clone-sell" type="button">▽ ₹180.00</button>
      </div>
      {ticket && (
        <div className="clone-prediction-strip" style={{ borderColor: upWin }}>
          <span style={{ color: upWin }}>{ticket.signal} {ticket.duration}m</span>
          <span>{ticket.outcome ? ticket.outcome : `${Math.ceil(ticket.remaining/60)}m left`}</span>
        </div>
      )}
    </div>
  )
}

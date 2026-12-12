import { useResults, useSignal } from './Predictions'
import { ArrowDownRight, ArrowUpRight, ChevronRight, Star } from 'lucide-react'
import { changePct, formatPrice, fullName, tally, markets, pips, type Market } from './data'
import { PairFlags, SaveStar, type Watch } from './ui'
import { useLiveAnalytics } from './live/useLiveAnalytics'

function ActiveSignal({ pair }: { pair: string }) {
  const { ticket } = useSignal()
  if (!ticket || ticket.pair !== pair || ticket.outcome) return null
  return (
    <span className={`list-direction ${ticket.signal === 'BUY' ? 'positive' : 'negative'}`}>
      {ticket.signal} · {ticket.duration}m
    </span>
  )
}

const OFF_MARKETS = new Set(['EUR/USD'])
function isOff(pair: string) { return OFF_MARKETS.has(pair) }
function MarketList({
  list,
  watch,
  selectMarket,
}: {
  list: Market[]
  watch: Watch
  selectMarket: (market: Market) => void
}) {
  const anyOff = list.some((m) => isOff(m.pair))
  return (
    <>
      {anyOff && (
        <div style={{ padding:'8px 16px', fontSize:11, color:'#ffb86b', background:'rgba(255,180,80,0.08)', borderTop:'1px solid rgba(255,180,80,0.14)', borderBottom:'1px solid var(--line)', textAlign:'center' }}>
          These markets are closed until Monday — faded rows are unavailable
        </div>
      )}
      <div className="market-list">
        {list.map((m) => {
          const off = isOff(m.pair)
          return (
            <div className={`market-list-item${off ? ' off-market' : ''}`} key={m.pair} style={off ? { opacity: 0.48 } : undefined}>
              <SaveStar pair={m.pair} watch={watch} />
              <button type="button" onClick={() => { if (!off) selectMarket(m) }} aria-disabled={off ? 'true' : undefined} style={off ? { cursor:'not-allowed' } : undefined}>
                <PairFlags pair={m.pair} />
                <span className="list-label">
                  <strong>
                    {m.pair} <span>(OTC)</span> {off ? <span style={{ fontSize:10, background:'rgba(255,255,255,0.10)', color:'#a1acc0', padding:'2px 6px', borderRadius:999, marginLeft:6, fontWeight:600 }}>Off</span> : <span style={{ width:7, height:7, background:'#1de9a6', borderRadius:'50%', display:'inline-block', boxShadow:'0 0 6px #1de9a6', marginLeft:6 }} />}
                  </strong>
                  <small>{off ? 'Unavailable — back Monday' : fullName(m.pair)}</small>
                </span>
                {!off && <ActiveSignal pair={m.pair} />}
                <span className="list-price">
                  <strong>{formatPrice(m.pair, m.price)}</strong>
                  <small className={m.change > 0 ? 'positive' : 'negative'}>{changePct(m)}</small>
                </span>
                <ChevronRight size={18} />
              </button>
            </div>
          )
        })}
      </div>
    </>
  )
}
export function Watchlist({ watch, selectMarket }: { watch: Watch; selectMarket: (market: Market) => void }) {
  const saved = markets.filter((m) => watch.pairs.includes(m.pair))
  const remaining = markets.filter((m) => !watch.pairs.includes(m.pair))
  return (
    <>
      <section className="panel watch-panel">
        <div className="section-heading">
          <h2>
            Watchlist <span>({saved.length})</span>
          </h2>
        </div>
        {saved.length ? (
          <MarketList list={saved} watch={watch} selectMarket={selectMarket} />
        ) : (
          <div className="empty-watch">
            <Star size={18} /> Star an asset below to add it to your watchlist.
          </div>
        )}
      </section>
      {remaining.length > 0 && (
        <section className="panel watch-panel">
          <div className="section-heading">
            <h2>
              OTC Markets <span>({remaining.length})</span>
            </h2>
            <span className="profit-label" title="Fixed payout for OTC">80% payout</span>
          </div>
          <MarketList list={remaining} watch={watch} selectMarket={selectMarket} />
        </section>
      )}
    </>
  )
}

export function Analytics({ selectMarket }: { selectMarket: (market: Market) => void }) {
  const history = useResults()
  const live = useLiveAnalytics()
  const liveData = (live as any)?.data
  const source = liveData ? (liveData.last_24h ?? liveData) : null
  const statsLive = source ? {
    wins: (source as any).correct ?? 0,
    losses: (source as any).incorrect ?? 0,
    total: (source as any).total ?? 0,
    pending: (source as any).pending ?? 0,
    accuracy: (source as any).accuracy ?? null,
    decided: ((source as any).correct ?? 0) + ((source as any).incorrect ?? 0),
    winRate: (source as any).accuracy != null ? `${(((source as any).accuracy)*100).toFixed(1)}%` : '—',
    flat: (source as any).draw ?? 0,
  } : null
  const { wins, losses, flat, winRate, decided } = (statsLive as any) ?? tally(history)
  const winArc = (100 * wins) / history.length
  const decidedArc = (100 * decided) / history.length
  const netPips = history.reduce((total, item) => total + item.pips, 0)
  const signals = ['BUY', 'SELL'].map((name) => {
    const group = tally(history.filter((row) => row.signal === name))
    return { name, total: group.decided, successful: group.wins, rate: (100 * group.rate).toFixed(1) }
  })
  const marketResults = markets
    .map((market) => {
      const group = tally(history.filter((row) => row.pair === market.pair))
      return { market, rate: group.rate, total: group.decided, successful: group.wins }
    })
    .sort((a, b) => b.rate - a.rate)
  return (
    <>
      {flat > 0 && <p className="rate-basis">Win rates exclude predictions that expired flat.</p>}
      <div className="analytics-top">
        <section className="panel report">
          <div className="section-heading">
            <h2>
              Prediction Results <span>(24H)</span>
            </h2>
          </div>
          <div className="result-overview">
            <div
              className="donut"
              style={{
                background: `conic-gradient(var(--green) 0 ${winArc}%,var(--red) ${winArc}% ${decidedArc}%,#b4bdd0 ${decidedArc}% 100%)`,
              }}
            >
              <div>
                <strong>{winRate}</strong>
                <span>Win Rate</span>
              </div>
            </div>
            <dl className="legend">
              <div>
                <dt>
                  <span className="positive" />
                  Wins
                </dt>
                <dd>{wins}</dd>
              </div>
              <div>
                <dt>
                  <span className="negative" />
                  Losses
                </dt>
                <dd>{losses}</dd>
              </div>
              {flat > 0 && (
                <div>
                  <dt>
                    <span className="neutral" />
                    Flat
                  </dt>
                  <dd>{flat}</dd>
                </div>
              )}
              <div>
                <dt>Net Pips</dt>
                <dd className={netPips < 0 ? 'negative' : 'positive'}>{pips(netPips)}</dd>
              </div>
            </dl>
          </div>
        </section>
        <section className="panel report">
          <div className="section-heading">
            <h2>
              Signal Performance <span>(24H)</span>
            </h2>
          </div>
          <div className="signal-results">
            {signals.map(({ name, total, successful, rate }) => (
              <div className="signal-result" key={name}>
                <div>
                  <strong className={name === 'BUY' ? 'positive' : 'negative'}>
                    {name === 'BUY' ? <ArrowUpRight size={18} /> : <ArrowDownRight size={18} />}
                    {name}
                  </strong>
                  <span>
                    {successful} wins / {total} {flat ? 'decided' : 'predictions'}
                  </span>
                  <b>{rate}%</b>
                </div>
                <div className="progress">
                  <span style={{ width: `${rate}%` }} />
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
      <section className="panel report">
        <div className="section-heading">
          <h2>
            Win Rate by Asset <span>(Last 24 Hours)</span>
          </h2>
        </div>
        <div className="market-results">
          {marketResults.map(({ market, rate, total, successful }) => (
            <button type="button" key={market.pair} onClick={() => selectMarket(market)}>
              <PairFlags pair={market.pair} />
              <span className="market-name">{market.pair}</span>
              <span className="count" title={`${successful} wins from ${total} predictions`}>
                {successful}/{total} <span>won</span>
              </span>
              <span className="progress">
                <span style={{ width: `${rate * 100}%` }} />
              </span>
              <strong>{(rate * 100).toFixed(1)}%</strong>
              <ChevronRight size={16} />
            </button>
          ))}
        </div>
      </section>
    </>
  )
}

import { markets, resultOf, type Market, type Prediction } from './data'
import { selectForecast, settle, type Forecast } from './studies'

export const renewalDelay = 3000
export type Ticket = Forecast & {
  startedAt: number
  endsAt: number
  remaining: number
  progress: number
  outcome?: ReturnType<typeof resultOf>
}
export type ClosedTicket = Required<Prediction>
// Exactly one slot for the entire application — no timers per pair or horizon.
export type Schedule = { ticket: Ticket | null; closed: ClosedTicket[] }

function start(m: Market, now: number): Ticket | null {
  const forecast = selectForecast(m)
  if (!forecast) return null
  const seconds = forecast.duration * 60
  return { ...forecast, startedAt: now, endsAt: now + seconds * 1000, remaining: seconds, progress: 0 }
}
function finish(t: Ticket): ClosedTicket {
  const exit = markets.find((m) => m.pair === t.pair)!.price
  const { duration, pair, signal, entry, target, stop, endsAt } = t
  const time = new Date(endsAt).toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  })
  return {
    id: `${pair}-${endsAt}`,
    finishedAt: endsAt,
    duration,
    pair,
    signal,
    entry,
    target,
    stop,
    time,
    exit,
    pips: settle(signal, entry, exit),
  }
}
export function advance(
  previous: Schedule,
  market: Market,
  showing: boolean,
  now: number,
  auto: boolean,
  manual = false,
): Schedule {
  let { ticket, closed } = previous
  // An absolute deadline keeps the line and the countdown synchronized, even
  // if the browser suspended this tab. No unattended signals are invented.
  if (ticket && !ticket.outcome) {
    const left = Math.max(0, ticket.endsAt - now)
    const progress = Math.max(ticket.progress, 1 - left / (ticket.endsAt - ticket.startedAt))
    if (!left) {
      const record = finish(ticket)
      closed = [record, ...closed]
      ticket = { ...ticket, remaining: 0, progress: 1, outcome: resultOf(record.pips) }
    } else if (progress !== ticket.progress) {
      ticket = { ...ticket, remaining: Math.ceil(left / 1000), progress }
    }
  }
  // Re-read the selected market on every start. Replacing an unfinished
  // ticket cancels only that one ticket and never invents a result.
  const ready = ticket?.outcome && (manual || (auto && now >= ticket.endsAt + renewalDelay))
  if (showing && (!ticket || ticket.pair !== market.pair || ready)) ticket = start(market, now)
  const cutoff = now - 86400000
  if (closed.length && closed[closed.length - 1].finishedAt <= cutoff)
    closed = closed.filter((r) => r.finishedAt > cutoff)
  return ticket === previous.ticket && closed === previous.closed ? previous : { ticket, closed }
}

export type CandleLike = { open: number; high: number; low: number; close: number; index: number; time: number }

type SLevel = { price: number; strength: number; kind: 'support' | 'resistance'; touchCount: number }
type TLine = { x1: number; y1: number; x2: number; y2: number; slope: number; kind: 'uptrend' | 'downtrend' | 'range' }

export type AiInsight = {
  bias: 'BULLISH' | 'BEARISH' | 'NEUTRAL'
  confidence: number
  headline: string
  reasoning: string[]
  levels: SLevel[]
  trend: TLine
  suggestion: string
  live: { rsi: number | null; sentiment: string; volatility: string; price: number | null }
  meta: { windowBars: number; windowLabel: string; threeDayHigh: number | null; threeDayLow: number | null; highTouch: string; lowTouch: string }
}

function pivotLevels(bars: CandleLike[], lookback = 50): SLevel[] {
  if (bars.length < 20) return []
  const recent = bars.slice(-lookback)
  const pivots: { price: number; idx: number; kind: 'support' | 'resistance' }[] = []
  for (let i = 2; i < recent.length - 2; i++) {
    const b = recent[i]
    const isHigh = b.high > recent[i-1].high && b.high > recent[i-2].high && b.high > recent[i+1].high && b.high > recent[i+2].high
    const isLow = b.low < recent[i-1].low && b.low < recent[i-2].low && b.low < recent[i+1].low && b.low < recent[i+2].low
    if (isHigh) pivots.push({ price: b.high, idx: i, kind: 'resistance' })
    if (isLow) pivots.push({ price: b.low, idx: i, kind: 'support' })
  }
  const clustered: SLevel[] = []
  const eps = 6
  for (const p of pivots) {
    const found = clustered.find(c => Math.abs(c.price - p.price) <= eps && c.kind === p.kind)
    if (found) {
      found.strength += 1
      found.touchCount += 1
      found.price = Math.round((found.price * found.touchCount + p.price) / (found.touchCount + 1))
    } else {
      clustered.push({ price: p.price, strength: 1, kind: p.kind, touchCount: 1 })
    }
  }
  const sup = clustered.filter(c => c.kind === 'support').sort((a,b)=>b.strength-a.strength).slice(0,2)
  const res = clustered.filter(c => c.kind === 'resistance').sort((a,b)=>b.strength-a.strength).slice(0,2)
  return [...sup, ...res].sort((a,b)=>a.price-b.price)
}

function trendLine(bars: CandleLike[], windowN = 34): TLine {
  const n = Math.min(windowN, bars.length)
  const slice = bars.slice(-n)
  const xs = slice.map((_, i) => i)
  const ys = slice.map(b => b.close)
  const mx = (n-1)/2
  const my = ys.reduce((a,b)=>a+b,0)/n
  const denom = xs.reduce((a,_,i)=> a + (i-mx)*(i-mx),0) || 1
  const slope = xs.reduce((a,_,i)=> a + (ys[i]-my)*(i-mx),0)/denom
  const y1 = my + slope*(0-mx)
  const y2 = my + slope*(n-1-mx)
  const kind: TLine['kind'] = Math.abs(slope) < 0.35 ? 'range' : slope>0?'uptrend':'downtrend'
  const total = bars.length
  const startPos = total - n
  const endPos = total - 1
  return { x1: startPos, y1: Math.round(y1), x2: endPos, y2: Math.round(y2), slope, kind }
}

function threeDayWindow(bars: CandleLike[]) {
  const target = Math.min(1000, bars.length)
  const n = Math.min(bars.length, Math.max(86, target))
  const slice = bars.slice(-n)
  const hours = (n / 60).toFixed(1)
  const label = n >= 900 ? `last ~${hours}h · ${n} bars` : `last ${n} bars (available history)`
  return { slice, n, label }
}

export function analyzeChart(bars: CandleLike[], liveAnalysis: any | null, prediction: any | null): AiInsight | null {
  if (!bars.length) return null
  // Use stable slice without last jittered bar for stable confidence
  const stableForAI = bars.length > 10 ? bars.slice(0, -1) : bars
  const { slice: windowBars, n: windowN, label: windowLabel } = threeDayWindow(stableForAI)
  const last = stableForAI[stableForAI.length-1] ?? bars[bars.length-1]
  const threeDayHigh = windowBars.length ? Math.max(...windowBars.map(b=>b.high)) : null
  const threeDayLow = windowBars.length ? Math.min(...windowBars.map(b=>b.low)) : null
  // Use lookback based on available history
  const levelsRaw = pivotLevels(stableForAI, Math.min(400, Math.max(70, Math.floor(windowBars.length * 0.35))))
  const trend = trendLine(windowBars, Math.min(200, Math.max(34, Math.floor(windowBars.length * 0.08))))
  // filter levels to be on correct side of price (support below, resistance above) and sorted
  const priceTmp = liveAnalysis?.price != null ? Math.round(liveAnalysis.price * 100000) : last.close
  const levelsFiltered = levelsRaw.filter(l => (l.kind === 'support' ? l.price < priceTmp : l.price > priceTmp))
  const levels = (levelsFiltered.length ? levelsFiltered : levelsRaw).sort((a,b)=>a.price-b.price)
  const rsi = liveAnalysis?.rsi ?? null
  const sentiment = liveAnalysis?.sentiment || 'UNKNOWN'
  const vol = liveAnalysis?.volatility_regime || liveAnalysis?.volatility || 'UNKNOWN'
  // price points already in data points (e.g., 108524 = 1.08524)
  const price = liveAnalysis?.price != null ? Math.round(liveAnalysis.price * 100000) : last.close

  let biasScore = 0
  if (trend.kind==='uptrend') biasScore+=2
  if (trend.kind==='downtrend') biasScore-=2
  if (rsi != null) {
    if (rsi > 58) biasScore+=1
    if (rsi < 42) biasScore-=1
    if (rsi > 68) biasScore-=1
    if (rsi < 32) biasScore+=1
  }
  if (sentiment==='BULLISH') biasScore+=1
  if (sentiment==='BEARISH') biasScore-=1
  if (prediction?.direction==='UP' || prediction?.signal==='BUY') biasScore+=1.2
  if (prediction?.direction==='DOWN' || prediction?.signal==='SELL') biasScore-=1.2

  const bias: AiInsight['bias'] = biasScore>=1 ? 'BULLISH' : biasScore<=-1 ? 'BEARISH' : 'NEUTRAL'
  const confidence = Math.min(92, Math.max(38, 55 + Math.abs(biasScore)*8 + (prediction?.confidence ? prediction.confidence*0.15:0)))
  const nearestSupport = levels.filter(l=>l.kind==='support').sort((a,b)=> Math.abs(price - a.price) - Math.abs(price - b.price))[0]
  const nearestRes = levels.filter(l=>l.kind==='resistance').sort((a,b)=> Math.abs(price - a.price) - Math.abs(price - b.price))[0]

  const fmt = (pts:number) => (pts/100000).toFixed(5)
  const reasoning: string[] = []
  reasoning.push(`AI read: ${windowLabel} analyzed — context ending now.`)
  if (threeDayHigh != null && threeDayLow != null) {
    const range = threeDayHigh - threeDayLow
    reasoning.push(`Range ${fmt(threeDayLow)} → ${fmt(threeDayHigh)} (${range} pts, ${(range/10).toFixed(1)} pips).`)
  }
  if (trend.kind==='uptrend') reasoning.push(`Uptrend intact (slope +${trend.slope.toFixed(2)} over ${Math.min(200, windowBars.length)} bars).`)
  else if (trend.kind==='downtrend') reasoning.push(`Downtrend pressure (slope ${trend.slope.toFixed(2)} over ${Math.min(200, windowBars.length)} bars).`)
  else reasoning.push('Range / consolidation — no strong directional slope in window.')

  if (rsi != null) {
    if (rsi>60) reasoning.push(`RSI ${rsi.toFixed(1)} leans bullish but near overbought.`)
    else if (rsi<40) reasoning.push(`RSI ${rsi.toFixed(1)} leans bearish, watch for reversal.`)
    else reasoning.push(`RSI ${rsi.toFixed(1)} neutral — momentum balanced.`)
  } else {
    reasoning.push('RSI unavailable — using price structure only.')
  }

  if (nearestSupport && nearestRes) {
    reasoning.push(`Key zone ${fmt(nearestSupport.price)} support ↔ ${fmt(nearestRes.price)} resistance.`)
  } else if (nearestSupport) {
    reasoning.push(`Next support around ${fmt(nearestSupport.price)} (${nearestSupport.touchCount} touches).`)
  } else if (nearestRes) {
    reasoning.push(`Next resistance around ${fmt(nearestRes.price)} (${nearestRes.touchCount} touches).`)
  }

  if (vol==='HIGH') reasoning.push('High volatility — expect wider swings, tighten risk.')
  if (prediction) reasoning.push(`Model live signal: ${prediction.direction||prediction.signal} ${prediction.duration||prediction.duration_minutes}m (conf ${prediction.confidence||Math.round((prediction.up_probability||0.5)*100)}%).`)
  else reasoning.push('No directional model signal at this minute — abstaining is risk control.')

  let headline = ''
  let suggestion = ''
  if (bias==='BULLISH') {
    headline = 'AI reads bullish continuation'
    suggestion = nearestRes ? `Watch break above ${fmt(nearestRes.price)}; failure back to ${nearestSupport ? fmt(nearestSupport.price) : ''} invalidates.` : 'Hold long bias while trend holds; trail below recent swing low.'
  } else if (bias==='BEARISH') {
    headline = 'AI reads bearish pressure'
    suggestion = nearestSupport ? `Break below ${fmt(nearestSupport.price)} opens downside; reclaim flips bias.` : 'Short bias intact; respect counter-trend bounce to resistance.'
  } else {
    headline = 'AI reads balanced / waiting'
    suggestion = 'Range tactics: fade extremes, wait for validated breakout with model confirmation.'
  }

  const highTouch = threeDayHigh != null ? fmt(threeDayHigh) : '—'
  const lowTouch = threeDayLow != null ? fmt(threeDayLow) : '—'
  return {
    bias, confidence: Math.round(confidence),
    headline, reasoning, levels, trend, suggestion,
    live: { rsi: rsi as any, sentiment, volatility: vol, price },
    meta: { windowBars: windowN, windowLabel, threeDayHigh, threeDayLow, highTouch, lowTouch }
  }
}

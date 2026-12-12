/**
 * AiAnalyst — interprets live candles + live analysis + predictions to auto-draw and explain
 * No external AI call required; deterministic technicals derived from past candles.
 * Produces trendLines, sr levels, and human summary so UI can "read" the chart.
 */
export type CandleLike = { open: number; high: number; low: number; close: number; index: number; time: number }

type SLevel = { price: number; strength: number; kind: 'support' | 'resistance'; touchCount: number }
type TLine = { x1: number; y1: number; x2: number; y2: number; slope: number; kind: 'uptrend' | 'downtrend' | 'range' }

export type AiInsight = {
  bias: 'BULLISH' | 'BEARISH' | 'NEUTRAL'
  confidence: number // 0-100
  headline: string
  reasoning: string[]
  levels: SLevel[]
  trend: TLine
  suggestion: string
  live: { rsi: number | null; sentiment: string; volatility: string; price: number | null }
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
  // cluster pivots within 6 points (~0.6 pip)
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
  // keep top 2 of each
  const sup = clustered.filter(c => c.kind === 'support').sort((a,b)=>b.strength-a.strength).slice(0,2)
  const res = clustered.filter(c => c.kind === 'resistance').sort((a,b)=>b.strength-a.strength).slice(0,2)
  return [...sup, ...res].sort((a,b)=>a.price-b.price)
}

function trendLine(bars: CandleLike[]): TLine {
  const n = Math.min(34, bars.length)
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
  // map to positional index within the visible bars (0..bars.length-1)
  const total = bars.length
  const startPos = total - n
  const endPos = total - 1
  return { x1: startPos, y1: Math.round(y1), x2: endPos, y2: Math.round(y2), slope, kind }
}

export function analyzeChart(bars: CandleLike[], liveAnalysis: any | null, prediction: any | null): AiInsight | null {
  if (!bars.length) return null
  const last = bars[bars.length-1]
  const levels = pivotLevels(bars, 70)
  const trend = trendLine(bars)
  const rsi = liveAnalysis?.rsi ?? null
  const sentiment = liveAnalysis?.sentiment || 'UNKNOWN'
  const vol = liveAnalysis?.volatility_regime || liveAnalysis?.volatility || 'UNKNOWN'
  const price = liveAnalysis?.price != null ? Math.round(liveAnalysis.price*10000) : last.close

  // bias logic fusing trend + RSI + prediction direction
  let biasScore = 0
  if (trend.kind==='uptrend') biasScore+=2
  if (trend.kind==='downtrend') biasScore-=2
  if (rsi != null) {
    if (rsi > 58) biasScore+=1
    if (rsi < 42) biasScore-=1
    if (rsi > 68) biasScore-=1 // overbought fade
    if (rsi < 32) biasScore+=1 // oversold bounce
  }
  if (sentiment==='BULLISH') biasScore+=1
  if (sentiment==='BEARISH') biasScore-=1
  if (prediction?.direction==='UP' || prediction?.signal==='BUY') biasScore+=1.2
  if (prediction?.direction==='DOWN' || prediction?.signal==='SELL') biasScore-=1.2

  const bias: AiInsight['bias'] = biasScore>=1 ? 'BULLISH' : biasScore<=-1 ? 'BEARISH' : 'NEUTRAL'
  const confidence = Math.min(92, Math.max(38, 55 + Math.abs(biasScore)*8 + (prediction?.confidence ? prediction.confidence*0.15:0)))
  const nearestSupport = levels.filter(l=>l.kind==='support').sort((a,b)=> Math.abs(price - a.price) - Math.abs(price - b.price))[0]
  const nearestRes = levels.filter(l=>l.kind==='resistance').sort((a,b)=> Math.abs(price - a.price) - Math.abs(price - b.price))[0]

  const reasoning: string[] = []
  if (trend.kind==='uptrend') reasoning.push(`Uptrend intact (slope +${trend.slope.toFixed(2)} over last 34 bars).`)
  else if (trend.kind==='downtrend') reasoning.push(`Downtrend pressure (slope ${trend.slope.toFixed(2)}).`)
  else reasoning.push('Range / consolidation — no strong directional slope.')

  if (rsi != null) {
    if (rsi>60) reasoning.push(`RSI ${rsi.toFixed(1)} leans bullish but near overbought.`)
    else if (rsi<40) reasoning.push(`RSI ${rsi.toFixed(1)} leans bearish, watch for reversal.`)
    else reasoning.push(`RSI ${rsi.toFixed(1)} neutral — momentum balanced.`)
  } else {
    reasoning.push('RSI unavailable — using price structure only.')
  }

  if (nearestSupport && nearestRes) {
    reasoning.push(`Key zone ${ (nearestSupport.price/10000).toFixed(5)} support ↔ ${ (nearestRes.price/10000).toFixed(5)} resistance.`)
  } else if (nearestSupport) {
    reasoning.push(`Next support around ${(nearestSupport.price/10000).toFixed(5)} (${nearestSupport.touchCount} touches).`)
  } else if (nearestRes) {
    reasoning.push(`Next resistance around ${(nearestRes.price/10000).toFixed(5)} (${nearestRes.touchCount} touches).`)
  }

  if (vol==='HIGH') reasoning.push('High volatility — expect wider swings, tighten risk.')
  if (prediction) reasoning.push(`Model live signal: ${prediction.direction||prediction.signal} ${prediction.duration||prediction.duration_minutes}m (conf ${prediction.confidence||Math.round((prediction.up_probability||0.5)*100)}%).`)
  else reasoning.push('No directional model signal at this minute — abstaining is risk control.')

  let headline = ''
  let suggestion = ''
  if (bias==='BULLISH') {
    headline = 'AI reads bullish continuation'
    suggestion = nearestRes ? `Watch break above ${(nearestRes.price/10000).toFixed(5)}; failure back to ${(nearestSupport?.price ?? price)/10000>0?(nearestSupport!.price/10000).toFixed(5):''} invalidates.` : 'Hold long bias while trend holds; trail below recent swing low.'
  } else if (bias==='BEARISH') {
    headline = 'AI reads bearish pressure'
    suggestion = nearestSupport ? `Break below ${(nearestSupport.price/10000).toFixed(5)} opens downside; reclaim flips bias.` : 'Short bias intact; respect counter-trend bounce to resistance.'
  } else {
    headline = 'AI reads balanced / waiting'
    suggestion = 'Range tactics: fade extremes, wait for validated breakout with model confirmation.'
  }

  return {
    bias, confidence: Math.round(confidence),
    headline, reasoning, levels, trend, suggestion,
    live: { rsi: rsi as any, sentiment, volatility: vol, price }
  }
}

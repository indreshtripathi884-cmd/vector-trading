# Pine Script Starter — ADR + Candle-2 marker (TradingView)

> TradingView → Pine Editor me paste karo → "Add to chart". Ye sirf **visual aid** hai; signals ka backtest khud karo.

```pinescript
//@version=5
indicator("ADR + Candle2 + EQ (Skill pack)", overlay=true)

// ---------- ADR ----------
adrLen = input.int(3, "ADR days", minval=1)
adrVal = ta.sma(high - low, adrLen)
todayRange = high - low
usedPct = todayRange / adrVal * 100

plot(adrVal, "ADR", color=color.new(color.orange, 0), linewidth=2)
var label adrLbl = na
label.delete(adrLbl)
adrLbl := label.new(bar_index, high, "ADR: " + str.tostring(adrVal, "#.##") + " | Used: " + str.tostring(usedPct, "#") + "%", style=label.style_label_down, color=usedPct > 70 ? color.red : color.green, textcolor=color.white)

// ---------- Candle 2 detection (sweep + close back) ----------
prevH = high[1]
prevL = low[1]
sweptLow  = low  < prevL and close > prevL
sweptHigh = high > prevH and close < prevH

plotshape(sweptLow,  "C2 bull", shape.triangleup,   location.belowbar, color.new(color.green, 0), size=size.tiny)
plotshape(sweptHigh, "C2 bear", shape.triangledown, location.abovebar, color.new(color.red, 0), size=size.tiny)

// ---------- EQ (50%) level of last C2 candle ----------
var float eqLevel = na
if sweptLow or sweptHigh
    eqLevel := (high + low) / 2
plot(eqLevel, "C2 EQ", color=color.new(color.blue, 40), style=plot.style_linebr)

// ---------- Session window (EST) ----------
tz = "America/New_York"
inWindow = not na(time(timeframe.period, "0930-1100", tz))
bgcolor(inWindow ? color.new(color.blue, 92) : na, title="NY entry window")
```

**Aage khud jodna hai:**
1. CISD detection (close over origin of the sweep leg)
2. FVG boxes (3-candle imbalance)
3. Session range high/low (04:00-09:00 EST)
4. Alerts (ek hi alert: "checklist ready")

**Warning:** indicator se trade na lo — pehle 100 trades **manual** karo.

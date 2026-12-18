"""Vendored skill definitions — was /tmp/per_skill_per_month_2025.py, now committed. No exec(), no /tmp dependency."""
def compute_indicators(rows):
    closes=[c for _,_,_,_,c in rows]; n=len(closes)
    ema20=[None]*n; k=2/21
    for i in range(n):
        if i<19: continue
        if i==19: ema20[i]=sum(closes[i-19:i+1])/20
        else: ema20[i]=closes[i]*k + ema20[i-1]*(1-k)
    ema200=[None]*n; k200=2/201
    for i in range(n):
        if i<199: continue
        if i==199: ema200[i]=sum(closes[i-199:i+1])/200
        else: ema200[i]=closes[i]*k200 + ema200[i-1]*(1-k200)
    gains=[]; losses=[]
    for i in range(1,n):
        d=closes[i]-closes[i-1]
        gains.append(max(d,0)); losses.append(max(-d,0))
    rsi=[None]*n
    for i in range(14,n):
        avg_g=sum(gains[i-14:i])/14; avg_l=sum(losses[i-14:i])/14
        if avg_l==0: rsi[i]=100
        else: rs=avg_g/avg_l; rsi[i]=100-100/(1+rs)
    tr=[0]*n
    for i in range(1,n):
        h=rows[i][2]; l=rows[i][3]; pc=rows[i-1][4]
        tr[i]=max(h-l, abs(h-pc), abs(l-pc))
    atr=[None]*n
    for i in range(14,n): atr[i]=sum(tr[i-13:i+1])/14
    return ema20, ema200, rsi, atr

def s_pybroker(rows, idx, ema20, rsi, atr, ema200):
    e=ema20[idx]; r=rsi[idx]
    if r is None or e is None: return None
    _,o,h,l,c=rows[idx]
    if r < 35 and c > e: return "UP"
    if r > 65 and c < e: return "DOWN"
    if idx>5 and e > rows[idx-5][4] and r and r>52: return "UP"
    if idx>5 and e < rows[idx-5][4] and r and r<48: return "DOWN"
    return None
def s_fxscanner(rows, idx, ema20, rsi, atr, ema200):
    r=rsi[idx]
    _,o,h,l,c=rows[idx]; rng=h-l if h!=l else 0.00001
    body=abs(c-o)/rng; uw=(h-max(o,c))/rng; lw=(min(o,c)-l)/rng
    if r is None: return None
    if body>0.55 and lw>0.3 and r<40: return "UP"
    if body>0.55 and uw>0.3 and r>60: return "DOWN"
    return None
def s_fxrisk(rows, idx, ema20, rsi, atr, ema200):
    e=ema20[idx]; r=rsi[idx]
    if r is None or e is None: return None
    _,o,h,l,c=rows[idx]; rng=h-l if h!=l else 0.00001; dist=(c-e)/rng
    if dist < -0.5 and r<45: return "UP"
    if dist > 0.5 and r>55: return "DOWN"
    return None
def s_skill34(rows, idx, ema20, rsi, atr, ema200):
    r=rsi[idx]
    _,o,h,l,c=rows[idx]; rng=h-l if h!=l else 0.00001
    body=abs(c-o)/rng; wick_top=(h-max(o,c))/rng; wick_bot=(min(o,c)-l)/rng
    if r is None: return None
    if wick_bot>0.4 and body>0.5 and r<45: return "UP"
    if wick_top>0.4 and body>0.5 and r>55: return "DOWN"
    if body>0.6 and c>h-0.3*rng and r<50: return "UP"
    if body>0.6 and c<l+0.3*rng and r>50: return "DOWN"
    return None
def s_trader_exit(rows, idx, ema20, rsi, atr, ema200):
    if atr[idx] is None: return None
    _,o,h,l,c=rows[idx]; atrv=atr[idx]
    if idx<20: return None
    recent_high=max(rows[j][2] for j in range(idx-20, idx))
    recent_low=min(rows[j][3] for j in range(idx-20, idx))
    if c > recent_high + 0.2*atrv: return "UP"
    if c < recent_low - 0.2*atrv: return "DOWN"
    return None
def s_fine_tune(rows, idx, ema20, rsi, atr, ema200):
    r=rsi[idx]
    if r is None or atr[idx] is None: return None
    _,o,h,l,c=rows[idx]; rng=h-l if h!=l else 0.00001; body=abs(c-o)/rng
    vals=[x for x in atr[max(0,idx-20):idx+1] if x is not None]
    avg_atr=sum(vals)/len(vals) if vals else atr[idx]
    if atr[idx] > avg_atr*1.2 and body>0.6:
        if c>o and r<55: return "UP"
        if c<o and r>45: return "DOWN"
    return None
def s_trader_broker(rows, idx, ema20, rsi, atr, ema200):
    if ema200[idx] is None: return None
    _,o,h,l,c=rows[idx]
    if c > ema200[idx] and ema20[idx] and ema20[idx] > ema200[idx]: return "UP"
    if c < ema200[idx] and ema20[idx] and ema20[idx] < ema200[idx]: return "DOWN"
    return None
def s_trader_timemachine(rows, idx, ema20, rsi, atr, ema200):
    _,o,h,l,c=rows[idx]
    if idx<10: return None
    if idx>=len(atr) or atr[idx] is None: return None
    closes=[rows[j][4] for j in range(idx-3, idx+1)]
    if closes[-1] > closes[0] + 0.5*(atr[idx] if atr[idx] else 0.0002): return "UP"
    if closes[-1] < closes[0] - 0.5*(atr[idx] if atr[idx] else 0.0002): return "DOWN"
    return None
def s_trader_journal(rows, idx, ema20, rsi, atr, ema200):
    r=rsi[idx]
    if r is None or idx<10: return None
    vals=[x for x in rsi[max(0,idx-10):idx] if x is not None]
    if not vals: return None
    recent_rsi_max=max(vals); recent_rsi_min=min(vals)
    _,o,h,l,c=rows[idx]
    if c > max(rows[j][4] for j in range(idx-10, idx)) and r < recent_rsi_max -5: return "DOWN"
    if c < min(rows[j][4] for j in range(idx-10, idx)) and r > recent_rsi_min +5: return "UP"
    return None

skill_pool={"pybroker-indicator-creator": s_pybroker,"fx-scanner": s_fxscanner,"fx-risk": s_fxrisk,"skill-34": s_skill34,"trader-exit": s_trader_exit,"fine-tune": s_fine_tune,"trader-broker": s_trader_broker,"trader-timemachine": s_trader_timemachine,"trader-journal": s_trader_journal}

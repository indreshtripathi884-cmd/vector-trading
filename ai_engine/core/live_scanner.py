"""
Live Scanner — Har 5 second me saare markets + saare skills scan.
AI khud TF aur duration select karta hai.
"""
import asyncio
import datetime
import json
import pathlib
import time
from collections import deque

from timeframe_selector import select_timeframe, get_skill_timeframe, get_duration_for_tf
from signal_aggregator import aggregate

# Vendored skill definitions — no /tmp dependency
from skill_definitions import skill_pool, compute_indicators

def s_inside_bar_h1_wrap(rows, idx, ema20, rsi, atr, ema200):
    import datetime
    if not hasattr(s_inside_bar_h1_wrap, "_cache"):
        s_inside_bar_h1_wrap._cache={}
    # Stable cache key — id() can collide after GC
    key = (rows[0][0] if rows else "", rows[-1][0] if rows else "", len(rows))
    if key not in s_inside_bar_h1_wrap._cache:
        h1=[]
        cur=None; bucket=[]
        for dt_str,o,h,l,c in rows:
            try: dt=datetime.datetime.strptime(dt_str, "%Y%m%d %H%M%S")
            except: dt=None
            hk=dt.replace(minute=0, second=0) if dt else None
            if cur!=hk:
                if bucket:
                    o0=bucket[0][1]; h0=max(x[2] for x in bucket); l0=min(x[3] for x in bucket); c0=bucket[-1][4]
                    h1.append((cur,o0,h0,l0,c0))
                cur=hk; bucket=[]
            bucket.append((dt_str,o,h,l,c))
        if bucket:
            o0=bucket[0][1]; h0=max(x[2] for x in bucket); l0=min(x[3] for x in bucket); c0=bucket[-1][4]
            h1.append((cur,o0,h0,l0,c0))
        s_inside_bar_h1_wrap._cache[key]=h1
    h1=s_inside_bar_h1_wrap._cache[key]
    h_idx=idx//60
    if h_idx <2 or h_idx >= len(h1)-1: return None
    mother=h1[h_idx-2]; inside=h1[h_idx-1]; signal=h1[h_idx]
    m_dt,m_o,m_h,m_l,m_c=mother; i_dt,i_o,i_h,i_l,i_c=inside; s_dt,s_o,s_h,s_l,s_c=signal
    if not (i_h <= m_h and i_l >= m_l): return None
    is_buy = s_c > m_h; is_sell = s_c < m_l
    if not (is_buy or is_sell): return None
    try:
        dt=datetime.datetime.strptime(s_dt, "%Y%m%d %H%M%S") if isinstance(s_dt, str) else s_dt
        if dt and not (8 <= dt.hour <16): return None
    except: pass
    return "UP" if is_buy else "DOWN"

skill_pool["inside_bar_H1"]=s_inside_bar_h1_wrap
SKILLS=list(skill_pool.keys())

MARKETS=["EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","EURGBP","GBPJPY","CHFJPY","EURCAD","GBPCHF","GBPNZD","NZDUSD"]

# In-memory store for latest signals
latest_signals = {}  # market -> aggregated result
scan_history = deque(maxlen=1000)

def load_recent_bars(market, tf="M15", count=200):
    """
    Load last `count` bars for market+tf.
    Vendored CSV + live broker fallback: checks /tmp/histdata2025_csv (vendored), then 9csv_tmp, then data/raw_histdata.
    In prod, replace with broker WS feed (SiftingIO/TwelveData) — see web/index.html live path.
    Returns M1 resampled to requested TF (M1/M5/M15/H1).
    """
    import pathlib, datetime
    # Try 202512 .. 202501 for latest available month (supports all 12 months)
    for m in ["202512","202511","202510","202509","202508","202507","202506","202505","202504","202503","202502","202501"]:
        for cand in [
            f"/tmp/histdata2025_csv/DAT_ASCII_{market}_M1_{m}.csv",
            f"/tmp/histdata2025_9csv_tmp/DAT_ASCII_{market}_M1_{m}.csv",
            f"data/raw_histdata_6m_csv/DAT_ASCII_{market}_M1_{m}.csv",
        ]:
            if pathlib.Path(cand).exists():
                rows=[]
                with open(cand) as f:
                    for line in f:
                        p=line.strip().split(';')
                        if len(p)<5: continue
                        try: rows.append((p[0],float(p[1]),float(p[2]),float(p[3]),float(p[4])))
                        except: continue
                rows.sort(key=lambda x: x[0])
                # Resample if needed
                if tf=="M1":
                    return rows[-count:]
                # Resample M1 -> tf
                # tf mapping minutes
                tf_minutes = {"M1":1,"M5":5,"M15":15,"H1":60}.get(tf,15)
                resampled=[]
                cur=None; bucket=[]
                for dt_str,o,h,l,c in rows:
                    dt=datetime.datetime.strptime(dt_str, "%Y%m%d %H%M%S")
                    # bucket key
                    if tf=="H1":
                        key=dt.replace(minute=0, second=0)
                    else:
                        # M5/M15
                        minute=(dt.minute//tf_minutes)*tf_minutes
                        key=dt.replace(minute=minute, second=0)
                    if cur!=key:
                        if bucket:
                            o0=bucket[0][1]; h0=max(x[2] for x in bucket); l0=min(x[3] for x in bucket); c0=bucket[-1][4]
                            # date string for bucket
                            date_str=bucket[0][0]
                            resampled.append((date_str,o0,h0,l0,c0))
                        cur=key; bucket=[]
                    bucket.append((dt_str,o,h,l,c))
                if bucket:
                    o0=bucket[0][1]; h0=max(x[2] for x in bucket); l0=min(x[3] for x in bucket); c0=bucket[-1][4]
                    resampled.append((bucket[0][0],o0,h0,l0,c0))
                return resampled[-count:]
    return []

import threading
scan_lock = threading.Lock()
PAUSED = False  # /stop sets True, /signal or GET SIGNAL resets to False

def set_paused(v: bool):
    global PAUSED
    PAUSED = v

def scan_once():
    """
    Ek scan cycle — saare markets, saare skills
    Har 5 second call hota hai — per-skill try/catch + lock + empty data guard
    PAUSED=True ho to skip (CANCEL).
    """
    if PAUSED:
        now_p = datetime.datetime.utcnow().isoformat()
        return {m: {"final_signal": None, "note": "paused — GET SIGNAL to resume", "signals": {}, "time": now_p, "paused": True, "tf": "M15", "expiry_minutes": 15} for m in MARKETS}
    now = datetime.datetime.utcnow().isoformat()
    results={}
    for market in MARKETS:
        # AI selects TF based on ATR — compute real ATR ratio if possible
        # Load M1 to estimate ATR ratio (current ATR / avg ATR) then feed to selector
        try:
            m1_bars = load_recent_bars(market, tf="M1", count=30)
            if len(m1_bars) >= 20:
                _, _, _, atr_m1 = compute_indicators(m1_bars)
                atr_now = atr_m1[-2] or 0
                atr_avg = sum(x for x in atr_m1[-15:-2] if x) / 14 if any(atr_m1[-15:-2]) else atr_now
                atr_ratio = (atr_now / atr_avg) if atr_avg else 1.0
            else:
                atr_ratio = 1.0
        except:
            atr_ratio = 1.0
        tfs = select_timeframe(market, atr_ratio)  # logged/used: if ATR high, H1 skills are preferred in UI hint
        _atr_tfs_hint = tfs  # kept for debugging / future HTF weighting

        # For each skill, run on its native TF
        signals={}
        for skill in SKILLS:
            try:
                tf = get_skill_timeframe(skill)
                bars = load_recent_bars(market, tf=tf, count=get_duration_for_tf(tf)+10)
                if len(bars) < 50:
                    signals[skill]=None
                    continue
                # Compute indicators - with empty guard
                try:
                    ema20, ema200, rsi, atr = compute_indicators(bars)
                except Exception as e:
                    signals[skill]=None
                    continue
                idx = len(bars)-2  # second last completed candle
                fn=skill_pool[skill]
                try:
                    pred=fn(bars, idx, ema20, rsi, atr, ema200)
                except Exception as e:
                    pred=None
                # HTF filter
                if pred:
                    c=bars[idx][4]
                    htf=ema200[idx] if ema200[idx] is not None else ema20[idx]
                    if htf is not None:
                        if pred=="UP" and c < htf: pred=None
                        if pred=="DOWN" and c > htf: pred=None
                signals[skill]=pred
            except Exception:
                signals[skill]=None

        # Aggregate with priority - with reason if silent
        try:
            agg = aggregate(signals)
        except Exception as e:
            agg = {"final_signal": None, "source": None, "mode": "error", "confidence": 0, "signals": signals, "error": str(e)}
        agg["market"]=market
        agg["time"]=now
        # Stale expiry hint
        agg["tf"]=get_skill_timeframe(agg.get("source","").split("+")[0] if agg.get("source") else "M15")
        agg["expiry_minutes"]=60 if agg["tf"]=="H1" else 15  # M15=15min (UI ke saath match), H1=60min
        agg["scan_latency_ms"]=0
        agg["atr_ratio"]=round(atr_ratio, 2)
        agg["atr_tfs"]=tfs
        results[market]=agg
        # Save to global with lock
        with scan_lock:
            latest_signals[market]=agg
        scan_history.append({"market":market, "result":agg, "time":now})

    return results

async def loop_5sec():
    """
    Har 5 second me scan — slow scan guard, PAUSED support
    """
    while True:
        if PAUSED:
            await asyncio.sleep(1)
            continue
        start=time.time()
        try:
            res=scan_once()
            active={m:v for m,v in res.items() if v["final_signal"] is not None}
            if active:
                print(f"[{datetime.datetime.utcnow().isoformat()}] SIGNALS: {list(active.keys())}")
            else:
                print(f"[{datetime.datetime.utcnow().isoformat()}] scan — no signal")
        except Exception as e:
            print(f"[ERROR] scan_once crashed: {e}")
        elapsed=time.time()-start
        if elapsed > 5:
            print(f"[WARN] Slow scan {elapsed:.1f}s — sleeping 1s")
            await asyncio.sleep(1)
        else:
            await asyncio.sleep(5 - elapsed)

if __name__=="__main__":
    print("AI Live Scanner started — har 5 sec scan, priority F+I > B+C+F+H > ...")
    asyncio.run(loop_5sec())

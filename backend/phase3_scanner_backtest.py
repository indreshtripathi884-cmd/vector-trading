"""
Phase 3 — Scanner + Backtest + Rotational (pybroker/trader-* fusion)
Fuses fx-scanner, trader-scanner, pybroker-strategy-creator for Q-Bot.
"""
from __future__ import annotations
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from typing import Dict, List, Any

# --- Scanner: replicates fx-scanner daily setups + trader-scanner ORB ---
def wilder_rsi(closes: List[float], period: int = 14) -> List[float | None]:
    out: List[float | None] = [None]*len(closes)
    if len(closes) <= period: return out
    gains = [max(0, closes[i]-closes[i-1]) for i in range(1, period+1)]
    losses = [max(0, closes[i-1]-closes[i]) for i in range(1, period+1)]
    ag = sum(gains)/period; al = sum(losses)/period
    out[period] = 100.0 if al==0 else 100 - (100/(1+ag/al))
    for i in range(period+1, len(closes)):
        chg = closes[i]-closes[i-1]
        ag = (ag*(period-1)+max(0, chg))/period
        al = (al*(period-1)+max(0, -chg))/period
        out[i] = 100 - (100/(1+ag/al)) if al else 100
    return out

def scan_symbol(df_1d: pd.DataFrame, df_5m: pd.DataFrame, symbol: str) -> List[Dict[str, Any]]:
    """Scan one symbol for daily + ORB setups"""
    hits=[]
    if len(df_1d) >= 22:
        closes = df_1d["close"].tolist()
        last = closes[-1]
        # 20d breakout
        if last > max(closes[-21:-1]):
            hits.append({"setup":"breakout_20d","side":"long","tf":"1D","score":8})
        if last < min(closes[-21:-1]):
            hits.append({"setup":"breakdown_20d","side":"short","tf":"1D","score":8})
        # MA20 reclaim
        ma20 = sum(closes[-20:])/20; ma20_prev = sum(closes[-21:-1])/20
        if closes[-2] < ma20_prev and last > ma20:
            hits.append({"setup":"reclaim_ma20","side":"long","tf":"1D","score":6})
        if closes[-2] > ma20_prev and last < ma20:
            hits.append({"setup":"lose_ma20","side":"short","tf":"1D","score":6})
        # RSI
        rsi = wilder_rsi(closes)[-1]
        if rsi is not None:
            if rsi < 30: hits.append({"setup":"oversold","side":"long","tf":"1D","rsi":round(rsi,1),"score":5})
            if rsi > 70: hits.append({"setup":"overbought","side":"short","tf":"1D","rsi":round(rsi,1),"score":5})
    # ORB on 5m (London session 07:00-08:00 UTC as example)
    if len(df_5m) >= 30:
        # Take first 12 bars of day as ORB (1h)
        today = df_5m.tail(100)
        orb_high = today["high"].iloc[-30:-18].max() if len(today)>=30 else None
        orb_low = today["low"].iloc[-30:-18].min() if len(today)>=30 else None
        last_close = df_5m["close"].iloc[-1]
        if orb_high and last_close > orb_high:
            hits.append({"setup":"london_breakout","side":"long","tf":"5m","level":orb_high,"score":7})
        if orb_low and last_close < orb_low:
            hits.append({"setup":"london_breakdown","side":"short","tf":"5m","level":orb_low,"score":7})
    return hits

def rank_symbols(scan_results: Dict[str, List[Dict]]) -> List[Dict[str, Any]]:
    """Rotational ranking — pybroker-rotational-trading logic: rank by score"""
    ranked=[]
    for sym, hits in scan_results.items():
        total_score = sum(h.get("score",0) for h in hits)
        # confluence bonus if multiple setups align same side
        longs = [h for h in hits if h["side"]=="long"]
        shorts = [h for h in hits if h["side"]=="short"]
        side = "long" if sum(s["score"] for s in longs) > sum(s["score"] for s in shorts) else ("short" if shorts else "neutral")
        ranked.append({"symbol": sym, "total_score": total_score, "side": side, "hit_count": len(hits), "top_setup": hits[0]["setup"] if hits else None})
    ranked.sort(key=lambda x: x["total_score"], reverse=True)
    for i, r in enumerate(ranked):
        r["rank"] = i+1
        r["rotation_signal"] = "HOLD_TOP" if i==0 and r["total_score"]>=10 else ("WATCH" if r["total_score"]>=5 else "SKIP")
    return ranked

# --- Backtest: lightweight walk-forward mimicking trader-backtest + pybroker ---
def backtest_simple(df: pd.DataFrame, setups: List[Dict], hold_bars: int = 20, sl_pct: float = 0.005) -> Dict[str, Any]:
    """
    Vectorized backtest: enter on setup bar, hold N bars, SL/TP logic.
    Returns metrics_df-like structure.
    """
    if len(df) < 50 or not setups:
        return {"trade_count":0, "win_rate":0, "profit_factor":0, "max_dd":0, "note":"Not enough data or no setups"}
    
    # Determine bias from setups
    long_score = sum(s["score"] for s in setups if s["side"]=="long")
    short_score = sum(s["score"] for s in setups if s["side"]=="short")
    side = "long" if long_score > short_score else "short"
    
    # Simulate trades: enter at every 20th bar where setup would have fired (simplified)
    trades=[]
    equity=[10000]
    for i in range(30, len(df)-hold_bars, 25):
        entry = df["close"].iloc[i]
        # synthetic SL/TP
        sl = entry * (1 - sl_pct) if side=="long" else entry * (1 + sl_pct)
        tp = entry * (1 + sl_pct*1.5) if side=="long" else entry * (1 - sl_pct*1.5)
        exit_price = df["close"].iloc[i+hold_bars]
        # Check if SL hit intra-trade
        window = df.iloc[i+1:i+hold_bars+1]
        if side=="long":
            if (window["low"] <= sl).any():
                exit_price = sl
                pnl = -sl_pct
            elif (window["high"] >= tp).any():
                exit_price = tp
                pnl = sl_pct*1.5
            else:
                pnl = (exit_price - entry)/entry
        else:
            if (window["high"] >= sl).any():
                exit_price = sl
                pnl = -sl_pct
            elif (window["low"] <= tp).any():
                exit_price = tp
                pnl = sl_pct*1.5
            else:
                pnl = (entry - exit_price)/entry
        
        # size 0.25% risk
        risk_amt = equity[-1] * 0.0025
        # pnl in R
        r_mult = pnl / sl_pct
        dollar_pnl = risk_amt * (r_mult if r_mult>0 else r_mult)
        equity.append(equity[-1] + dollar_pnl)
        trades.append({"entry_idx": i, "side": side, "entry": entry, "exit": exit_price, "pnl_R": round(r_mult,2), "dollar_pnl": round(dollar_pnl,2), "win": r_mult>0})
    
    if not trades:
        return {"trade_count":0, "win_rate":0}
    
    wins = sum(1 for t in trades if t["win"])
    win_rate = wins/len(trades)
    gross_profit = sum(t["dollar_pnl"] for t in trades if t["win"])
    gross_loss = abs(sum(t["dollar_pnl"] for t in trades if not t["win"])) or 1
    pf = gross_profit / gross_loss if gross_loss else 0
    # max DD
    peak = equity[0]; mdd=0
    for eq in equity:
        if eq > peak: peak=eq
        dd = (peak - eq)/peak
        mdd = max(mdd, dd)
    
    return {
        "trade_count": len(trades),
        "win_rate": round(win_rate,3),
        "profit_factor": round(pf,2),
        "total_return": round((equity[-1]-equity[0])/equity[0],4),
        "max_drawdown": round(mdd,4),
        "final_equity": round(equity[-1],2),
        "avg_R": round(sum(t["pnl_R"] for t in trades)/len(trades),2),
        "trades": trades[:10],  # sample
        "equity_curve": equity[-20:]
    }

def orchestrate_phase3(symbols: List[str], candles: Dict[str, Dict[str, pd.DataFrame]]) -> Dict[str, Any]:
    """Full Phase 3 pipeline: scan -> rank -> backtest"""
    all_scans={}
    for sym in symbols:
        d = candles.get(sym, {})
        hits = scan_symbol(d.get("1D", pd.DataFrame()), d.get("5m", pd.DataFrame()), sym)
        all_scans[sym] = hits
    
    ranked = rank_symbols(all_scans)
    
    # Backtest top 2
    backtests={}
    for r in ranked[:2]:
        sym = r["symbol"]
        df = candles.get(sym, {}).get("1H", pd.DataFrame())
        if not df.empty:
            backtests[sym] = backtest_simple(df, all_scans[sym])
    
    return {
        "phase": "3 — Scanner + Backtest + Rotational",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "universe": symbols,
        "scans": all_scans,
        "ranked": ranked,
        "backtests": backtests,
        "note": "Paper backtest only — no live execution. Past performance is not indicative of future results."
    }

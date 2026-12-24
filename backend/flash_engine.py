"""
Flash Signal - Independent Repeated Candle Engine (Skill 20 only)
"""
from typing import List, Dict, Optional
from datetime import datetime, timezone
import hashlib

def candle_shape(c) -> str:
    body = abs(c["close"]-c["open"])/(c["high"]-c["low"]+1e-9)
    upper = (c["high"]-max(c["close"],c["open"]))/(c["high"]-c["low"]+1e-9)
    lower = (min(c["close"],c["open"])-c["low"])/(c["high"]-c["low"]+1e-9)
    dir = "U" if c["close"]>c["open"] else "D" if c["close"]<c["open"] else "F"
    return f"{dir}{int(body*10)}{int(upper*10)}{int(lower*10)}"

def formation_sig(candles: List[Dict], window=3) -> str:
    return "|".join(candle_shape(c) for c in candles[-window:])

def find_repeated(candles: List[Dict], lookback=200) -> Optional[Dict]:
    """
    Requires 20 historical examples, 19/20 agreement
    Returns Flash signal or None (normal to have no setup)
    """
    if len(candles) < lookback+20:
        return None
    current_sig = formation_sig(candles)
    matches=[]
    # Search history for same formation
    for i in range(len(candles)-lookback, 20, -1):
        hist_sig = formation_sig(candles[i-window:i] if 'window' in locals() else candles[max(0,i-3):i])
        # Actually use proper window
        hist_window = candles[i-3:i]
        if len(hist_window)<3:
            continue
        hist_sig = "|".join(candle_shape(c) for c in hist_window)
        if hist_sig == current_sig:
            # Check outcome of next candle
            if i < len(candles)-1:
                next_c = candles[i]
                curr = candles[i-1]
                outcome = 1 if next_c["close"] > curr["close"] else -1
                matches.append(outcome)
                if len(matches) >= 20:
                    break
    if len(matches) < 20:
        return None
    # Count agreement
    up = sum(1 for m in matches if m==1)
    down = sum(1 for m in matches if m==-1)
    agreement = max(up,down)/20*100
    if agreement < 95:  # 19/20 =95%
        return None
    direction = "UP" if up>down else "DOWN"
    votes = max(up,down)
    # Duration selection 1-30m based on historical agreement per duration
    # Simplified: choose 5m for now, real would test each duration
    return {
        "direction": direction,
        "votes": votes,
        "agreement": agreement,
        "duration": 5,  # would evaluate 1-30m
        "evidence": {"matches": matches[:5], "formation": current_sig}
    }


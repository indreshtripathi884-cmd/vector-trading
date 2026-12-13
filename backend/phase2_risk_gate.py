"""
Phase 2 — Forex Intraday Risk + Scanner + Risk Gate
Implements forex-intraday-risk SKILL.md rules as code.
Uses SMC Phase 1 output + Supabase candles to gate predictions.
"""
from __future__ import annotations
import pandas as pd
from datetime import datetime, timezone, time
from typing import Dict, Any

ALLOWED_PAIRS = {"EUR/USD", "GBP/USD", "USD/JPY"}
ACTIVE_SYMBOLS = {"EURUSD", "GBPUSD", "USDJPY"}

# forex-intraday-risk operating rules encoded
def check_phase2_gate(
    symbol: str,
    smc_result: Dict[str, Any],
    atr_1h: float | None,
    spread_pips: float | None,
    session: str = "london",
    daily_loss_pct: float = 0.0,
    trades_today: int = 0,
    account_equity: float = 10000,
) -> Dict[str, Any]:
    """
    Returns {"verdict": "PASS"|"BLOCK", "reasons": [], "warnings": [], "rr": ..., "setup_quality": ...}
    Mirrors fx-risk/check.py logic + forex-intraday-risk checklist.
    """
    reasons = []
    warnings = []
    
    # 1. Pair allowlist (rule 1)
    pair = symbol.replace("USD", "USD/") if "/" not in symbol else symbol
    # Normalize EURUSD -> EUR/USD
    if symbol in ACTIVE_SYMBOLS:
        map_sym = {"EURUSD": "EUR/USD", "GBPUSD": "GBP/USD", "USDJPY": "USD/JPY"}
        pair = map_sym[symbol]
    if pair not in ALLOWED_PAIRS:
        reasons.append(f"{pair} not in allowed intraday list {ALLOWED_PAIRS}")

    # 2. Session filter (rule 2) - prefer London/NY overlap 13:00-17:00 UTC
    now = datetime.now(timezone.utc)
    hour = now.hour
    if session == "london" and not (7 <= hour <= 17):
        warnings.append(f"Outside preferred London session (UTC {hour}:00)")
    if session == "overlap" and not (12 <= hour <= 16):
        warnings.append("Not in London/NY overlap")

    # 3. HTF alignment (rule 4) - require 2 of 3: 4H trend, 1H structure, 15m level
    bias = smc_result.get("bias", 0)
    stages = {s.get("name",""): s for s in smc_result.get("stages", [])}
    htf_pass = stages.get("HTF bias", {}).get("status") == "passed"
    daily_pass = stages.get("Daily confirmation and target POI", {}).get("status") == "passed"
    h4_pass = stages.get("4H refinement and inducement", {}).get("status") == "passed"
    aligned = sum([htf_pass, daily_pass, h4_pass])
    if aligned < 2:
        reasons.append(f"HTF alignment weak: only {aligned}/3 passed (need 2)")

    # 4. No-trade conditions (rule 8)
    if atr_1h is None:
        reasons.append("1H ATR unavailable — cannot size stop")
    if spread_pips is not None and atr_1h is not None:
        # spread > 20% of ATR is abnormal
        atr_pips = atr_1h * 10000  # approx for EUR/USD
        if atr_pips and spread_pips > atr_pips * 0.2:
            reasons.append(f"Spread wide {spread_pips:.1f} pips vs ATR {atr_pips:.1f} pips")

    # Tier-1 news blackout check (simplified: block 15min before/after — would need calendar feed)
    # For now warning only

    # 5. Risk limits (rule 6,7)
    if daily_loss_pct >= 1.0:
        reasons.append(f"Daily loss limit hit: {daily_loss_pct:.2f}% >= 1.0%")
    if trades_today >= 3:
        reasons.append(f"Trade attempts limit hit: {trades_today} >= 3")

    # 6. R:R check (rule 9) - minimum 1.5R
    # SMC plan should have targets; we estimate from zones
    # If no setup, R:R is 0
    status = smc_result.get("status", "no_setup")
    if status in ("no_bias", "no_setup"):
        reasons.append(f"SMC no setup: {status} — {smc_result.get('waiting_for','')}")

    # Estimate R:R from invalidation vs entry vs target (simplified)
    rr = smc_result.get("confluence", {}).get("score", 0) / 50.0  # proxy: confluence/50 ~ R:R proxy
    # Prefer real plan R:R if available
    plan = smc_result.get("plan")
    if plan and "rr" in plan:
        rr = plan["rr"]
    if rr and rr < 1.5:
        reasons.append(f"R:R {rr:.2f} below minimum 1.5R")

    # 7. Setup quality A/B/C
    confluence = smc_result.get("confluence", {}).get("score", 0)
    if confluence >= 70:
        quality = "A"
    elif confluence >= 50:
        quality = "B"
    else:
        quality = "C"
    
    # Final verdict
    verdict = "BLOCK" if reasons else "PASS"
    
    return {
        "verdict": verdict,
        "reasons": reasons,
        "warnings": warnings,
        "rr": rr,
        "setup_quality": quality,
        "confluence": confluence,
        "bias": bias,
        "status": status,
        "pair": pair,
        "symbol": symbol,
        "checks": {
            "htf_alignment": aligned >= 2,
            "atr_available": atr_1h is not None,
            "rr_ok": (rr or 0) >= 1.5 if rr else False,
            "daily_loss_ok": daily_loss_pct < 1.0,
            "trades_ok": trades_today < 3,
        }
    }


def scan_intraday_setups(candles_5m: pd.DataFrame, candles_15m: pd.DataFrame, candles_1h: pd.DataFrame, candles_4h: pd.DataFrame) -> Dict[str, Any]:
    """
    Lightweight intraday scanner (fx-scanner daily + session ORB)
    Replicates fx-scanner/scan.py daily setups for Phase 2.
    """
    if len(candles_1h) < 20:
        return {"setups": [], "reason": "Not enough 1H history"}

    closes = candles_1h["close"].tolist()
    last = closes[-1]
    ma20 = sum(closes[-20:]) / 20
    # wilder RSI quick
    def rsi(closes, p=14):
        if len(closes) <= p: return None
        gains = [max(0, closes[i]-closes[i-1]) for i in range(1, p+1)]
        losses = [max(0, closes[i-1]-closes[i]) for i in range(1, p+1)]
        ag = sum(gains)/p; al = sum(losses)/p
        for i in range(p+1, len(closes)):
            ag = (ag*(p-1) + max(0, closes[i]-closes[i-1]))/p
            al = (al*(p-1) + max(0, closes[i-1]-closes[i]))/p
        return (100 - (100/(1+ag/al)) if al else 100)
    
    rsi_now = rsi(closes)
    setups = []
    if last > max(closes[-21:-1]):
        setups.append({"setup": "breakout_20d_proxy_1h", "side": "long"})
    if last < min(closes[-21:-1]):
        setups.append({"setup": "breakdown_20d_proxy_1h", "side": "short"})
    if closes[-2] < ma20 and last > ma20:
        setups.append({"setup": "reclaim_ma20", "side": "long"})
    if closes[-2] > ma20 and last < ma20:
        setups.append({"setup": "lose_ma20", "side": "short"})
    if rsi_now and rsi_now < 30:
        setups.append({"setup": "oversold", "side": "long", "rsi": round(rsi_now,1)})
    if rsi_now and rsi_now > 70:
        setups.append({"setup": "overbought", "side": "short", "rsi": round(rsi_now,1)})

    return {"setups": setups, "rsi": rsi_now, "ma20": ma20, "last": last}


# Example orchestrator: SMC + Phase2
def orchestrate(symbol: str, smc_result: Dict[str, Any], candles: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """
    Full Phase 1+2 pipeline: SMC cascade + intraday risk gate.
    Returns unified AI prediction payload for frontend.
    """
    atr_1h = None
    if "1H" in candles and len(candles["1H"]) >= 15:
        highs = candles["1H"]["high"]; lows = candles["1H"]["low"]; closes = candles["1H"]["close"]
        tr = [max(highs.iloc[i]-lows.iloc[i], abs(highs.iloc[i]-closes.iloc[i-1]), abs(lows.iloc[i]-closes.iloc[i-1])) for i in range(1, len(candles["1H"]))]
        atr_1h = sum(tr[-14:])/14 if len(tr) >=14 else None

    gate = check_phase2_gate(symbol, smc_result, atr_1h, spread_pips=0.8, daily_loss_pct=0.2, trades_today=0)
    scan = scan_intraday_setups(candles.get("5m", pd.DataFrame()), candles.get("15m", pd.DataFrame()), candles.get("1H", pd.DataFrame()), candles.get("4H", pd.DataFrame()))

    # Final AI verdict
    if gate["verdict"] == "PASS" and smc_result.get("status") == "ready":
        ai_action = "TRADE"
        bias_name = "BULL" if smc_result["bias"]==1 else "BEAR"
    elif gate["verdict"] == "BLOCK":
        ai_action = "NO_TRADE"
        bias_name = "BLOCKED"
    else:
        ai_action = "WAIT"
        bias_name = smc_result.get("bias_name", "NEUTRAL")

    return {
        "symbol": symbol,
        "ai_action": ai_action,
        "bias": bias_name,
        "gate": gate,
        "scan": scan,
        "smc_status": smc_result.get("status"),
        "waiting_for": smc_result.get("waiting_for"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "educational_note": "Educational analysis only — not financial advice."
    }

"""
Timeframe Selector — AI khud select karega, user nahi.
Har skill ka native timeframe alag hai, market volatility se bhi TF badlta hai.
"""
import os

SKILL_TF_MAP = {
    "pybroker-indicator-creator": "M15",
    "fx-scanner": "M15",
    "fx-risk": "M15",
    "skill-34": "M15",
    "trader-exit": "M15",
    "fine-tune": "M15",
    "trader-broker": "H1",
    "trader-timemachine": "M15",
    "trader-journal": "M15",
    "inside_bar_H1": "H1"  # ye H1 hi chahiye
}

# Market volatility based TF hint — used in live_scanner.py (real ATR ratio).
# Each skill has fixed native TF (SKILL_TF_MAP) for signal calc; this hint is for UI badge + future HTF weighting.
# High volatility → prefer H1 (less noise); normal → M15 preferred. Stored as atr_tfs on each agg.
def select_timeframe(market, atr_ratio):
    """
    market: EURUSD etc
    atr_ratio: current ATR / avg ATR (from M1 ATR computed live)
    Returns TF priority list. Called every scan; result saved to agg['atr_tfs'] and shown in debug.
    When atr_ratio>1.5 (wild market), H1 prioritized to reduce whipsaw.
    """
    if atr_ratio > 1.5:
        return ["H1", "M15", "M5"]
    if atr_ratio < 0.7:
        return ["M5", "M15", "H1"]
    return ["M15", "H1", "M5"]

def get_skill_timeframe(skill_id):
    return SKILL_TF_MAP.get(skill_id, "M15")

def get_duration_for_tf(tf):
    # Kitne bars dekhna hai signal ke liye
    mapping = {
        "M1": 200,
        "M5": 200,
        "M15": 200,
        "H1": 100,
        "H4": 100
    }
    return mapping.get(tf, 200)

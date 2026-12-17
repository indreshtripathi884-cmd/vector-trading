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

# Market volatility based TF override
def select_timeframe(market, atr_ratio):
    """
    market: EURUSD etc
    atr_ratio: current ATR / avg ATR
    Returns TF list to scan
    """
    base_tfs = ["M1", "M5", "M15", "H1"]
    # Agar volatility zyada hai to higher TF prefer (noise kam)
    if atr_ratio > 1.5:
        return ["M15", "H1", "M5"]
    # Normal
    return ["M15", "H1", "M5", "M1"]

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

"""
Signal Aggregator — Saari skills eksath, priority se.
Top accuracy pair agar signal de to wahi dikhega, nahi to fallback.
"""
import json
import pathlib

REGISTRY_PATH = pathlib.Path(__file__).parent.parent / "skill_registry.json"

with open(REGISTRY_PATH) as f:
    REGISTRY = json.load(f)

PRIORITY_COMBOS = REGISTRY["top_priority_pairs"]  # already sorted priority 1 = highest
SKILL_PRIORITY = {s["id"]: s["priority"] for s in REGISTRY["skills"]}

def aggregate(signals_dict):
    """
    signals_dict: {skill_id: "UP"/"DOWN"/None}
    Returns: {
      "final_signal": "UP"/"DOWN"/None,
      "source": "F+I" or "single: trader-journal",
      "confidence": 0-100,
      "details": [...]
    }
    """
    # 1. Check top priority combos first - UNANIMOUS + MAJORITY both
    for entry in PRIORITY_COMBOS:
        combo = entry["combo"]
        acc = entry["acc"]
        # Check if all skills in combo gave signal (not None)
        vals = [signals_dict.get(s) for s in combo]
        if any(v is None for v in vals):
            continue
        # Check unanimous OR majority
        # Count UP vs DOWN
        up = vals.count("UP")
        down = vals.count("DOWN")
        if up == len(combo) or down == len(combo):
            # Unanimous - highest confidence
            final = "UP" if up==len(combo) else "DOWN"
            return {
                "final_signal": final,
                "source": "+".join(combo),
                "mode": "unanimous",
                "confidence": acc,
                "priority": entry["priority"],
                "signals": signals_dict
            }
        # Majority for 3+ size combos
        if len(combo) >= 3:
            if up > down:
                final = "UP"
            elif down > up:
                final = "DOWN"
            else:
                continue
            # Need at least 60% majority for 3, 75% for 4
            majority_ratio = max(up, down) / len(combo)
            if majority_ratio >= 0.6:
                return {
                    "final_signal": final,
                    "source": "+".join(combo),
                    "mode": "majority",
                    "confidence": acc * majority_ratio,  # weighted
                    "priority": entry["priority"],
                    "signals": signals_dict
                }

    # 2. Fallback: check all priority combos again but allow 2-skill majority (which is unanimous anyway)
    # If no combo fired, pick best single skill by weight
    # Find single skill with highest weight that gave signal
    candidates = []
    for skill, sig in signals_dict.items():
        if sig is None:
            continue
        prio = SKILL_PRIORITY.get(skill, 99)
        # weight from registry
        skill_entry = next((s for s in REGISTRY["skills"] if s["id"]==skill), None)
        weight = skill_entry["weight_diff"] if skill_entry else 0
        candidates.append((prio, -weight, skill, sig))
    if candidates:
        candidates.sort()  # priority asc, weight desc
        best = candidates[0]
        skill_entry = next((s for s in REGISTRY["skills"] if s["id"]==best[2]), None)
        acc = skill_entry["avg_with"] if skill_entry else 50
        return {
            "final_signal": best[3],
            "source": f"single:{best[2]}",
            "mode": "single",
            "confidence": acc,
            "priority": best[0],
            "signals": signals_dict
        }

    # 3. No signal
    return {
        "final_signal": None,
        "source": None,
        "mode": "none",
        "confidence": 0,
        "signals": signals_dict
    }

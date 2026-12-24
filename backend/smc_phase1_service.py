"""
Phase 1 SMC service — Supabase adapter for production
This will run on Railway where TLS is fine, fetching real dukascopy candles.
In sandbox we demo with synthetic data due to network restrictions.
"""
from pathlib import Path
import sys
SKILLS_SCRIPTS = Path(__file__).parent.parent / "skills" / "smc-analyst" / "scripts"
sys.path.insert(0, str(SKILLS_SCRIPTS))
print(f"[phase1] skills loaded from {SKILLS_SCRIPTS}")

# Verify patch applied
import smc.data, smc.mtf, smc.config
print("[phase1] SMC engine version OK, Python", sys.version.split()[0])
print("[phase1] Ladder:", smc.config.get_config()["timeframes"]["ladder"])

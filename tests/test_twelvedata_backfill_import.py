"""TwelveData cron entrypoint must import from a direct script launch."""
import subprocess
import sys
from pathlib import Path


def test_twelvedata_backfill_direct_entrypoint_imports():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/twelvedata_backfill.py", "--help"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "TwelveData dedicated backfill" in result.stdout

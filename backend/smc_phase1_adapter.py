"""
SMC Phase 1 adapter — Supabase → SMC engine
Fetches dukascopy candles from Supabase (instead of yahoo) and runs SMC cascade.
"""
import os
import sys
from pathlib import Path
import pandas as pd

# add skills to path
SKILLS_DIR = Path(__file__).parent.parent / "skills" / "smc-analyst" / "scripts"
sys.path.insert(0, str(SKILLS_DIR))
sys.path.insert(0, str(Path(__file__).parent))

# Use venv python's deps if available, else fallback
# For Supabase fetch, we use httpx
import httpx

SUPABASE_URL = os.getenv("SUPABASE_URL") or "https://atnkvecpnljolefuvfsw.supabase.co"
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY") or "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImF0bmt2ZWNwbmxqb2xlZnV2ZnN3Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY4ODc0MzAsImV4cCI6MjExMjQ2MzQzMH0.W91paEHDdYUYndYi7cSi8xOWt6LfieYeueDyB6q0VVA"

async def fetch_candles(symbol="EURUSD", timeframe="M1", limit=5000):
    """Fetch from fx_dukascopy_candles"""
    # map EUR/USD -> EURUSD
    sym = symbol.replace("/", "")
    url = f"{SUPABASE_URL}/rest/v1/fx_dukascopy_candles"
    params = {
        "symbol": f"eq.{sym}",
        "timeframe": f"eq.{timeframe}",
        "order": "candle_time.desc",
        "limit": str(limit),
        "select": "candle_time,open,high,low,close,volume"
    }
    headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"}
    # TLS fix: Railway/Sandbox sometimes hits BoringSSL EOF — try verify=False fallback + execute_query path
    try:
        async with httpx.AsyncClient(verify=False) as client:
            r = await client.get(url, params=params, headers=headers, timeout=15)
            r.raise_for_status()
            data = r.json()
    except Exception:
        # Fallback: use supabase_app.db_get (uses shared httpx client with retries)
        try:
            from supabase_app import db_get as _db_get
            rows = await _db_get("fx_dukascopy_candles", {"symbol": f"eq.{sym}", "timeframe": f"eq.{timeframe}", "order": "candle_time.desc", "limit": str(limit), "select": "candle_time,open,high,low,close,volume"})
            data = rows
        except Exception:
            async with httpx.AsyncClient() as client:
                r = await client.get(url, params=params, headers=headers, timeout=15)
                r.raise_for_status()
                data = r.json()
        # reverse to chronological
        data = list(reversed(data))
        if not data:
            return pd.DataFrame()
        df = pd.DataFrame(data)
        df["candle_time"] = pd.to_datetime(df["candle_time"], utc=True)
        df = df.set_index("candle_time")
        df = df.rename(columns={"open":"open","high":"high","low":"low","close":"close","volume":"volume"})
        df.index.name = "time"
        return df

def resample(df, tf):
    """Resample M1 to higher TFs using pandas"""
    rule_map = {"1M": "M", "1W": "W", "1D": "1D", "4H": "4H", "1H": "1H", "15m": "15min", "5m": "5min", "1m": "1min"}
    rule = rule_map.get(tf)
    if rule is None:
        return df
    if tf in ("1m", "M1", "1min"):
        return df
    agg = df.resample(rule).agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna()
    return agg

async def run_smc(symbol="EURUSD"):
    # try to import SMC after patching
    try:
        from smc.mtf import analyze_timeframe, run_cascade, TF_ORDER
        from smc import data as smc_data
        from smc.config import get_config
        from smc.common import closed_bars
        from smc.liquidity import period_levels
    except Exception as e:
        return {"status":"error","message":f"SMC import failed: {e}"}

    cfg = get_config()
    tfs = cfg["timeframes"]["ladder"]  # ["1W","1D","4H","1H","15m","5m","1m"]

    # fetch base M1 (5000 candles ~ 3.5 days) + fallback to M5/M15 from DB
    print(f"[smc-phase1] fetching {symbol} M1 from Supabase...")
    m1 = await fetch_candles(symbol, "M1", 8000)
    print(f"[smc-phase1] got {len(m1)} M1 candles")

    if len(m1) < 100:
        return {"status":"error","message":f"Not enough M1 data for {symbol}: {len(m1)}"}

    frames = {}
    for tf in tfs:
        try:
            df = resample(m1, tf)
            # attach instrument attrs like smc/data.py does
            inst = smc_data.resolve_symbol(symbol)
            df.attrs["instrument"] = {"tick_size": inst.tick_size, "provider": "supabase", "provider_symbol": symbol}
            frames[tf] = df
            print(f"  {tf}: {len(df)} bars")
        except Exception as e:
            print(f"  {tf} failed: {e}")

    # run cascade like mtf.analyze_symbol but with our frames
    inst = smc_data.resolve_symbol(symbol)
    # build analyses dict
    from smc.mtf import analyze_timeframe
    analyses = {}
    for tf, df in frames.items():
        try:
            analyses[tf] = analyze_timeframe(df, tf, cfg, None)
        except Exception as e:
            print(f"analyze {tf} failed: {e}")

    # extra levels from daily/weekly
    daily = closed_bars(frames["1D"], "1D") if "1D" in frames else None
    weekly = closed_bars(frames["1W"], "1W") if "1W" in frames else None
    # re-run with extra levels (like original)
    if daily is not None or weekly is not None:
        from smc.liquidity import period_levels
        extra = period_levels(daily, weekly)
        # re-analyze with extra
        for tf in list(analyses.keys()):
            analyses[tf] = analyze_timeframe(frames[tf], tf, cfg, extra)

    from smc.mtf import run_cascade
    res = run_cascade(analyses, inst, cfg)
    return {"status":"ok","cascade":res.to_dict(),"analyses":{k:v.to_dict() for k,v in analyses.items()}}

if __name__ == "__main__":
    import asyncio, json
    sym = sys.argv[1] if len(sys.argv)>1 else "EURUSD"
    out = asyncio.run(run_smc(sym))
    print(json.dumps(out, indent=2, default=str))

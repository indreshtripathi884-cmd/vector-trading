#!/usr/bin/env python3
"""
HistData -> Supabase importer for 6-month backfill (15 June - 15 Dec)

HistData format: DAT_ASCII_EURUSD_M1_202406.csv
  20240615 000000;1.07234;1.07250;1.07230;1.07241;0
  semicolon-delimited, EST (UTC-5 no DST) -> converts to UTC

Usage:
  # 1. Download from histdata.com (browser) -> put zips in data/raw_histdata_6m/
  # 2. Unzip
  # 3. Run:
  SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co \
  SUPABASE_SERVICE_ROLE_KEY=xxx \
  python -m scripts.import_histdata_csv --dir data/raw_histdata_6m --symbol EURUSD --start 2026-06-15 --end 2026-12-15 --est-to-utc --dry-run

Then remove --dry-run to actually upsert to fx_dukascopy_candles (idempotent on symbol,timeframe,candle_time, source=HistData_OpenSource)
"""
from __future__ import annotations
import argparse, csv, pathlib, sys
from datetime import datetime, timezone, timedelta
from typing import List

# allow running as module
ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.dukascopy_candles import Candle

def parse_histdata_line(row: list) -> tuple[datetime, float, float, float, float] | None:
    if not row or len(row) < 5:
        return None
    # skip header
    if row[0].lower().startswith("date"):
        return None
    # row[0] like "20240615 000000" or "2024.06.15 00:00" etc
    dt_raw = row[0].strip()
    o = row[1].strip()
    h = row[2].strip()
    l = row[3].strip()
    c = row[4].strip()
    # try formats
    fmts = ["%Y%m%d %H%M%S", "%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M", "%Y-%m-%d %H:%M:%S"]
    dt = None
    for fmt in fmts:
        try:
            dt = datetime.strptime(dt_raw, fmt)
            break
        except ValueError:
            continue
    if dt is None:
        # HistData sometimes splits date/time in two cols: row[0]=date row[1]=time
        # handled outside
        return None
    try:
        return dt, float(o), float(h), float(l), float(c)
    except ValueError:
        return None

def load_csv(path: pathlib.Path, symbol: str, timeframe: str, est_to_utc: bool) -> List[Candle]:
    candles: List[Candle] = []
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        # detect delimiter
        sample = f.read(2048)
        f.seek(0)
        delim = ";" if ";" in sample else ("," if "," in sample else "\t")
        reader = csv.reader(f, delimiter=delim)
        for row in reader:
            if not row:
                continue
            # header
            if any(h in row[0].lower() for h in ["date", "time", "timestamp"]):
                continue
            # HistData: cols = [datetime, open, high, low, close, vol]
            # Some exports: [date, time, O,H,L,C,V] -> merge first two
            if len(row) >= 7 and row[0].strip().isdigit() and len(row[0].strip())==8:
                # date + time split
                try:
                    dt = datetime.strptime(f"{row[0].strip()} {row[1].strip()}", "%Y%m%d %H%M%S")
                    o,h,l,c = float(row[2]), float(row[3]), float(row[4]), float(row[5])
                except Exception:
                    continue
            else:
                parsed = parse_histdata_line(row)
                if not parsed:
                    continue
                dt,o,h,l,c = parsed
            # HistData is EST (UTC-5 year-round, no DST) -> to UTC add 5h
            if est_to_utc:
                dt = dt.replace(tzinfo=timezone.utc) + timedelta(hours=5)
            else:
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            # validate OHLC
            if not (l <= min(o,h,c) + 1e-9 and h >= max(o,l,c) - 1e-9):
                continue
            candles.append(Candle(symbol=symbol, timeframe=timeframe, candle_time=dt, open=o, high=h, low=l, close=c, volume=1, source="HistData_OpenSource"))
    return candles

async def upsert(candles: List[Candle]):
    from scripts.dukascopy_supabase import upsert_candles
    # batch upsert reuses same table/fx_dukascopy_candles with source tag
    n, batches = await upsert_candles(candles, batch_size=500)
    return n, batches

def main():
    p = argparse.ArgumentParser(description="HistData CSV -> Supabase for 6-month gap fill")
    p.add_argument("--dir", required=True, help="directory containing DAT_ASCII_*.csv or .zip extracted csvs")
    p.add_argument("--symbol", required=True, help="EURUSD,GBPUSD,USDJPY etc")
    p.add_argument("--timeframe", default="M1")
    p.add_argument("--start", default="2026-06-15T00:00:00Z")
    p.add_argument("--end", default="2026-12-15T00:00:00Z")
    p.add_argument("--est-to-utc", action="store_true", help="HistData EST->UTC +5h (default recommended)")
    p.add_argument("--no-est-to-utc", dest="est_to_utc", action="store_false")
    p.set_defaults(est_to_utc=True)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    d = pathlib.Path(args.dir)
    if not d.exists():
        print(f"[x] dir not found: {d}", file=sys.stderr)
        sys.exit(1)

    start = datetime.fromisoformat(args.start.replace("Z","+00:00"))
    end = datetime.fromisoformat(args.end.replace("Z","+00:00"))

    # gather csvs
    csvs = list(d.rglob("*.csv")) + list(d.rglob("*.CSV"))
    if not csvs:
        print(f"[x] no csvs in {d}", file=sys.stderr)
        sys.exit(1)
    print(f"[i] found {len(csvs)} csvs in {d}")

    all_candles: List[Candle] = []
    for csvp in sorted(csvs):
        # filter by symbol in filename if present
        if args.symbol.lower() not in csvp.name.lower() and "ascii" in csvp.name.lower():
            # DAT_ASCII_EURUSD... -> check
            if args.symbol.lower() not in csvp.name.lower():
                continue
        candles = load_csv(csvp, args.symbol, args.timeframe, args.est_to_utc)
        # filter window
        before = len(candles)
        candles = [c for c in candles if start <= c.candle_time < end]
        print(f"[i] {csvp.name}: {before} -> {len(candles)} in window {args.start}..{args.end}")
        all_candles.extend(candles)

    # dedup by candle_time
    dedup = {}
    for c in all_candles:
        dedup[c.candle_time] = c
    candles = sorted(dedup.values(), key=lambda x: x.candle_time)
    print(f"[i] total dedup candles for {args.symbol} {args.timeframe}: {len(candles)}")
    if candles:
        print(f"[i] range {candles[0].candle_time.isoformat()} -> {candles[-1].candle_time.isoformat()}")

    if args.dry_run:
        print("[i] dry-run: not writing to Supabase")
        # write preview json
        out = pathlib.Path(f"data/PREVIEW_HistData_{args.symbol}_{args.timeframe}.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        import json
        preview = [{"candle_time": c.candle_time.isoformat(), "o": c.open, "h": c.high, "l": c.low, "c": c.close} for c in candles[:5]]
        out.write_text(json.dumps({"symbol": args.symbol, "timeframe": args.timeframe, "count": len(candles), "preview": preview, "source": "HistData_OpenSource"}, indent=2))
        print(f"[i] wrote preview {out}")
        return

    import asyncio
    asyncio.run(upsert(candles))
    print(f"[done] upserted {len(candles)} candles for {args.symbol}")

if __name__ == "__main__":
    main()

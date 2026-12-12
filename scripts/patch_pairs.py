#!/usr/bin/env python3
"""Add GBP/USD and USD/JPY to the production API.

The two extra pairs have verified Dukascopy M1 history stored in
fx_dukascopy_candles. They have no live tick feed yet, so the API serves
stored candles only and never relabels them as live. EUR/USD behaviour is
not changed. Idempotent.
"""
import pathlib
import sys

APP = pathlib.Path("backend/supabase_app.py")

PAIRS_OLD = 'PAIRS={"EUR/USD"}'
PAIRS_NEW = 'PAIRS={"EUR/USD","GBP/USD","USD/JPY"}'

guard_old = (
    'if symbol != "EUR/USD":\n'
    '        raise HTTPException(422,"This market has no isolated verified feed configured")\n'
    '    pair_ok(symbol)'
)
guard_new = (
    'if symbol != "EUR/USD":\n'
    '        # Extra pairs are served only from stored, verified Dukascopy M1\n'
    '        # history. No live tick feed exists for them yet, so they are never\n'
    '        # labelled live.\n'
    '        pair_ok(symbol)\n'
    '        compact_extra=symbol.replace("/","")\n'
    '        duka=await db_get("fx_dukascopy_candles",{"select":"symbol,candle_time,open,high,low,close,volume,source","symbol":f"eq.{compact_extra}","timeframe":"eq.M1","order":"candle_time.desc","limit":str(bounded)})\n'
    '        if not duka: raise HTTPException(409,"No verified candles stored for this pair yet")\n'
    '        extra=[{"symbol":symbol,"candle_time":item["candle_time"],"open":item["open"],"high":item["high"],"low":item["low"],"close":item["close"],"volume":item.get("volume"),"source":item["source"]} for item in duka]\n'
    '        return sorted(extra,key=lambda r:r["candle_time"])\n'
    '    pair_ok(symbol)'
)

def main() -> int:
    text = APP.read_text(encoding="utf-8")
    changed = []
    if PAIRS_NEW not in text:
        if PAIRS_OLD not in text:
            print("FAIL: PAIRS line not found", file=sys.stderr)
            return 1
        text = text.replace(PAIRS_OLD, PAIRS_NEW, 1)
        changed.append("pairs")
    if 'compact_extra=symbol.replace' not in text:
        if guard_old not in text:
            print("FAIL: candles guard not found", file=sys.stderr)
            return 1
        text = text.replace(guard_old, guard_new, 1)
        changed.append("candles")
    if not changed:
        print("no change needed")
        return 0
    APP.write_text(text, encoding="utf-8")
    print("patched: " + ",".join(changed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

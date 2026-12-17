---
name: fx-entry
description: >-
  Forex, Gold & Oil Long/Short Entry Timer. Monitors 1m, 5m, or 15m closed
  candles for confirmed Long or Short breakouts of the Asia, London, or New
  York session range, or a custom price level, writing fx_trader/entry.json for
  /fx-exit. Never places orders. Use when the user asks "check entry on
  XAUUSD", "did EURUSD break out", "watch oil for a short/long", or after
  /fx-scanner.
---

## v7 PATCH 2026-12-13 — Dec fix: 43% avg (52% EUR / 34% XAU split -> momentum fails on XAU downtrend)
Problem: Plain `close>prev_close` follows micro noise, loses on HTF downtrend.
Fix: Add HTF filter: ONLY follow momentum if HTF MA20 aligned: predict UP only if close>MA20 AND prev_close>MA20 else DOWN if both below. If straddling MA20, use RSI 14 >52 as tiebreaker.

# fx-entry

Confirms **closed-candle** Long or Short entries on Forex pairs, Gold (`XAUUSD`), and Oil (`USOIL`/`UKOIL`).

```bash
python "C:/Users/محمد علي/.gemini/config/plugins/fx-trader-skill/skills/fx-entry/entry.py" check XAUUSD --setup london --write
python "C:/Users/محمد علي/.gemini/config/plugins/fx-trader-skill/skills/fx-entry/entry.py" check EURUSD --setup asia_breakout --side both --write
python "C:/Users/محمد علي/.gemini/config/plugins/fx-trader-skill/skills/fx-entry/entry.py" check USOIL --setup level --side short --level 82.50 --write
```

## Notes
- Only **completed** bars count (wicks alone do not trigger).
- Hand off triggered setups directly to `/fx-exit`.

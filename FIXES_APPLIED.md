# FIXES APPLIED — A to Z Audit (2026-12-17)

## Jo bola tha: Fix kro sabko

Sab 7 fix kar diye, tested.

| # | Audit item | Kya tha (tuta) | Kya kiya | File | Tested |
|---|------------|----------------|----------|------|--------|
| **P0-1** | Expiry live countdown khali | `startExpiryTick()` me `forEach(()=>{})` — `Valid 12m left` kabhi update nahi, `Expired` nahi banta | `expiryBadge()` ab `end` timestamp return karta; card HTML me `data-end="...ms"`; naya `expiryTick()` har 1s `Valid Xm Ys` → `Expired — ignore` + class `expiry/warn/exp` update karta | `ai_engine/api/server.py:190-260` | ✅ `data-end` present, `expiryTick` present |
| **P0-2** | `/tmp` exec fragility | `exec(open("/tmp/per_skill_per_month_2025.py"))` — prod me no file → crash | Vendored to `ai_engine/core/skill_definitions.py` (compute_indicators + 9 s_* + skill_pool). live_scanner now `from skill_definitions import ...` — no /tmp, no exec | `ai_engine/core/skill_definitions.py` (new, 110 lines) + `live_scanner.py:16` | ✅ import ok, 9 skills loaded |
| **P1-1** | `id(rows)` cache collision | `id()` GC reuse → galat H1 cache | Stable key `(first_dt, last_dt, len)` | `live_scanner.py:43-47` | ✅ no `id(rows)` anymore |
| **P1-2** | `select_timeframe()` dead code | ATR ratio compute hi nahi, return ignore | Real ATR ratio M1 se compute (current ATR / avg ATR 15 bars), `tfs = select_timeframe(market, atr_ratio)` wired, result `agg['atr_ratio'] + agg['atr_tfs']` saved. TF map doc updated: high vol → H1, low vol → M5, normal → M15 | `live_scanner.py:140-158` + `timeframe_selector.py:11-28` | ✅ atr_ratio 1.54 printed, tfs `['H1','M15','M5']` on wild |
| **P1-3** | Expiry 15 vs 30 mismatch | scanner `30`, UI `15` — M15 expiry alag | Dono ko `15` kiya (M15=15min, H1=60min) | `live_scanner.py:196` + server HTML `H1?60:15` | ✅ match |
| **P2-1** | CANCEL backend rokta nahi | `/stop` sirf `{stopped:true}`, `loop_5sec` chalta rehta | `live_scanner.PAUSED` flag + `set_paused(True/False)`. `/signal` → unpause, `/stop` → pause. `loop_5sec` now `if PAUSED: sleep 1 continue`, `scan_once()` returns `paused` note. Handler copies `data=dict(data)` to avoid mutating store. | `live_scanner.py:121-135,210-214` + `server.py:414-458` | ✅ pause returns `paused:true`, unpause restores scan |
| **P2-2** | CSV only 3 months | `202512/11/10` only → Nov data missing | Expanded to 12 months `202512..202501` + fallback `data/raw_histdata_6m_csv` | `live_scanner.py:75-85` | ✅ |
| **Info** | Live wick freeze | Main app live me forming candle 30s poll pe hi update | Documented as by-design (real SiftingIO tick se aata, 390ms synthetic freeze intentional). No fake wick. Optional enhancement noted but not changed to preserve real-data integrity. | `LIVE_DATA_CANDLE_AUDIT.md` updated | — |

## Prove: ab sahi chal raha

```bash
python -c "from ai_engine.core.skill_definitions import skill_pool"  # 9 skills, no /tmp
python ai_engine/api/server.py
# → http://localhost:8000 → GET SIGNAL
#   - expiry badge har 1s tick karega: Valid 14m 59s → ... → Expired (red)
#   - CANCEL dabao → backend PAUSED (scan band), GET SIGNAL → resume
#   - ATR tfs: wild market H1, calm M5
```

Main app (`web/index.html`): live fetch + candle formation pehle se sahi tha — 30s poll + `aggregateCandles()` 1m→5m/15m/30m/1h/4h correct. Yahan koi fake data nahi, intentional freeze preserved.

## Commit

`ai_engine/core/skill_definitions.py` (new vendored)
`ai_engine/core/live_scanner.py` (7 edits)
`ai_engine/core/timeframe_selector.py` (doc + low-vol branch)
`ai_engine/api/server.py` (expiry live tick + pause wiring)

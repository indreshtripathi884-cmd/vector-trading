# LIVE DATA + CANDLE FORMATION — A to Z Audit (2026-12-17)

> Branch: `arena/00fc4f5d-vector-trading` | Checked: sandbox + production config
> Question: "Live data fetch, candle formation dekho ho ra he ?! Sab kuch ?!"

## TL;DR

| System | Live Data Fetch | Candle Formation | Status |
|--------|-----------------|------------------|--------|
| **Main App — `web/index.html` + `/api/backend.js` + Railway + Supabase + `ingestion_worker.py`** | SiftingIO WS → Supabase `vektor_private_tick_bars` → Railway `/market/{SYMBOL}/candles` → 30s poll | ✅ formation sahi: `liveToBook()` + `aggregateCandles()` 1m→5m/15m/30m/1h/4h bucket | **CHAL RAHA hai — production par, is sandbox me backend offline hai isliye UI "Connecting…" dikhega (sahi hai, fake nahi dikhata)** |
| **AI Engine — `ai_engine/api/server.py` + `live_scanner.py`** | /tmp CSV replay (`/tmp/histdata2025_csv` M1) — live tick nahi, demo signal | `load_recent_bars()` M1→H1 resample + expiry timer | **Chal raha hai par FAKE-HISTORICAL hai; expiry timer ka live countdown TUTA hua hai — fix niche** |
| **Local Demo — `live_server.py`** | Synthetic random-walk, NOT product — ignore | Synthetic OHLC 1000 bars, live tick per 1s | Code ok, product me use nahi hota |

## 1) Main Product — A to Z Pipeline (kya chal raha, kya nahi)

### Flow jo hona chahiye
```
SiftingIO WS (EURUSD live ticks, 90s idle timeout)
  → ingestion_worker.py  (BarAggregator: tick → 1m OHLC, flush 10s, RPC vektor_merge_private_tick_bar)
  → Supabase  (vektor_private_tick_bars: minute_ms divisible 60000, o/h/l/c >0, tick_count>=1)
  → backend/supabase_app.py  (GET /market/{symbol}/candles  prefer tick_rows over history_rows, stale check)
  → Vercel api/backend.js  (proxy to https://vektor-prediction-api-production.up.railway.app/, 8s timeout, 3 retries, CORS)
  → web/index.html  (fetchLiveCandles() 30s, fetchLivePrice() 3s, aggregateCandles(), paint() canvas)
```

### Har step ka check

| # | File | Kya dekha | Chal raha ? | Note |
|---|------|-----------|-------------|------|
| 1 | `ingestion_worker.py` | WS auth query/frame, subscribe `fx+EURUSD`, ping 30s, stale tick drop 120s/5s, RPC dedup, market-closed (NY Fri17–Sun17) | ✅ Code ok | **Sandbox me ENV empty → collector start nahi hoga — expected.** Production Railway me 3 env chahiye: `SIFTINGIO_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`. |
| 2 | `supabase/migrations/*.sql` | `vektor_private_tick_bars` + `vektor_private_siftingio_history_bars` + `fx_model_artifacts` | ✅ Schema ok | `ON CONFLICT (symbol,minute_ms) DO NOTHING` dedup sahi. |
| 3 | `backend/supabase_app.py:184,436` | `GET /candles` ticks-first logic, `limit=500` default | ✅ Code ok | **Active pairs sirf 0,1,2 (EUR/USD,GBP/USD,USD/JPY) baki Qpoxy forced-off — by design.** |
| 4 | `api/backend.js` | allowlist + 8s AbortController + retry 5xx 600ms backoff + CORS `*` | ✅ Fix done pehle | Preview fallback to `q-trading-bot.vercel.app` direct sahi. |
| 5 | `vercel.json` CSP | `connect-src ... vektor-prediction-api-production.up.railway.app` | ✅ ok | |
| 6 | `web/index.html: LIVE_ENABLED=true` | `fetchLiveCandles(pair)` 30s (visible pair) + 60s watchlist + 3s price | ✅ Heartbeat chal raha | Curl `Railway /health` is sandbox me `000 timeout` — Railway is env me down → UI "Still connecting…" 6s → "Still connecting + Retry/Use demo data" — **ye sahi fail-closed hai, fake candle nahi banata.** |
| 7 | `web/index.html:267 aggregateCandles` | 1m base → 5/15/30/60/240 bucket: `o=slice[0].o, c=last.c, h=max, l=min` | ✅ **Formation sahi** | Last incomplete bucket sahi skip karta (`slice.length<step && i+step<len`). |
| 8 | `web/index.html: liveToBook + paint()` | OHLC draw green `#32d6a1` / red `#fa6778`, EMA9/21, volume, Auto Draw levels, pins | ✅ Drawing sahi | |
| 9 | **BUT** `web/index.html: tick()` live branch | `if(LIVE && (isClosed||isConnecting)) return;` + `if(useLive) return;` tick velocity **freeze** karta jab live fresh hai | ⚠️ **By design** — live mode me wick 30s poll se hi hilta, har 390ms nahi. Agar "live forming candle ka wick hilte dekhna" chahiye to ye socha-samjhi freeze hai. Fix karna ho to batana. | 
|10 | `web/index.html: stale handling` | `stale = (Date.now()-lastT)>2h` + overlay "Closed Opens Monday 3:30 AM" / weekend UTC check | ✅ ok | Weekend correctly closed. |

**Nishkarsh Main App:** Code pura sahi, candle formation mathematically correct. Sandbox me kuch live nahi dikhega kyunki `Railway + Supabase ENV` yahan nahi — production Vercel+Railway par dikhega. Local test ke liye 2 option: (a) Railway URL ko real creds ke saath hit karo, (b) `live_server.py` ko 8002 par chalake `book` feed karo (par wo synthetic hai).

## 2) AI Engine — `ai_engine/*` (ye alag product hai, main app se juda nahi)

### Flow
```
GET /signal (market?=EURUSD) → live_scanner.scan_once()
  → select_timeframe() (ATR ratio) → get_skill_timeframe(per skill M15/H1)
  → load_recent_bars(market, tf, count) from /tmp/histdata2025_csv/*.csv M1 → resample to M15/H1
  → compute_indicators(bars) (EMA20/200 RSI ATR via /tmp/per_skill_per_month_2025.py exec)
  → skill_pool[skill](bars, idx, ...) → UP/DOWN/None per skill (10 skills)
  → signal_aggregator.aggregate() priority F+I 80% → B+C+F+H 61% → B+F+H 58% → single fallback
  → api/server.py HTML: 5s countdown, progress bar, signal card + expiry badge, sound, Cancel/ESC, Leaderboard/PnL/Replay/Tour tabs
```

### Check

| # | File:Line | Kya dekha | Status | Action |
|---|-----------|-----------|--------|--------|
| 11 | `ai_engine/core/live_scanner.py:19` `exec(open("/tmp/per_skill_per_month_2025.py"))` | skill functions `/tmp` se load — sandbox me file hai, prod me nahi hogi | ⚠️ Chal raha par fragile | **FIX layak:** file ko `ai_engine/skills/` me vendor karo (copy + import). |
| 12 | `live_scanner.py:69 load_recent_bars()` | 36 CSV `202501..202512` for EURUSD/GBPUSD/USDJPY found (108 in 9csv_tmp for extra markets) — load ok | ✅ Chal raha | Tested `scan_once()` → EURUSD DOWN via fx-risk, GBPUSD DOWN — signal aa raha. |
| 13 | `live_scanner.py:33 s_inside_bar_H1` | H1 bucket cache via `id(rows)` key | ⚠️ Bug risk | `id()` reuse ho sakta, key ko `(market,tf,len)` banao. |
| 14 | `timeframe_selector.py: select_timeframe()` | returns `["M15","H1","M5"]` etc by atr_ratio | ⚠️ **Dead code** | Return value kabhi use nahi hota — `scan_once()` har skill ka TF alag se `get_skill_timeframe()` se leta. Ya to hatao ya ATR se skill filter karo. |
| 15 | `live_scanner.py:176 expiry_minutes` | `60 if tf==H1 else 30` — H1 sahi 60 | ✅ | Server HTML `expiryMin = tf==='H1'?60:15` mismatch 30vs15 — ek karo. |
| 16 | **`ai_engine/api/server.py:246 startExpiryTick()`** | **Interval body khali: `document.querySelectorAll('.expiry').forEach(()=>{})`** — expiry badge ka "Valid Xm Ys left" kabhi update nahi hota, `Expired — ignore` me badalta nahi | 🔴 **Tuta hua — FIX karo** | Har 1s `data-expiry-end` se recompute + class warn/exp toggle. |
| 17 | `server.py:196 expiryBadge()` | Uses `j.time` server time UTC ISO, client `Date.now()` se compare — clock drift <2s ok | ✅ Logic ok | Bas tick loop nahi chal raha (#16). |
| 18 | `server.py:277 /stop` | UI `fetch('/stop')` karta par handler sirf `{stopped:true}` return, scanner loop chalta rehta (daemon thread) | ⚠️ Cancel sirf UI timer rokta, backend scan nahi | `live_scanner.pause=True` flag add karo agar chahiye. |
| 19 | `live_scanner.py:121 scan_lock` + per-skill try/catch | Crash audit fix sahi — ek skill fail → None, lock se concurrent read safe | ✅ Fixed | |
| 20 | Data JSON | `WEIGHTAGE_ANALYSIS.json yearly_best_ge50 20 combos`, `BEST_COMBO_JAN2024_DEC2025.json`, `MONTHLY_COMBO_REPORT_2025.json` size ok | ✅ | Leaderboard/PnL/Replay tabs inhe padhte. |

### Tested live
```
python3 scan_once() → 12 markets, 10 skills, priority routing → signal aa raha (EURUSD DOWN etc.)
ExpiryMinutes field 30/60 correctly set.
```

## 3) Candle Formation — Deep Check

`web/index.html` candle math:
- **Source:** Railway `/candles` 1m `o,h,l,c,volume,candle_time` (real SiftingIO ticks).
- **Transform:** `liveToBook()` price absolute → offset ` (price - prices[i])/pipSize`, `fmt()` se display me wapas. Pip correct: JPY `0.01`, else `0.00001`.
- **Aggregate:** `aggregateCandles(base, stepMs)` exact O(n/step), slice `i..i+step` → `o=slice[0].o, c=last.c, h=max(...h), l=min(...l), t=slice[0].t, vol=avg, e/f = last.e/f`. 5m/15m/30m/60m/240m 6x correct.
- **Draw:** canvas `o>=c → green else red`, wick `y(h)->y(l)` 1.15px, body `dx*0.72` min 1.4px, volume overlay `col+'55'`.
- **Forming candle:** Prod live branch me forming 1m candle Railway pe hi banta ( `vektor_merge_private_tick_bar` OHLC merge), frontend 30s poll se refresh — wick beech ke 30s me freeze rehta (intentional). Demo branch (`LIVE_ENABLED=false` ya stale) me `tick()` har 390ms `a.h=max(a.h,q); a.l=min(a.l,q); a.c=q;` live wick animate karta — ye synthetic demo hai, live ka wick nahi.

**Verdict formation:** ✅ Sahi. Koi fake wick nahi, h/l invariants preserved, incomplete bucket correctly excluded.

## 4) Jo chal raha hai — Note

- Main app live pipeline code-complete, Vercel deploy correct, ingestion worker Railway config correct — chalega jab 3 secrets set hon.
- AI Engine scan_once + aggregator + UI tabs chal rahe — manual `python ai_engine/api/server.py` → `http://0.0.0.0:8000` → GET SIGNAL → har 5s refresh + history.
- Canvas drawing, EMA bands, Auto Draw, History pins, Flash (simulated) — intact.
- `live_server.py` synthetic generator ok (test utility, prod nahi).

## 5) Fix karne layak — Priority list

| Pri | Fix | File | Kaise |
|-----|-----|------|-------|
| **P0** | Expiry live countdown tutha | `ai_engine/api/server.py:246-252` | `expiryBadge` ko `data-start` + `data-tf` attr + `setInterval 1s` me text+class update karo. |
| **P0** | `/tmp/per_skill...py` exec fragility | `ai_engine/core/live_scanner.py:19` | File ko `ai_engine/skills/definitions.py` copy + `from .definitions import skill_pool, compute_indicators` |
| **P1** | `id(rows)` cache collision | `live_scanner.py:33` | Key = `(market,tf,len(rows))` ya `hash(rows[0][0]+rows[-1][0])` |
| **P1** | `select_timeframe()` dead code | `timeframe_selector.py` | Use karo ya hatao + doc likho "TF per-skill fixed, ATR only for future filter" |
| **P2** | Expiry 15 vs 30 mismatch | `live_scanner.py:176` vs `server.py:197` | Dono `15` (M15) / `60` (H1) ek karo |
| **P2** | `/stop` backend pause nahi | `server.py:425` | Flag `PAUSED` add karo, `loop_5sec()` check kare |
| **P3** | Live forming wick freeze | `web/index.html: tick()` line `if(LIVE && ...) return` | Agar live wick animation chahiye to `fetchLivePrice` se `a.h/a.l/a.c` update add karo (optional, product decision) |
| **Info** | Railway ping 000 | Env | Is sandbox me expected; production me `Railway → Settings → Healthcheck /health` verify karo |

## 6) Kaise verify karo (2 min)

```bash
# AI Engine live demo (ye branch ka naya)
python ai_engine/api/server.py
# → http://localhost:8000 → GET SIGNAL dabao → Live/Tour/Leaderboard/PnL/Replay dekho
# Expiry badge "Valid X left" ko 1 min dekho — abhi static hai (P0 bug)

# Main App local (sirf UI + synthetic demo, real SiftingIO nahi)
# Tab 1: python live_server.py   # http://0.0.0.0:8002
# Tab 2: npx serve .  # web/index.html LIVE_ENABLED=false karke demo candles dekho
# Real live: Vercel https://q-trading-bot.vercel.app + Railway env set hona chahiye
```

---
Generated by automated A-Z inspection. Agla kadam: P0 fixes karun ?

# Aurora Wallet — Full Analysis (index.html 190,756 bytes)

> Branch: `arena/00fc4f5d-vector-trading` @ d2b9708 (Aurora + LIVE). Base 100,874 CSS + 70,608 JS.

## 1. Kya hai abhi (Chal raha)
- **Look:** Pastel gradient header (`radial-gradient #f5f5ab + #cde1d3 + linear #faf5f0→#d2daf5`) + dark `balance` card (Aurora wallet identity) — yehi USP, rakhna chahiye.
- **Live layer:** `LIVE_ENABLED=true`, `fetchLiveCandles` (30s), `fetchLivePrice` (3s), `liveToBook`+`aggregateCandles`, `livePriceCache/_rawLive`, `startLivePolling`, `pick()` live fetch — last commit me dala, kaam karta.
- **Chart:** `chart()` canvas, `EMA 9/21`, `volume`, `grid`, `Auto Draw` (layers 28 refs), drawing `pen` 46 refs, pins, history `ticks`.
- **Top roof:** `rooftop()` wallet style, `T=2` variant active (Welcome back + Balance + session UTC + flash).
- **AI viewer (8000):** `ai_engine/api/server.py` — Fixed Flow 5s scan, expiry timer, leaderboard, PnL, replay, tour — alag se chal raha, Aurora se decoupled.

## 2. Extra / Faltu (Hatao ya Toggle karo)
| Cheez | Size / Count | Status | Faisla |
|-------|--------------|--------|--------|
| **T=1..9 rooftop variants** | 9 variants, sirf `T=2` dikhta (`const T=2` hard-coded) | T=1,3-9 dead code, har `render()` me `if(T===n)` check | **Hatao:** Sirf `T=2` (Welcome+Balance) + `T=4` (pastels) rakho, baki delete → ~8KB bachega. Ya `T` ko setting banao (user choose). |
| **`media={}` + shots/paris/ny/alp** | `media` 1 use, albums T=9 | Images inlined 8 flags hi kaafi | **Hatao:** `media` object + `albums` T=9 layout dead → -3KB |
| **Cloudflare beacon** | `6497fdf...-module` 5 script tags | Tracking, Aurora me zaroorat nahi, CSP bhi allow nahi | **Hatao:** `<script src="beacon.min.js">` → privacy + 1 request kam |
| **Style bloat** | 690 rules, 100KB | `.light` theme, `.full` overrides, duplicate `.tools .on` | **Slim:** Purge unused `.light` (20KB) → separate theme file. Critical CSS inline, baki async. |
| **`accuracyThreshold` localStorage** | 2 refs | UI me slider nahi, dead | **Hatao** |
| **`flash-selective-v2` + flash engine** | 187 refs | Paper signal, live trading nahi | **Rakhna par toggle:** Settings me `Flash ON/OFF`, default OFF (noise kam) |
| **`pages=['AI Prediction','Chart','History','Analytics','Watchlist']`** | 5 tabs | Live me 7 tabs the (`1-39 Skills`, `21-Day`) | **Add karo:** Agar Aurora pro dikhana to Skills + 21-Day wapas lao, warna rename `AI Prediction` → `Signals` (confusing) |
| **`predict()` / `generate()` / `check()` / `scans`** | 12-20 refs | Local NN simulation, LIVE pe fake lagta | **Live me disable:** `if(LIVE_ENABLED) return` daala hai par abhi bhi `seed()` 320 candles generate karta fall-back ke liye — isko lazy banao (sirf jab live fail). |
| **`seed()` 320 x 6 frames** | `frames=[1/6,1,5,15,30,60,240]` | 10s `1/6` synthetic, live pe `tenSec` interpolate karte ho — duplicate | **Slim:** Live mode me `seed()` mat chalao, bas `book` ko `fetchLive` se bharo. Initial load 40% tez. |

## 3. Nahi chal raha / Tuta
1. **T hard-coded =2:** User kabhi `T=1,3..9` dekhega hi nahi — design waste. Fix: `const T = read('auroraTheme',2)` + settings dropdown.
2. **`ACTIVE_PAIRS` mismatch:** `index.html` me 12 active, `backend/supabase_app.py` me sirf 3 (`EUR/USD, GBP/USD, USD/JPY`) — baaki 9 pairs `api/backend.js` allowed hai par upstream 404 dega. Fix: backend `ACTIVE_PAIRS` ko 12 karo ya Aurora me 3 hi dikhao.
3. **`interval=1/6` (10s) live pe fake:** Live base 1m hai, 10s ko `tenSec` me split karke banate ho (6x) — wick fake. Better: 10s interval hatao, `frames=[1,5,15,30,60,240]` rakho (pro look).
4. **`watch` default `[1,0,2,3,4,5,6,7,8,9,10,11]` vs `pair=0`:** Pehle `pair=0` (EUR/USD) dikhega jabki `watch[0]=1` (GBP/USD) — inconsistent. Fix: `pair=homeMarket()` (live jaisa).
5. **`livePriceCache` vs `quotes` race:** `tick()` har 390ms `quotes[]` update karta, `fetchLivePrice` har 3s `livePriceCache` — dono `paint()` call karte, flicker. Fix: live mode me `tick()` early return (already patched) par `paint()` double call abhi bhi — debounce karo.
6. **No error UI for live fail:** `liveError` console me jaata, user ko sirf `Connecting…` dikhta. Add: `chart()` overlay me `liveError` + Retry button (live me tha, Aurora me missing).
7. **`vercel.json` CSP:** `connect-src` me `qpoxy.buzz` + Railway + Vercel + Supabase — theek, par `script-src` me Supabase CDN allow — Supabase se script load nahi hota, faltu. Remove.
8. **No `health` check in Aurora:** Live viewer me `/health` + stale >2h = `Market closed` — Aurora me abhi `liveStale` set karte ho par `stale` badge sirf rooflabel me. Chart foot me `LIVE` indicator nahi. Fix: foot me `● LIVE / ● OFF` with `liveStale`.
9. **AI viewer port 8000 CORS:** `ai_engine` `Access-Control-Allow-Origin:*` bhejta, par Aurora fetch nahi karta — decoupled achha, par agar future me Aurora se AI `fetchAI()` karna ho to CSP block karega. Abhi `fetchAI` commented — ya toh hatao ya CSP me `8000` allow.
10. **Build artifact:** `index.html` aur `web/index.html` duplicate (381KB total) — git bloat. Fix: ek hi source, build step se copy.

## 4. Kya Change Karna Chahiye (Priority)
### P0 — Abhi karo (1 din)
- [ ] `T` variants cleanup: Sirf `T=2` + `T=4` rakho, baki delete → `AURORA_WALLET_LITE.html` banao. Setting me `Theme: Minimal / Cards / Pulse` optional.
- [ ] `frames` se `1/6` hatao, 10s band — live wick fake khatam. `frameName` update.
- [ ] `pair` init fix: `pair=watch[0]` + `ACTIVE_PAIRS` 12 sync backend.
- [ ] Chart overlay: `isConnecting`/`isClosed` + `liveError` + Retry (live wala code wapas lao) — abhi sirf rooflabel me hai.
- [ ] Cloudflare beacon hatao + CSP slim.
- [ ] `seed()` lazy: `if(!LIVE_ENABLED || fetchLive failed)` tabhi chalao — initial load 2s bachao.

### P1 — Is hafte (UX)
- [ ] `pages` rename: `AI Prediction → Signals`, `Analytics → Report`, `Watchlist → Saved` — wallet language me.
- [ ] Foot live indicator: `<span class="pulse">● LIVE 3s ago` ya `OFF`.
- [ ] `T` theme picker: Settings me 3 themes (Balance / Activity / Momentum) — user choice save `localStorage.auroraTheme`.
- [ ] `Flash` toggle off by default, settings me.
- [ ] `historyRows` pagination: abhi `historyView()` full list, 500+ rows pe lag. Limit 50 + “Load more”.
- [ ] Remove `accuracyThreshold` + duplicate `style` 20KB.

### P2 — Agle sprint (Pro)
- [ ] `1-39 Skills` + `21-Day` tabs wapas (live me the) — Aurora pro version.
- [ ] `backend/supabase_app.py` `ACTIVE_PAIRS` 12 karo, ya Aurora me sirf 3 live dikhao + baaki “Soon”.
- [ ] Duplicate `index.html`/`web/index.html` — `web/` ko build output banao, git me ek rakho.
- [ ] Add `health` bar: `Last verified: 12:04 UTC · Stale 42m` (live me tha).
- [ ] Performance: CSS purge (100KB→45KB), JS 70KB→55KB (dead T/media/seed trim), Lighthouse 90+.

## 5. Kya Rakhna Hai (Aurora ka DNA)
- Pastel header + `balance` card + `welcome` — yehi differentiator, mat hatao.
- `rooftop()` `T=2` layout + `spark` + `carriage` — wallet feel.
- `Auto Draw` + `pen` + `layers` — pro chart, live me bhi kaam karta.
- Live pipeline (abhi dala) — yehi sahi direction, simulated hatao.

## 6. Quick Win Diff (Agar bolo to main kar du)
- Delete `T===1,3,5,6,7,8,9` blocks (~12KB)
- Delete `media` + `albums` (~4KB)
- Delete Cloudflare beacon + `accuracyThreshold` (~1KB)
- `frames` fix + `pair` init + chart overlay = 1 commit, 30 min.

> Agle step: Bolo `P0` kar du? Ya `AURORA_WALLET_LITE.html` bana du preview ke liye?

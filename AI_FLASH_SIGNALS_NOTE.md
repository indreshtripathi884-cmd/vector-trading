# AI Signal aur Flash Signal — Note Down

**Branch:** `arena/00fc4f5d-vector-trading` | **Version:** v1797223300 (Live 14 Dec 2026)
**Repo:** vector-trading | **Market:** Live OTC · Real-time (LIVE_ENABLED=true, LIVE_LIMIT=800)

---

## 1) AI Signal (Qpoxy Ai • Live Prediction)

### Kya karta hai:
- **Skill Pool:** 1–33 skills + **Skill 39 = Auto skill improving** (nayi seekhi skill 39 me store hoti hai)
  - `SKILL_NAMES[34]='Auto Accuracy Boost'`, 35='Signal Stability Filter', 36='Multi-Timeframe Blend', 37='Adaptive Momentum Sync', 38='Reversal Guard Plus', 39='Auto skill improving'
- **Kaise seekhta hai:** Agar same jagah / same formation pe 2+ baar galat hua → auto-improve (weight 0.92x dampen, `skillWeights[id]` update, `skillMemory[sigKey].fails` track). 3 fails pe `autoMin` 72% ho jata hai.
- **Memory:** `skill39-memory-v1` me last 30 learnings, `daily-candles-YYYY-MM-DD` me har din ke candles (7 din tak), `daily-analysis-YYYY-MM-DD` me last 24h ka `hi/lo/range/avgVol/topSig`
- **Window:** Prediction se pehle **last 1 minute se last 3 hours** padhta hai (`hist3hForAI(i)` = 180 candles). Isi se `predictWithSkills(i)` chalta hai.
- **Generate flow:**
  1. User `Get Signal` (normal button, 1 tap) → `scans[pair]={start, min:threshold}` → UI: `Please Wait` + `0:00/2:00` + `Reading candles` bar (max 2 min `scanMs=120000`)
  2. `check()` har ~1s: `predictWithSkills` vs `predict` fallback → `conf` vs `required (autoMin 60-72%)`
  3. Milne pe `tickets[pair]={b:Buy/Sell, p:duration, d:entryPrice, t:start, conf, votes, skillIds, sigKey}` → UI: `↗ Buy / ↘ Sell` + `Entry 1.26618 · Expires in 5m (00:42 left)` + chart line
  4. `tick()` har 390ms countdown update + expiry pe `settle()` → Win/Loss/Flat → History pin

### Chart / UI par kya dikhta hai:
- **Upar Signal Card:** Heading `↗ Buy / ↘ Sell` (green #42dda8 / red #ff707e), Desc me entry + `Expires in 3m` + live `countdown` left, Params: `AI duration 30s-3m`, `Analysis window 800 candles · 12h`, `Auto Accuracy Rate`, `Live Market`
- **Neeche Button:** `Get Signal` → `Please Wait` (stop) → `Expires in 00:42` (live countdown)
- **Chart line:** Entry candle (dot + arrow `↗/↘`) se expiry candle tak horizontal line `#c0fa59` (2.2px), expiry pe vertical tick `┬`, label `AI 1.26618 → 5m` (#c0fa59 badge)
- **Pins:** Top `pinY` par `→ 5m ●` active green, history gray/green/red, Flash alag color

### Storage / Daily:
- `storeDailyCandles()` har 60s + load pe 8s, `dailyAnalyze24h()` 12s pe, 7 din trim
- `hist3hForAI` sirf AI ke liye, Flash alag

---

## 2) Flash Signal (Repeated Candle Only)

### Kya karta hai:
- **Skill:** Sirf **Repeated Candle** — 1–33 se bilkul isolated (`Flash uses ONLY Repeated Candle — never 1–33 or improvements`)
- **Logic:** `flashChoice(i)` → last `10s` candles ka shape exactly repeat dhoondta hai, `19/20` must agree → `votes*5%` accuracy
- **Duration:** Auto — past formation se `p` 1–30m khud choose karta hai, koi fixed schedule nahi
- **Trigger:** `flashTick(stamp)` har tick pe check, `3000ms` cooldown per pair, `flashStart()` agar shape mile → `flash={i,p,t,d,b,votes}` bana
- **Preemption:** Agar AI active ho aur Flash ko candle mile → **AI pause**, Flash chart le leta hai. `flashLocked` card dikhta hai: `⚡ FLASH · Repeated Candle Skill Only`
- **Past/Prediction visual unique:** `flashPin` pins (purple #b698ff / yellow #ffd60a), `flashWidget` box alag gradient `#1a2c33f7`, `flashPanel` me `Repeated Candle skill only — 19 of 20...` + `95% pattern agreement is not win probability`
- **Accuracy:** Beside votes, `flashes` history me `w correct · l incorrect`, `flashRate()` = `w/(w+l)%` else fallback `94.6%`
- **Expiry:** `endOf(flash)` pe `flashes.unshift({...a,exit:v,win:...})` → 10 tak store `flash-selective-v2`

### Chart / UI par kya dikhta hai:
- **Top FlashBox:** `Flash Signal` + `GBP/USD · Auto` + middle `we are Searching` + `Scanning…` (lime #c0fa59) → jab signal ho to `↗ Up / ↘ Down` + `votes*5% · 20`
- **Right:** `94.6% > Accuracy` (green #c0fa59)
- **Jab active:** Signal card replace → `flashLocked` with `Up/Down`, entry, duration, start/expiry UTC, `Flash Signal is running, Try Again` disabled button
- **Pins:** `flashPin` class, alag color, `⚡ FLASH` badge in `running()` modal

---

## 3) Common System

- **Market:** `LIVE_ENABLED=true`, `livePriceCache`, `liveStale`, `liveError`, `LIVE_LIMIT=800` (12h = 720+ buffer), `paint()` live tick patch `arr.at(-1).c/l/h`
- **Timeframes:** `frames=[1/6,1,5,15,30,60,240]` (10s,1m,5m...), `LIVE_LIMIT` based seed
- **History:** `historyRows` sorted `b.t-a.t`, `filtered()` + table
- **Get Signal Button:** `v1797223200` se normal button `onclick="generate(pair)"`, pehle swipe tha ab hata diya
- **Countdown:** `countdown(a)=mm:ss` via `endOf(a)-now()`, `clock()` + `tick()` update

---
*Ye note code se verified hai (web/index.html + index.html). Agle update pe yahi source of truth rahega.*

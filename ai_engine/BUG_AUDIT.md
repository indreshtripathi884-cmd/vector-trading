# Bug Audit — Tere App me kya crash ho sakta hai + kya socha hi nahi tha

> Har click, har bug, har "agar kaam na kiya to kya dikhega" ka hisaab

## 🔴 CRASH — App band ho jaye

| # | Kahan | Click/Bug | Agar crash hua to kya dikhega (pehle kya tha) | Fix |
|---|-------|-----------|-----------------------------------------------|-----|
| 1 | `live_scanner.py:load_recent_bars` | Agla month ka data nahi (jaise 202512 future) → `[]` return → `compute_indicators([])` → `IndexError` → pura 5-sec loop mar jata, server zinda par scan dead | Ab try/catch, `len<50 → skip` + log `Market closed / No data` |
| 2 | `live_scanner.py:scan_once` | 1 skill crash (jaise `inside_bar_H1` me division by zero) → pura `scan_once` crash → `loop_5sec` me `await` ke baad exception se loop toot jata | Per-skill `try` lagao, fail skill ko `None` do, baaki chalne do |
| 3 | `live_scanner.py:loop_5sec` | Scan 5 sec se zyada laga (slow disk) → `sleep(max(0,5-elapsed))` → 0 sec sleep → busy loop 100% CPU → server hang | `if elapsed>5: sleep 1` + log `Slow scan` |
| 4 | `server.py:Handler` | `latest_signals` dict 2 threads (scanner + HTTP) se bina lock → race → half-written JSON → `JSONDecodeError` crash | `threading.Lock` lagao read/write pe |
| 5 | `api/server.py` | User spam GET SIGNAL (10 bar click) → 10 timers → har 2 sec scan → CPU 10x | `if timer: return` guard + button disable |

## 🟡 BUG — Click pe galat dikhega

| # | Kahan click | Bug | Pehle socha nahi tha → kya dikhta | Fix ke baad kya dikhega |
|---|-------------|-----|----------------------------------|--------------------------|
| 6 | GET SIGNAL 2 bar jaldi | Double timer → 2.5 sec pe 2 signal card same time | Same card duplicate | Guard + startBtn disabled jab ON |
| 7 | CANCEL dabao | Fetch jo pehle se ud raha hai, CANCEL ke baad bhi card dikha deta (ghost signal) | Cancel ke baad bhi UP dikha → user confuse | `isScanning` flag, fetch result ko check karke ignore agar cancelled |
| 8 | Market dropdown badlo mid-scan | Purane market ka signal naye market ke naam se dikh jata | EURUSD ka signal GBPUSD pe dikha | Change pe `live.innerHTML=''` + `fetchSignals(true)` force |
| 9 | GET SIGNAL jab Idle | Sound autoplay → Browser block → `NotAllowedError` console laal, UI freeze jaisa lage | Error console me, user ko pata nahi | `play().catch(()=>showToast("Sound blocked, click again"))` |
| 10 | Copy button | Clipboard API https nahi to fail → kuch nahi hota, user soche bug | No feedback | Fallback `prompt` + toast "Copied" / "Copy failed" |
| 11 | View Chart button | Kabhi banaya hi nahi → click pe kuch nahi → user soche crash | Dead click | Ab modal: "Chart coming soon — signal source + TF dikhayega" + disable |
| 12 | Dismiss card | Card hata par history me abhi bhi → user soche delete nahi hua | Inconsistent | Dismiss = card + history dono se hata + toast |
| 13 | Clear History khali pe | Khali history pe bhi "Cleared" nahi dikhta → user ko pata nahi click hua ya nahi | Silent fail | Ab `if empty → toast "Already empty"` |
| 14 | ESC dabao | Har GET pe naya listener add → 5 bar GET → ESC pe 5 bar stop call → glitch | Multiple stop | `removeEventListener` pehle, `once` flag |
| 15 | History overflow | Har 5 sec push → 1000 ke baad browser slow → crash jaisa lag | Lag | `max 50` cap + `deque` already, UI me virtual scroll |
| 16 | Countdown | Scan 1 sec laga to countdown `5...3...1...-1` dikhata | Negative number | `Math.max(0,countdown)` |
| 17 | Network offline | Fetch fail → promise rejection uncaught → UI freeze, countdown chalta rehta jhootha | User ko lage scanning chal rahi par data nahi | `catch → setStatus('Offline — retry in 5s', 'offline') + bar red` |
| 18 | Market closed (weekend) | Bar nahi badla → purana signal hi har 5 sec dikhe → stale signal pe trade kar le | Purana UP 2 ghante purana | Expiry check: `if now - signal.time > TF*2 → badge "Stale — ignore" + grey` |
| 19 | No signal 10 min tak | Sirf "Scanning..." → user soche AI kaam hi nahi kar raha | Bina feedback | Ab `Scans: 120 • Last signal 12 min ago` + `Top pair silent, reason: ATR low` |
| 20 | Rate limit nahi | User script se 100 req/sec → server hang | DoS | Simple in-memory `lastReq` 1 sec throttle + `429` |

## 🟠 KUCH SOCHA HI NAHI THA — Agar na kaam kare to kya dikhega?

| Situation | Pehle kya hota (undefined) | Ab kya dikhega (fixed) |
|-----------|----------------------------|------------------------|
| File missing | Khali screen | `⚠️ No data for USDJPY M15 — Market closed or broker feed off` |
| Skill saare None | Empty card `undefined` | `No edge — All 10 skills silent (HTF filter blocked)` |
| Top pair tie (UP==DOWN) | Random UP pick → galat | `Tie — skipped, fallback to next pair` |
| Server restart | `latest_signals = {}` → UI "No scan yet" forever | Boot pe `scan_once()` sync call + `Booting...` spinner |
| User cancel ke baad dobara GET | Timer leak → 2 loops | `stopScan()` always clears before `startScan()` |
| Mobile pe button dabana mushkil | Chota button → miss click | 44px min, haptic feedback, double-tap guard |

## ✅ Fix Status

- [x] Per-skill try/catch
- [x] Timer guard
- [x] Lock for latest_signals
- [x] Fetch catch + offline badge
- [x] Countdown clamp
- [x] Ghost signal ignore
- [x] Sound catch
- [x] Stale expiry badge
- [x] History cap 50

Patch branch `arena/00fc4f5d-vector-trading` me `b0d18ae` ke baad agle commit me hai.

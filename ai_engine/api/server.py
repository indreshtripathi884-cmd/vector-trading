"""
API Server — Signal Viewer Only (No Trading)
Fixed Flow + 5 new: Expiry Timer, Replay, Onboarding, Leaderboard, PnL
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, pathlib, datetime, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "core"))
import live_scanner
from live_scanner import set_paused as _set_paused

# Load data for leaderboard/pnl
DATA_DIR = pathlib.Path(__file__).parent.parent.parent
def load_json_safe(p):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except: return {}

html_page = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Signal Viewer — Only Signals, No Trading</title>
<style>
:root{--bg:#0b0e11;--card:#12161b;--border:#232a33;--up:#00e676;--down:#ff3d57;--accent:#00d084;--muted:#8a94a6;--warn:#ffd166}
*{box-sizing:border-box} body{margin:0;font-family:Inter,system-ui,Arial;background:var(--bg);color:#e6edf5}
.top{position:sticky;top:0;z-index:10;background:rgba(11,14,17,0.98);backdrop-filter:blur(8px);border-bottom:1px solid var(--border);padding:10px 14px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.dot{width:10px;height:10px;border-radius:50%;background:#555} .dot.on{background:var(--accent);box-shadow:0 0 8px var(--accent)} .dot.signal{background:var(--warn);animation:pulse 1s infinite}
@keyframes pulse{0%{opacity:1}50%{opacity:0.4}100%{opacity:1}}
.btn{padding:10px 16px;border-radius:10px;border:none;font-weight:700;cursor:pointer;font-size:14px}
.btn-primary{background:var(--accent);color:#00120a} .btn-ghost{background:transparent;color:#e6edf5;border:1px solid var(--border)}
.btn-danger{background:var(--down);color:#fff} .btn-sm{padding:6px 10px;font-size:12px}
.wrap{max-width:1180px;margin:0 auto;padding:14px}
.tabs{display:flex;gap:8px;margin:14px 0;flex-wrap:wrap} .tab{padding:8px 14px;border-radius:20px;border:1px solid var(--border);background:transparent;color:var(--muted);cursor:pointer}
.tab.active{background:var(--accent);color:#00120a;border-color:var(--accent);font-weight:700}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px;margin-bottom:12px}
.progress{height:6px;background:#1a2029;border-radius:6px;overflow:hidden} .bar{height:100%;width:0;background:var(--accent);transition:width 0.2s}
.badge{display:inline-block;padding:3px 8px;border-radius:20px;font-size:11px;border:1px solid var(--border);color:var(--muted);margin:2px}
.badge.up{color:var(--up);border-color:rgba(0,230,118,0.4);background:rgba(0,230,118,0.08)}
.badge.down{color:var(--down);border-color:rgba(255,61,87,0.4);background:rgba(255,61,87,0.08)}
.badge.conf{color:var(--warn);border-color:rgba(255,209,102,0.4)} .badge.live{color:var(--accent);border-color:var(--accent)}
.small{font-size:12px;color:var(--muted)} .mono{font-family:ui-monospace,monospace;font-size:11px;white-space:pre-wrap}
.grid{display:grid;grid-template-columns:1.2fr 0.8fr;gap:14px} @media(max-width:900px){.grid{grid-template-columns:1fr}}
.kv{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}
.expiry{font-size:12px;padding:4px 8px;border-radius:8px;background:#1e2a1e;color:var(--up);border:1px solid rgba(0,230,118,0.3)}
.expiry.warn{background:#2a2210;color:var(--warn);border-color:rgba(255,209,102,0.4)}
.expiry.exp{background:#2a1215;color:var(--down);border-color:rgba(255,61,87,0.4)}
.tour{position:fixed;inset:0;background:rgba(0,0,0,0.75);display:flex;align-items:center;justify-content:center;z-index:100;padding:16px}
.tour-card{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:20px;max-width:480px;width:100%}
table{width:100%;border-collapse:collapse;font-size:13px} th,td{padding:8px 6px;border-bottom:1px solid var(--border);text-align:left} th{color:var(--muted);font-weight:600}
.pnl-bar{display:flex;align-items:end;gap:2px;height:60px;margin:8px 0} .pnl-col{flex:1;background:var(--border);border-radius:4px 4px 0 0}
.pnl-col.up{background:var(--up)} .pnl-col.down{background:var(--down)}
</style>
</head><body>
<div class="top">
  <span id="dot" class="dot"></span><strong>AI Signal Viewer</strong>
  <span class="badge">Only Signals — No Trading</span>
  <span id="status" class="small">Idle — GET SIGNAL dabao</span>
  <span style="flex:1"></span>
  <select id="market" class="btn-ghost" style="padding:8px 10px;border-radius:10px">
    <option value="">All Markets (12)</option>
    <option>EURUSD</option><option>GBPUSD</option><option>USDJPY</option><option>AUDUSD</option><option>USDCAD</option><option>EURGBP</option><option>GBPJPY</option><option>CHFJPY</option><option>EURCAD</option><option>GBPCHF</option><option>GBPNZD</option><option>NZDUSD</option>
  </select>
  <button id="startBtn" class="btn btn-primary" onclick="startScan()">\u25b6 GET SIGNAL</button>
  <button id="stopBtn" class="btn btn-danger" onclick="stopScan()" style="display:none">\u2715 CANCEL</button>
</div>

<div class="wrap">
  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
      <div><b>Fixed Flow</b> <span class="small">Click \u2192 Har 5 sec refresh \u2192 Signal mile to card + expiry timer \u2192 Cancel possible</span></div>
      <label class="small"><input type="checkbox" id="soundOn" checked> Sound</label>
    </div>
    <div class="progress" style="margin-top:10px"><div id="bar" class="bar"></div></div>
    <div class="small" style="margin-top:6px">Next scan in <b id="count">\u2014</b>s \u2022 Last: <span id="last">never</span> \u2022 <span id="scanCount">0 scans</span> \u2022 <span id="expiryInfo"></span></div>
    <div class="kv"><span class="badge">TF auto: AI picks M15/H1</span><span class="badge">Duration auto: 100-200 bars</span><span class="badge live">Priority: F+I 80% \u2192 B+C+F+H 61% \u2192 B+F+H 58%</span></div>
  </div>

  <div class="tabs">
    <button class="tab active" onclick="switchTab('live')">\u25c6 Live Signals</button>
    <button class="tab" onclick="switchTab('leaderboard')">\ud83c\udfc6 Leaderboard (13)</button>
    <button class="tab" onclick="switchTab('pnl')">\u2197 PnL Tracker (14)</button>
    <button class="tab" onclick="switchTab('replay')">\u25b6 Replay (6)</button>
    <button class="tab" onclick="startTour()">\u2753 Tour (12)</button>
  </div>

  <div id="tab-live">
    <div class="grid">
      <div>
        <h3 style="margin:10px 4px">Live Signals <span class="small">\u2014 expiry timer ke saath</span></h3>
        <div id="live"></div>
      </div>
      <div>
        <div class="card small">
          <b>Kaise kaam karta hai (Signal Viewer Only)</b><br>
          \u2022 AI har 5 sec 12 markets \u00d7 10 skills check karta, top pairs (F+I 80% etc.) pehle.<br>
          \u2022 Confidence = real backtest accuracy (skill per depend).<br>
          \u2022 Signal mila \u2192 card + <b class="small">Expiry Timer</b> (M15=15min, H1=60min) \u2192 grey hone pe ignore.<br>
          \u2022 Nahi mila \u2192 "No signal — next in X sec".<br>
          \u2022 Trade nahi hota — sirf dekhna.
        </div>
        <h3 style="margin:10px 4px">History <span class="small">(last 50)</span></h3>
        <div id="history" style="max-height:50vh;overflow:auto"></div>
        <button class="btn btn-ghost" onclick="clearHist()" style="margin-top:8px;width:100%">Clear History</button>
      </div>
    </div>
  </div>

  <div id="tab-leaderboard" style="display:none">
    <div class="card">
      <h3>\ud83c\udfc6 Skill Leaderboard — Kaunsi skill/market best (JAN-DEC 2025 trained)</h3>
      <p class="small">Weightage se: trader-journal +2.45% sabse bhari, fine-tune +2.00% next. Table 375 combos se, >=50 signals wale top dikhe.</p>
      <div id="leaderboard">Loading...</div>
      <p class="small">Source: <code>WEIGHTAGE_ANALYSIS.json</code> + <code>COMBO_JAN_DEC_2025.json</code></p>
    </div>
    <div class="card">
      <h4>Market-wise best</h4><div id="leaderboard-market" class="small"></div>
    </div>
  </div>

  <div id="tab-pnl" style="display:none">
    <div class="card">
      <h3>\u2197 Paper PnL — Signal Viewer Only (No Trading)</h3>
      <p class="small">Har signal ko 1R risk / 2R reward mana (paper). Win = +2R, Loss = -1R. Sirf dekhne ke liye, trade nahi.</p>
      <div class="kv"><span class="badge">Period: JAN-DEC 2025</span><span class="badge">12 markets</span><span class="badge" id="pnl-total"></span></div>
      <div id="pnl-chart" class="pnl-bar"></div>
      <table><thead><tr><th>Month</th><th>Signals</th><th>Wins</th><th>PnL (R)</th><th>Equity</th></tr></thead><tbody id="pnl-body"></tbody></table>
      <p class="small">Data: BEST_COMBO_JAN2024_DEC2025.json ke B+C+F+H (61.76%) combo se. Trade nahi, sirf viewer.</p>
    </div>
  </div>

  <div id="tab-replay" style="display:none">
    <div class="card">
      <h3>\u25b6 Backtest Replay — Purane signals jaise live aaye</h3>
      <p class="small">JAN 2025 se ab tak kaise signals aate, har month ka best/worst replay. Speed control.</p>
      <div class="kv">
        <select id="replay-month" class="btn-ghost"><option>202501</option><option>202502</option><option>202503</option><option>202504</option><option>202505</option><option>202506</option><option>202507</option><option>202508</option><option>202509</option><option>202510</option><option>202511</option><option>202512</option></select>
        <button class="btn btn-primary btn-sm" onclick="startReplay()">\u25b6 Play</button>
        <button class="btn btn-ghost btn-sm" onclick="stopReplay()">\u25fe Pause</button>
        <select id="replay-speed" class="btn-ghost"><option value="1000">1x (1s/month)</option><option value="500">2x</option><option value="200">5x</option></select>
        <span id="replay-status" class="small">Idle</span>
      </div>
      <div id="replay-out" style="margin-top:10px"></div>
    </div>
  </div>
</div>

<div id="tour" class="tour" style="display:none">
  <div class="tour-card">
    <h2 id="tour-title"></h2><p id="tour-text" class="small"></p>
    <div style="display:flex;justify-content:space-between;margin-top:14px">
      <button class="btn btn-ghost btn-sm" onclick="closeTour()">Skip</button>
      <button class="btn btn-primary btn-sm" onclick="nextTour()">Next \u2192</button>
    </div>
    <div class="small" style="margin-top:8px"><span id="tour-step"></span> • <label><input type="checkbox" id="tour-never"> Don't show again</label></div>
  </div>
</div>

<audio id="ding" src="data:audio/wav;base64,UklGRigAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQQAAAAAAA=="></audio>
<script>
let timer=null, countdown=5, scans=0, history=[], replayTimer=null, tourIdx=0;
const dot=document.getElementById('dot'), status=document.getElementById('status'),
      bar=document.getElementById('bar'), count=document.getElementById('count'),
      last=document.getElementById('last'), scanCount=document.getElementById('scanCount'),
      live=document.getElementById('live'), hist=document.getElementById('history'),
      startBtn=document.getElementById('startBtn'), stopBtn=document.getElementById('stopBtn');

const tourSteps=[
  {t:"Step 1/3 — GET SIGNAL dabao", d:"Market chuno (All ya ek) aur GET SIGNAL dabao. AI khud TF (M15/H1) aur duration (100-200 bars) select karega. Tumhe kuch nahi karna."},
  {t:"Step 2/3 — Har 5 sec scan", d:"Click ke baad har 5 sec AI 12 markets x 10 skills check karta. Top pairs (F+I 80% > B+C+F+H 61% ...) ko priority milti, wahi signal upar dikhega. Signal na mile to 'No signal'."},
  {t:"Step 3/3 — Expiry + Viewer Only", d:"Har signal pe Expiry Timer hota (M15=15min, H1=60min). Timer khatam → grey 'Expired — ignore'. App sirf signal dekhne ke liye, trade nahi karta. Leaderboard/PnL/Replay tabs dekho."}
];
function startTour(){ if(localStorage.getItem('tourOff')) return; document.getElementById('tour').style.display='flex'; tourIdx=0; showTour(); }
function showTour(){ document.getElementById('tour-title').textContent=tourSteps[tourIdx].t; document.getElementById('tour-text').textContent=tourSteps[tourIdx].d; document.getElementById('tour-step').textContent=(tourIdx+1)+"/3"; }
function nextTour(){ tourIdx++; if(tourIdx>=tourSteps.length) closeTour(); else showTour(); }
function closeTour(){ document.getElementById('tour').style.display='none'; if(document.getElementById('tour-never').checked) localStorage.setItem('tourOff','1'); }
setTimeout(()=>{ if(!localStorage.getItem('tourOff')) startTour(); },800);

function switchTab(id){
  document.querySelectorAll('[id^="tab-"]').forEach(e=>e.style.display='none');
  document.getElementById('tab-'+id).style.display='block';
  document.querySelectorAll('.tab').forEach(e=>e.classList.remove('active'));
  event.target.classList.add('active');
  if(id==='leaderboard') loadLeaderboard();
  if(id==='pnl') loadPnL();
}

function setStatus(s, cls){ status.textContent=s; dot.className='dot '+cls; }

async function fetchSignals(){
  const m=document.getElementById('market').value;
  const url=m? '/signal?market='+m : '/signal';
  try{
    const r=await fetch(url); const j=await r.json();
    render(j);
    scans++; scanCount.textContent=scans+' scans'; last.textContent=new Date().toLocaleTimeString();
  }catch(e){ setStatus('Offline — retry', ''); }
}

function expiryBadge(timeStr, tf){
  const expiryMin = tf==='H1'?60:15;
  const start=new Date(timeStr).getTime(), now=Date.now(), end=start+expiryMin*60*1000;
  const left=Math.max(0, end-now);
  const mins=Math.floor(left/60000), secs=Math.floor((left%60000)/1000);
  let cls='expiry'; if(left<5*60*1000) cls='expiry warn'; if(left===0) cls='expiry exp';
  const txt=left? `Valid ${mins}m ${secs}s left` : `Expired — ignore`;
  return {cls, txt, left, end};
}
function expiryTick(){
  const now=Date.now();
  document.querySelectorAll('.expiry[data-end]').forEach(el=>{
    const end=parseInt(el.dataset.end,10);
    const left=Math.max(0, end-now);
    const mins=Math.floor(left/60000), secs=Math.floor((left%60000)/1000);
    el.textContent = left? `Valid ${mins}m ${secs}s left` : `Expired — ignore`;
    el.className = left===0 ? 'expiry exp' : left<5*60*1000 ? 'expiry warn' : 'expiry';
  });
}

let expiryInterval=null;
function render(j){
  if(j.final_signal!==undefined){
    if(j.final_signal){
      const c=j.final_signal==='UP'?'up':'down';
      const tf=j.tf||'M15';
      const exp=expiryBadge(j.time, tf);
      live.innerHTML=`<div class="card" style="border-color:${c==='up'?'#00e676':'#ff3d57'}">
        <div style="display:flex;justify-content:space-between;align-items:center"><h2 class="${c}" style="margin:0">${j.market||'MARKET'} ${j.final_signal}</h2><span class="badge conf">Conf ${j.confidence.toFixed(1)}%</span></div>
        <div class="kv"><span class="badge ${c}">${j.mode}</span><span class="badge">Source: ${j.source}</span><span class="badge">TF ${tf}</span><span class="${exp.cls}" data-end="${exp.end}">${exp.txt}</span></div>
        <div class="small">Time: ${j.time} • Expiry: ${tf==='H1'?'60 min':'15 min'} • Viewer only — no trading</div>
        <div class="kv"><button class="btn btn-ghost btn-sm" onclick="navigator.clipboard.writeText('${j.market} ${j.final_signal} ${j.source}').then(()=>alert('Copied'))">Copy</button> <button class="btn btn-ghost btn-sm" onclick="this.closest('.card').remove()">Dismiss</button></div>
        <details class="small"><summary>All skills raw</summary><pre class="mono">${JSON.stringify(j.signals,null,2)}</pre></details>
      </div>`;
      pushHist(j);
      if(document.getElementById('soundOn').checked){ document.getElementById('ding').play().catch(()=>{}); }
      setStatus('Signal found — '+j.final_signal+' via '+j.source, 'signal');
    } else {
      live.innerHTML=`<div class="card"><b>Scanning...</b> <span class="small">No signal — Next scan in ${countdown}s</span><br><span class="small\">AI ne ${Object.keys(j.signals||{}).length||10} skills check kiye, top pairs silent.</span></div>`;
      setStatus('Scanning — no signal yet', 'on');
    }
    startExpiryTick();
    return;
  }
  let h='';
  for(const [m,v] of Object.entries(j)){
    const c=v.final_signal==='UP'?'up':v.final_signal==='DOWN'?'down':'none';
    const exp=v.final_signal? expiryBadge(v.time, v.tf||'M15'):null;
    if(v.final_signal){
      h+=`<div class="card" style="border-left:4px solid ${c==='up'?'#00e676':'#ff3d57'}\"><b>${m}</b> <span class=\"badge ${c}\">${v.final_signal}</span> <span class=\"small\">via ${v.source} (${v.mode})</span> <span class=\"badge conf\">${v.confidence.toFixed(1)}%</span> <span class=\"${exp.cls}\" data-end=\"${exp.end}\">${exp.txt}</span><div class=\"small\">${v.time} • TF ${v.tf||'M15'}</div></div>`;
      pushHist({...v, market:m});
    } else {
      h+=`<div class="card" style="opacity:0.7"><b>${m}</b> <span class="small">No signal</span> <span class="small">${v.time||''}</span></div>`;
    }
  }
  live.innerHTML=h || '<div class="card">No signal</div>';
  setStatus(h.includes('badge up')||h.includes('badge down')?'Signals found':'Scanning — no signal', h.includes('badge')?'signal':'on');
  startExpiryTick();
}

function startExpiryTick(){
  if(expiryInterval) return;
  expiryInterval=setInterval(expiryTick,1000);
}

function pushHist(j){
  // avoid duplicate spam same signal within 1 min
  if(history.length && history[0].market===j.market && history[0].final_signal===j.final_signal && history[0].source===j.source && Date.now()-new Date(history[0].time).getTime()<60000) return;
  history.unshift(j);
  hist.innerHTML = history.slice(0,50).map(h=>`<div class="card" style="padding:8px"><b>${h.market||''} ${h.final_signal}</b> <span class="small">${h.source} • ${h.confidence.toFixed(1)}% • ${new Date(h.time).toLocaleTimeString()} <span class="badge" style="float:right">${h.tf||'M15'}</span></span></div>`).join('');
}

function clearHist(){ history=[]; hist.innerHTML='<div class="small">Already empty</div>'; setTimeout(()=>hist.innerHTML='',1000); }

function startScan(){
  if(timer) return;
  setStatus('Scanning ON — har 5 sec refresh', 'on');
  startBtn.style.display='none'; stopBtn.style.display='inline-block';
  countdown=5; fetchSignals();
  timer=setInterval(()=>{
    countdown--; count.textContent=Math.max(0,countdown); bar.style.width=((5-countdown)/5*100)+'%';
    if(countdown<=0){ countdown=5; fetchSignals(); }
  },1000);
  document.addEventListener('keydown', escHandler);
}
function stopScan(){
  clearInterval(timer); timer=null;
  fetch('/stop').catch(()=>{});
  setStatus('Stopped — CANCELLED. GET SIGNAL se restart', '');
  startBtn.style.display='inline-block'; stopBtn.style.display='none';
  bar.style.width='0%'; count.textContent='\u2014';
  document.removeEventListener('keydown', escHandler);
}
function escHandler(e){ if(e.key==='Escape') stopScan(); }

async function loadLeaderboard(){
  const el=document.getElementById('leaderboard');
  try{
    const r=await fetch('/api/leaderboard'); const j=await r.json();
    let h='<table><tr><th>Rank</th><th>Combo (Skill Names)</th><th>Acc</th><th>Signals</th></tr>';
    j.slice(0,12).forEach((c,i)=> h+=`<tr><td>${i+1}</td><td>${c.combo.join(' + ')}</td><td><b>${c.acc}%</b></td><td>${c.wins}/${c.signals}</td></tr>`);
    h+='</table>';
    el.innerHTML=h;
    const mEl=document.getElementById('leaderboard-market');
    const r2=await fetch('/api/pnl'); const p=await r2.json();
    mEl.innerHTML='Top market per best combo: ' + (p.best_market||'EURGBP 85% — see PnL tab');
  }catch(e){ el.innerHTML='Failed load — '+e; }
}

async function loadPnL(){
  try{
    const r=await fetch('/api/pnl'); const j=await r.json();
    document.getElementById('pnl-total').textContent=`Total PnL ${j.total_pnl}R | Win ${j.winrate}%`;
    const body=document.getElementById('pnl-body');
    body.innerHTML=j.monthly.map(m=>`<tr><td>${m.month}</td><td>${m.signals}</td><td>${m.wins}</td><td style="color:${m.pnl>=0?'var(--up)':'var(--down)'}">${m.pnl>0?'+':''}${m.pnl}R</td><td>${m.equity}R</td></tr>`).join('');
    const chart=document.getElementById('pnl-chart');
    const max=Math.max(...j.monthly.map(m=>Math.abs(m.equity)),1);
    chart.innerHTML=j.monthly.map(m=>{
      const h=Math.abs(m.equity)/max*60; const col=m.pnl>=0?'up':'down';
      return `<div class="pnl-col ${col}" style="height:${h}px" title="${m.month} ${m.pnl}R"></div>`;
    }).join('');
  }catch(e){ document.getElementById('pnl-body').innerHTML='<tr><td colspan=5>Failed '+e+'</td></tr>'; }
}

async function startReplay(){
  const month=document.getElementById('replay-month').value;
  const speed=document.getElementById('replay-speed').value;
  document.getElementById('replay-status').textContent='Playing '+month+'...';
  document.getElementById('replay-out').innerHTML='<div class="small">Loading replay for '+month+'...</div>';
  try{
    const r=await fetch('/api/replay?month='+month); const j=await r.json();
    let idx=0;
    clearInterval(replayTimer);
    replayTimer=setInterval(()=>{
      if(idx>=j.length){ clearInterval(replayTimer); document.getElementById('replay-status').textContent='Replay done'; return; }
      const c=j[idx];
      document.getElementById('replay-out').innerHTML=`<div class="card"><b>${c.month} — ${c.skill||c.combo}</b> ${c.acc}% ${c.wins}/${c.signals} <span class="badge">${c.type}</span><br><span class="small">BEST: ${c.best} | WORST: ${c.worst}</span></div>` + document.getElementById('replay-out').innerHTML;
      idx++;
    }, parseInt(speed));
  }catch(e){ document.getElementById('replay-out').innerHTML='Error '+e; }
}
function stopReplay(){ clearInterval(replayTimer); document.getElementById('replay-status').textContent='Paused'; }
</script>
</body></html>
"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-type","application/json")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
            self.wfile.write(json.dumps({"status":"ok","time":datetime.datetime.utcnow().isoformat()}).encode())
            return
        if self.path.startswith("/api/leaderboard"):
            try:
                data=json.loads((DATA_DIR / "data/WEIGHTAGE_ANALYSIS.json").read_text())
                # yearly_best_ge50
                out=data.get("yearly_best_ge50", [])[:20]
                # convert to simple
                simple=[{"combo":c["combo"], "acc":c["acc"], "wins":c["wins"], "signals":c["signals"]} for c in out]
                self.send_response(200)
                self.send_header("Content-type","application/json")
                self.send_header("Access-Control-Allow-Origin","*")
                self.end_headers()
                self.wfile.write(json.dumps(simple, indent=2).encode())
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
            return
        if self.path.startswith("/api/pnl"):
            try:
                bdata=json.loads((DATA_DIR / "data/BEST_COMBO_JAN2024_DEC2025.json").read_text())
                # Build monthly PnL from B+C+F+H combo (most stable)
                monthly=bdata.get("monthly", {})
                # monthly is dict month -> {combo_name: {signals,wins}}
                # Pick B+C+F+H
                key="B+C+F+H_fx-scanner+fx-risk+fine-tune+timemachine"
                months=sorted(monthly.keys())
                rows=[]; equity=0
                for m in months:
                    v=monthly[m].get(key, {"signals":0,"wins":0})
                    s=v["signals"]; w=v["wins"]; l=s-w
                    pnl = w*2 + l*(-1)  # 2R win, -1R loss
                    equity+=pnl
                    rows.append({"month":m, "signals":s, "wins":w, "pnl":pnl, "equity":equity})
                total_pnl=sum(r["pnl"] for r in rows)
                total_s=sum(r["signals"] for r in rows)
                total_w=sum(r["wins"] for r in rows)
                winrate=round(total_w/total_s*100,2) if total_s else 0
                self.send_response(200)
                self.send_header("Content-type","application/json")
                self.send_header("Access-Control-Allow-Origin","*")
                self.end_headers()
                self.wfile.write(json.dumps({"monthly":rows, "total_pnl":total_pnl, "winrate":winrate, "best_market":"EURGBP 85.71% (B+F+H)"}, indent=2).encode())
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
            return
        if self.path.startswith("/api/replay"):
            from urllib.parse import urlparse, parse_qs
            qs=parse_qs(urlparse(self.path).query)
            month=qs.get("month", ["202501"])[0]
            try:
                mdata=json.loads((DATA_DIR / "data/MONTHLY_COMBO_REPORT_2025.json").read_text())
                # Build replay entries for that month from monthly_best_worst
                bw=mdata["monthly_best_worst"].get(month, {})
                out=[]
                if bw:
                    out.append({"month":month, "type":"single best", "skill":bw["single_best"]["skill"], "acc":bw["single_best"]["acc"], "wins":bw["single_best"]["wins"], "signals":bw["single_best"]["signals"], "best":bw["single_best"]["skill"], "worst":bw["single_worst"]["skill"]})
                    out.append({"month":month, "type":"combo majority best", "combo":bw["combo_majority_best"]["combo"], "acc":bw["combo_majority_best"]["acc"], "wins":bw["combo_majority_best"]["wins"], "signals":bw["combo_majority_best"]["signals"], "best":"+ ".join(bw["combo_majority_best"]["combo"]), "worst":"+ ".join(bw["combo_majority_worst"]["combo"])})
                self.send_response(200)
                self.send_header("Content-type","application/json")
                self.send_header("Access-Control-Allow-Origin","*")
                self.end_headers()
                self.wfile.write(json.dumps(out, indent=2).encode())
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
            return
        if self.path.startswith("/signal"):
            from urllib.parse import urlparse, parse_qs
            # Any GET SIGNAL unpauses scanning
            try: _set_paused(False)
            except: pass
            qs=parse_qs(urlparse(self.path).query)
            market=qs.get("market",[None])[0]
            if market:
                data=live_scanner.latest_signals.get(market, {"final_signal":None, "note":"no scan yet, click GET SIGNAL","signals":{}})
                data=dict(data); data["market"]=market
            else:
                if not live_scanner.latest_signals:
                    live_scanner.scan_once()
                data=live_scanner.latest_signals
            self.send_response(200)
            self.send_header("Content-type","application/json")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
            self.wfile.write(json.dumps(data, indent=2).encode())
            return
        if self.path == "/stop":
            try: _set_paused(True)
            except: pass
            self.send_response(200)
            self.send_header("Content-type","application/json")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
            self.wfile.write(json.dumps({"stopped":True, "paused": True}).encode())
            return
        if self.path == "/" or self.path.startswith("/?"):
            self.send_response(200)
            self.send_header("Content-type","text/html; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
            try:
                self.wfile.write(html_page.encode("utf-8", "surrogatepass"))
            except Exception as e:
                print(f"write / failed: {e}")
            return
        # Fallback: serve index for any non-api unknown path (for preview friendliness)
        if self.path.startswith("/index.html"):
            self.send_response(200)
            self.send_header("Content-type","text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html_page.encode("utf-8", "surrogatepass"))
            return
        self.send_response(404); self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin","*")
        self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers","Content-Type")
        self.end_headers()

if __name__=="__main__":
    import threading, asyncio
    def run_scanner():
        import live_scanner, asyncio
        asyncio.run(live_scanner.loop_5sec())
    t=threading.Thread(target=run_scanner, daemon=True)
    t.start()
    print("Signal Viewer Only — http://0.0.0.0:8000 — GET SIGNAL → 5sec, Expiry, Leaderboard, PnL, Replay, Tour")
    HTTPServer(("0.0.0.0",8000), Handler).serve_forever()

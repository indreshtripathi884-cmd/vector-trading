"""
API Server — Fixed Flow: Click → Har 5 sec refresh, Cancel possible, UI polished
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, pathlib, datetime, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "core"))
import live_scanner

html_page = b"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Signal Engine — Auto TF, 5-sec Scan</title>
<style>
:root{--bg:#0b0e11;--card:#12161b;--border:#232a33;--up:#00e676;--down:#ff3d57;--accent:#00d084;--muted:#8a94a6}
*{box-sizing:border-box} body{margin:0;font-family:Inter,system-ui,Arial;background:var(--bg);color:#e6edf5}
.top{position:sticky;top:0;background:rgba(11,14,17,0.95);backdrop-filter:blur(8px);border-bottom:1px solid var(--border);padding:12px 16px;display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.dot{width:10px;height:10px;border-radius:50%;background:#555;display:inline-block} .dot.on{background:var(--accent);box-shadow:0 0 8px var(--accent)} .dot.signal{background:#ffcc00;animation:pulse 1s infinite}
@keyframes pulse{0%{opacity:1}50%{opacity:0.4}100%{opacity:1}}
.btn{padding:12px 20px;border-radius:10px;border:none;font-weight:700;cursor:pointer;font-size:15px}
.btn-primary{background:var(--accent);color:#00120a} .btn-ghost{background:transparent;color:#e6edf5;border:1px solid var(--border)}
.btn-danger{background:var(--down);color:#fff} .btn:disabled{opacity:0.5;cursor:not-allowed}
.wrap{max-width:1100px;margin:0 auto;padding:16px}
.grid{display:grid;grid-template-columns:1.2fr 0.8fr;gap:16px} @media(max-width:900px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:16px}
.progress{height:6px;background:#1a2029;border-radius:6px;overflow:hidden} .bar{height:100%;width:0;background:var(--accent);transition:width 0.2s}
.badge{display:inline-block;padding:4px 8px;border-radius:20px;font-size:12px;border:1px solid var(--border);color:var(--muted)}
.badge.up{color:var(--up);border-color:rgba(0,230,118,0.4);background:rgba(0,230,118,0.08)}
.badge.down{color:var(--down);border-color:rgba(255,61,87,0.4);background:rgba(255,61,87,0.08)}
.badge.conf{color:#ffd166;border-color:rgba(255,209,102,0.4)}
.kv{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.history{max-height:60vh;overflow:auto}
.small{font-size:12px;color:var(--muted)} .mono{font-family:ui-monospace,monospace;font-size:12px}
</style>
</head><body>
<div class="top">
  <span id="dot" class="dot"></span>
  <strong>AI Signal Engine</strong>
  <span id="status" class="small">Idle — GET SIGNAL dabao</span>
  <span style="flex:1"></span>
  <select id="market" class="btn-ghost" style="padding:10px 12px;border-radius:10px">
    <option value="">All Markets (12)</option>
    <option>EURUSD</option><option>GBPUSD</option><option>USDJPY</option><option>AUDUSD</option><option>USDCAD</option><option>EURGBP</option><option>GBPJPY</option><option>CHFJPY</option><option>EURCAD</option><option>GBPCHF</option><option>GBPNZD</option><option>NZDUSD</option>
  </select>
  <button id="startBtn" class="btn btn-primary" onclick="startScan()">▶ GET SIGNAL</button>
  <button id="stopBtn" class="btn btn-danger" onclick="stopScan()" style="display:none">✕ CANCEL</button>
</div>

<div class="wrap">
  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:12px">
      <div><b>Fixed Flow</b> <span class="small">Click → Har 5 sec refresh → Signal mile to card + sound → Cancel possible</span></div>
      <label class="small"><input type="checkbox" id="soundOn" checked> Sound</label>
    </div>
    <div class="progress" style="margin-top:10px"><div id="bar" class="bar"></div></div>
    <div class="small" style="margin-top:6px">Next scan in <b id="count">—</b>s • Last: <span id="last">never</span> • <span id="scanCount">0 scans</span></div>
    <div class="kv">
      <span class="badge">TF auto: AI picks M15/H1</span>
      <span class="badge">Duration auto: 100-200 bars</span>
      <span class="badge">Priority: F+I 80% → B+C+F+H 61% → B+F+H 58% ...</span>
    </div>
  </div>

  <div class="grid">
    <div>
      <h3 style="margin:12px 4px">Live Signals <span class="small">— priority wale upar</span></h3>
      <div id="live"></div>
    </div>
    <div>
      <h3 style="margin:12px 4px">How it works <span class="small">— signal kaise banta</span></h3>
      <div class="card small">
        <b>1. Scan:</b> Har 5 sec AI 12 markets × 10 skills (=120 checks) karta, har skill se puchta <i>signal hai?</i><br>
        <b>2. Priority:</b> Top pairs (fine-tune+trader-journal 80% etc.) pehle check — agar wo unanimous/majority UP/DOWN bole to wahi FINAL, nahi to next pair.<br>
        <b>3. Confidence = Accuracy:</b> 61% wala combo → 61% confidence, skill per depend.<br>
        <b>4. Agar signal mila:</b> Card + pulse + sound, history me save, expiry TF pe (M15=15min, H1=60min).<br>
        <b>5. Agar nahi mila:</b> "Scanning... No signal — next in X sec" — spam nahi.<br>
        <b>6. Cancel:</b> CANCEL dabao / ESC → scanning band, fir GET SIGNAL se restart.
      </div>
      <h3 style="margin:12px 4px">History</h3>
      <div id="history" class="history"></div>
      <button class="btn btn-ghost" onclick="clearHist()" style="margin-top:8px;width:100%">Clear History</button>
    </div>
  </div>
</div>

<audio id="ding" src="data:audio/wav;base64,UklGRigAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQQAAAAAAA=="></audio>
<script>
let timer=null, countdown=5, scans=0, history=[];
const dot=document.getElementById('dot'), status=document.getElementById('status'),
      bar=document.getElementById('bar'), count=document.getElementById('count'),
      last=document.getElementById('last'), scanCount=document.getElementById('scanCount'),
      live=document.getElementById('live'), hist=document.getElementById('history'),
      startBtn=document.getElementById('startBtn'), stopBtn=document.getElementById('stopBtn');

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

function render(j){
  // single market
  if(j.final_signal!==undefined){
    if(j.final_signal){
      const c=j.final_signal==='UP'?'up':'down';
      live.innerHTML=`<div class="card" style="border-color:${c==='up'?'#00e676':'#ff3d57'}">
        <div style="display:flex;justify-content:space-between;align-items:center"><h2 class="${c}" style="margin:0">${j.market||'MARKET'} ${j.final_signal}</h2><span class="badge conf">Conf ${j.confidence.toFixed(1)}%</span></div>
        <div class="kv"><span class="badge ${c}">${j.mode}</span><span class="badge">Source: ${j.source}</span><span class="badge">Prio ${j.priority}</span></div>
        <div class="small">Time: ${j.time} • Valid: ${j.mode==='single'?'15-30m':'30-60m'} • <button class="btn-ghost" onclick="navigator.clipboard.writeText('${j.market} ${j.final_signal} ${j.source}')">Copy</button> <button class="btn-ghost" onclick="this.parentElement.parentElement.remove()">Dismiss</button></div>
        <details class="small"><summary>All skills raw</summary><pre class="mono">${JSON.stringify(j.signals,null,2)}</pre></details>
      </div>`;
      pushHist(j);
      if(document.getElementById('soundOn').checked){ try{document.getElementById('ding').play();}catch(e){} }
      setStatus('Signal found — '+j.final_signal+' via '+j.source, 'signal');
    } else {
      live.innerHTML=`<div class="card"><b>Scanning...</b> <span class="small">No signal — Next scan in ${countdown}s</span><br><span class="small">AI ne ${Object.keys(j.signals||{}).length||10} skills check kiye, top pairs silent.</span></div>`;
      setStatus('Scanning — no signal yet', 'on');
    }
    return;
  }
  // all markets
  let h='';
  for(const [m,v] of Object.entries(j)){
    const c=v.final_signal==='UP'?'up':v.final_signal==='DOWN'?'down':'none';
    if(v.final_signal){
      h+=`<div class="card" style="border-left:4px solid ${c==='up'?'#00e676':'#ff3d57'}"><b>${m}</b> <span class="badge ${c}">${v.final_signal}</span> <span class="small">via ${v.source} (${v.mode})</span> <span class="badge conf">${v.confidence.toFixed(1)}%</span><div class="small">${v.time}</div></div>`;
      pushHist({...v, market:m});
    } else {
      h+=`<div class="card" style="opacity:0.7"><b>${m}</b> <span class="small">No signal</span> <span class="small">${v.time||''}</span></div>`;
    }
  }
  live.innerHTML=h || '<div class="card">No signal</div>';
  if(h.includes('badge up')||h.includes('badge down')) setStatus('Signals found', 'signal'); else setStatus('Scanning — no signal', 'on');
}

function pushHist(j){
  history.unshift(j);
  hist.innerHTML = history.slice(0,50).map(h=>`<div class="card" style="padding:10px"><b>${h.market||''} ${h.final_signal}</b> <span class="small">${h.source} • ${h.confidence.toFixed(1)}% • ${new Date(h.time).toLocaleTimeString()}</span></div>`).join('');
}

function clearHist(){ history=[]; hist.innerHTML=''; }

function startScan(){
  if(timer) return;
  setStatus('Scanning ON — har 5 sec refresh', 'on');
  startBtn.style.display='none'; stopBtn.style.display='inline-block';
  countdown=5;
  fetchSignals();
  timer=setInterval(()=>{
    countdown--;
    count.textContent=countdown;
    bar.style.width=((5-countdown)/5*100)+'%';
    if(countdown<=0){ countdown=5; fetchSignals(); }
  },1000);
  document.addEventListener('keydown', escHandler);
}
function stopScan(){
  clearInterval(timer); timer=null;
  setStatus('Stopped — CANCELLED. GET SIGNAL se restart', '');
  startBtn.style.display='inline-block'; stopBtn.style.display='none';
  bar.style.width='0%'; count.textContent='—';
  document.removeEventListener('keydown', escHandler);
}
function escHandler(e){ if(e.key==='Escape') stopScan(); }

// Auto start disabled — user must click GET SIGNAL (fixed flow)
// Uncomment to auto start: // startScan();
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
        if self.path.startswith("/signal"):
            from urllib.parse import urlparse, parse_qs
            qs=parse_qs(urlparse(self.path).query)
            market=qs.get("market",[None])[0]
            if market:
                data=live_scanner.latest_signals.get(market, {"final_signal":None, "note":"no scan yet, click GET SIGNAL","signals":{}})
                data["market"]=market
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
            # For cancel via API
            self.send_response(200)
            self.send_header("Content-type","application/json")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
            self.wfile.write(json.dumps({"stopped":True}).encode())
            return
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-type","text/html")
            self.end_headers()
            self.wfile.write(html_page)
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
        # Scanner runs but only when triggered? Keep loop for live, but UI controls it via polling /signal
        # We run background loop anyway so /signal is fresh
        import live_scanner, asyncio
        asyncio.run(live_scanner.loop_5sec())
    t=threading.Thread(target=run_scanner, daemon=True)
    t.start()
    print("API on http://0.0.0.0:8000 — Fixed flow: Click GET SIGNAL → har 5 sec refresh → Cancel possible")
    HTTPServer(("0.0.0.0",8000), Handler).serve_forever()

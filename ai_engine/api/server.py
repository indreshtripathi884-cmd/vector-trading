"""
API Server — User sirf GET SIGNAL dabayega
AI khud TF, duration, skill priority decide karega
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, pathlib, datetime
import sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "core"))
# Import scanner state
import live_scanner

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
            # Query ?market=EURUSD
            from urllib.parse import urlparse, parse_qs
            qs=parse_qs(urlparse(self.path).query)
            market=qs.get("market",[None])[0]
            # If market specified, return that; else all
            if market:
                data=live_scanner.latest_signals.get(market, {"final_signal":None, "note":"no scan yet, wait 5 sec"})
            else:
                # Trigger one scan synchronously if empty
                if not live_scanner.latest_signals:
                    live_scanner.scan_once()
                data=live_scanner.latest_signals
            self.send_response(200)
            self.send_header("Content-type","application/json")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
            self.wfile.write(json.dumps(data, indent=2).encode())
            return
        if self.path == "/":
            # Simple UI
            html = b"""
<!doctype html>
<html><head><title>AI Signal — Get Signal</title>
<style>body{font-family:system-ui;background:#0a0a0a;color:#eee;padding:20px}
button{padding:14px 28px;font-size:18px;background:#00d084;color:#000;border:none;border-radius:8px;cursor:pointer}
.card{border:1px solid #333;padding:16px;margin:12px 0;border-radius:8px;background:#111}
.up{color:#00ff88} .down{color:#ff4444} .none{color:#888}
small{color:#999}
</style>
</head><body>
<h1>AI Live Signal — Har 5 sec scan</h1>
<p><small>AI khud TF + duration select karta hai. User sirf Get Signal dabao. Priority: Top accuracy pairs pehle.</small></p>
<button onclick="getSignal()">GET SIGNAL</button>
<select id="market"><option value="">All Markets</option>
<option>EURUSD</option><option>GBPUSD</option><option>USDJPY</option><option>AUDUSD</option><option>USDCAD</option><option>EURGBP</option><option>GBPJPY</option><option>CHFJPY</option><option>EURCAD</option><option>GBPCHF</option><option>GBPNZD</option><option>NZDUSD</option>
</select>
<div id="out"></div>
<script>
async function getSignal(){
  const m=document.getElementById('market').value;
  const url=m? '/signal?market='+m : '/signal';
  const r=await fetch(url); const j=await r.json();
  const out=document.getElementById('out');
  if(j.final_signal){
    out.innerHTML = `<div class=card><h2 class=${j.final_signal=='UP'?'up':'down'}>${j.market||'Signal'} ${j.final_signal} @ ${j.time}</h2><p>Source: <b>${j.source}</b> (${j.mode}) — Confidence: ${j.confidence.toFixed(2)}%</p><pre>${JSON.stringify(j.signals,null,2)}</pre></div>` + out.innerHTML;
  } else if(j.EURUSD){
    let h='';
    for(const [m,v] of Object.entries(j)){
      if(v.final_signal) h+=`<div class=card><b>${m}</b> <span class=${v.final_signal=='UP'?'up':'down'}>${v.final_signal}</span> via ${v.source} (${v.confidence.toFixed(1)}%) <small>${v.time}</small></div>`;
      else h+=`<div class=card><b>${m}</b> <span class=none>No signal</span> <small>${v.time||''}</small></div>`;
    }
    out.innerHTML=h;
  } else {
    out.innerHTML=`<div class=card>No signal — AI scan har 5 sec chal raha hai, next scan pe check karo</div>`+out.innerHTML;
  }
}
setInterval(getSignal,5000);
getSignal();
</script>
</body></html>
"""
            self.send_response(200)
            self.send_header("Content-type","text/html")
            self.end_headers()
            self.wfile.write(html)
            return
        self.send_response(404); self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin","*")
        self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers","Content-Type")
        self.end_headers()

if __name__=="__main__":
    # Start scanner in background thread
    import threading, asyncio
    def run_scanner():
        # run 5-sec loop in separate thread
        import live_scanner, asyncio
        asyncio.run(live_scanner.loop_5sec())
    t=threading.Thread(target=run_scanner, daemon=True)
    t.start()
    print("API on http://0.0.0.0:8000 — GET /signal or click Get Signal")
    HTTPServer(("0.0.0.0",8000), Handler).serve_forever()

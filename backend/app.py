"""Read-only FX signal research API. Never executes trades."""
import csv
import io
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile, File, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss

ROOT = Path(os.getenv('DATA_DIR', './data'))
ROOT.mkdir(parents=True, exist_ok=True)
engine = create_engine(os.getenv('DATABASE_URL', f'sqlite:///{ROOT / "forex.db"}'), future=True)
app = FastAPI(title='Forex Prediction Intelligence', version='0.1.0')
PAIRS = {'EUR/USD','GBP/USD','USD/JPY','USD/CHF','AUD/USD','NZD/USD','USD/CAD','EUR/GBP','EUR/JPY','GBP/JPY','EUR/AUD','GBP/AUD','AUD/JPY','CAD/JPY','CHF/JPY'}
DURATIONS = {1,3,5,15,30}
FRAMES = {1,5,15,30,60,240,1440}
FEATURES = ['r1','r3','r10','ema_gap','rsi','volatility','range']

def utc(): return datetime.now(timezone.utc)
def iso(d): return d.isoformat().replace('+00:00','Z')

def init():
    with engine.begin() as db:
        db.execute(text('CREATE TABLE IF NOT EXISTS candles(symbol TEXT NOT NULL, ts TEXT NOT NULL, open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL, volume REAL, source TEXT NOT NULL, PRIMARY KEY(symbol,ts))'))
        db.execute(text('CREATE TABLE IF NOT EXISTS models(symbol TEXT NOT NULL, duration INTEGER NOT NULL, version TEXT NOT NULL, trained_at TEXT NOT NULL, tested_n INTEGER NOT NULL, test_accuracy REAL NOT NULL, test_brier REAL NOT NULL, PRIMARY KEY(symbol,duration))'))
        db.execute(text('CREATE TABLE IF NOT EXISTS predictions(id TEXT PRIMARY KEY, symbol TEXT NOT NULL, duration INTEGER NOT NULL, chart_frame INTEGER NOT NULL, direction TEXT NOT NULL, up_probability REAL NOT NULL, down_probability REAL NOT NULL, entry_price REAL NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL, model_version TEXT NOT NULL, source TEXT NOT NULL, explanation TEXT NOT NULL)'))
        db.execute(text('CREATE TABLE IF NOT EXISTS results(prediction_id TEXT PRIMARY KEY, actual_price REAL, outcome TEXT NOT NULL, evaluated_at TEXT NOT NULL, reason TEXT, FOREIGN KEY(prediction_id) REFERENCES predictions(id))'))
init()

def admin(key):
    expected = os.getenv('ADMIN_TOKEN')
    if not expected or key != expected: raise HTTPException(403, 'Admin token required on server')

def frame(symbol):
    with engine.connect() as db:
        rows = db.execute(text('SELECT ts,open,high,low,close,volume,source FROM candles WHERE symbol=:s ORDER BY ts'), {'s':symbol}).mappings().all()
    if not rows: raise HTTPException(409, 'No verified intraday candles imported for this pair')
    f = pd.DataFrame(rows)
    f['ts'] = pd.to_datetime(f.ts, utc=True)
    return f

def features(f):
    c = f.close
    x = pd.DataFrame(index=f.index)
    x['r1'] = c.pct_change()
    x['r3'] = c.pct_change(3)
    x['r10'] = c.pct_change(10)
    x['ema_gap'] = (c.ewm(span=9, adjust=False).mean() - c.ewm(span=20, adjust=False).mean()) / c
    delta = c.diff(); gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    x['rsi'] = 100 - 100/(1+gain/(loss+1e-12))
    x['volatility'] = x.r1.rolling(20).std()
    x['range'] = (f.high - f.low)/c
    return x.replace([np.inf,-np.inf],np.nan)

class ImportRequest(BaseModel):
    symbol: str
    source: str = Field(min_length=2, max_length=100)

@app.post('/admin/candles/import')
async def import_candles(symbol: str, source: str, file: UploadFile = File(...), x_admin_token: str | None = Header(default=None)):
    admin(x_admin_token)
    if symbol not in PAIRS: raise HTTPException(422,'Unsupported pair')
    if not source.strip(): raise HTTPException(422,'Source required')
    raw = await file.read(30_000_001)
    if len(raw)>30_000_000: raise HTTPException(413,'File too large')
    try:
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        if not {'timestamp','open','high','low','close'} <= set(reader.fieldnames or []): raise ValueError('Required: timestamp,open,high,low,close')
        records=[]
        for row in reader:
            ts = datetime.fromisoformat(row['timestamp'].replace('Z','+00:00'))
            if ts.tzinfo is None: raise ValueError('Timestamps must have timezone')
            ts = ts.astimezone(timezone.utc)
            o,h,l,c = [float(row[k]) for k in ('open','high','low','close')]
            if not all(np.isfinite([o,h,l,c])) or min(o,h,l,c)<=0 or h<max(o,c,l) or l>min(o,c,h): raise ValueError('Invalid OHLC')
            if ts > utc()+timedelta(minutes=1): raise ValueError('Future timestamp')
            records.append({'s':symbol,'t':iso(ts),'o':o,'h':h,'l':l,'c':c,'v':float(row['volume']) if row.get('volume') else None,'src':source})
        if not records: raise ValueError('Empty CSV')
        records.sort(key=lambda r:r['t'])
        if any((datetime.fromisoformat(b['t'].replace('Z','+00:00'))-datetime.fromisoformat(a['t'].replace('Z','+00:00'))).total_seconds()!=60 for a,b in zip(records,records[1:])): raise ValueError('CSV must contain consecutive one-minute candles; split gaps into separate imports')
        with engine.begin() as db:
            for r in records:
                if db.execute(text('SELECT 1 FROM candles WHERE symbol=:s AND ts=:t'),r).first(): continue
                db.execute(text('INSERT INTO candles VALUES (:s,:t,:o,:h,:l,:c,:v,:src)'),r)
        return {'accepted':len(records),'source':source}
    except (ValueError, UnicodeError) as e: raise HTTPException(422,str(e))

@app.post('/admin/train/{symbol:path}/{duration}')
def train(symbol: str, duration: int, x_admin_token: str | None = Header(default=None)):
    admin(x_admin_token)
    if symbol not in PAIRS or duration not in DURATIONS: raise HTTPException(422,'Unsupported pair or duration')
    f=frame(symbol); f=f[f.ts>=pd.Timestamp(utc()-timedelta(days=183))].reset_index(drop=True)
    if len(f)<2000: raise HTTPException(409,'At least 2000 recent one-minute candles required')
    if (f.ts.diff().dropna().dt.total_seconds()!=60).any(): raise HTTPException(409,'Gaps in training window; market closures must be segmented before training')
    X=features(f); future=f.close.shift(-duration); y=(future>f.close).astype(int)
    valid=X.notna().all(axis=1)&future.notna()&(future!=f.close)
    X=X.loc[valid,FEATURES]; y=y.loc[valid]
    n=len(X); a=int(n*.6); b=int(n*.8)
    # Purge duration-sized boundary windows: targets may overlap the next split.
    train_end=a-duration; calibration_start=a+duration; calibration_end=b-duration; test_start=b+duration
    if min(y.iloc[:train_end].nunique(),y.iloc[calibration_start:calibration_end].nunique(),y.iloc[test_start:].nunique())<2: raise HTTPException(409,'Both labels required in purged chronological train/validation/test sets')
    base=LogisticRegression(max_iter=1000,class_weight='balanced').fit(X.iloc[:train_end],y.iloc[:train_end])
    # Platt scaling on later validation only; untouched test remains independent.
    scores=base.decision_function(X.iloc[calibration_start:calibration_end]).reshape(-1,1)
    calibrator=LogisticRegression(max_iter=1000).fit(scores,y.iloc[calibration_start:calibration_end])
    probs=calibrator.predict_proba(base.decision_function(X.iloc[test_start:]).reshape(-1,1))[:,1]
    confident=np.maximum(probs,1-probs)>=.70
    selected_n=int(confident.sum())
    selected_hits=int(((probs[confident]>=.5)==y.iloc[test_start:].to_numpy()[confident]).sum())
    selective_accuracy=selected_hits/selected_n if selected_n else None
    # 70% is a probability gate, not a measured hit-rate or a production release approval.
    eligible=False  # full production walk-forward validation and source checks not completed
    version=uuid4().hex[:12]
    joblib.dump({'base':base,'calibrator':calibrator,'features':FEATURES,'version':version,'eligible':eligible,'selective_n':selected_n,'selective_accuracy':selective_accuracy},ROOT/f'{symbol.replace("/", "_")}_{duration}_{version}.joblib')
    record={'s':symbol,'d':duration,'v':version,'t':iso(utc()),'n':len(probs),'a':float(accuracy_score(y.iloc[test_start:],probs>=.5)),'b':float(brier_score_loss(y.iloc[test_start:],probs))}
    with engine.begin() as db:
        db.execute(text('DELETE FROM models WHERE symbol=:s AND duration=:d'),record)
        db.execute(text('INSERT INTO models VALUES (:s,:d,:v,:t,:n,:a,:b)'),record)
    return {'model_version':version,'held_out_samples':record['n'],'test_accuracy':record['a'],'test_brier':record['b'],'selective_samples':selected_n,'selective_accuracy':selective_accuracy,'eligible_for_signal':eligible,'warning':'Chronological split is not full walk-forward validation; overlapping horizon labels near boundaries require purge before production.'}

class SignalRequest(BaseModel):
    symbol: str
    duration: int
    chart_frame: int = 1

@app.post('/predictions')
def predict(req:SignalRequest):
    if req.symbol not in PAIRS or req.duration not in DURATIONS or req.chart_frame not in FRAMES: raise HTTPException(422,'Unsupported selection')
    if req.chart_frame != 1: raise HTTPException(409,'Only 1-minute model is validated; other chart frames unavailable, not silently substituted')
    f=frame(req.symbol); latest=f.iloc[-1]; now=utc()
    if (now-latest.ts.to_pydatetime()).total_seconds()>90 or latest.ts.to_pydatetime()>now+timedelta(seconds=5): raise HTTPException(409,'Market data stale or future-dated; prediction blocked')
    tail=f.tail(240)
    if (tail.ts.diff().dropna().dt.total_seconds()!=60).any(): raise HTTPException(409,'Recent candles have gaps; prediction blocked')
    with engine.connect() as db: m=db.execute(text('SELECT * FROM models WHERE symbol=:s AND duration=:d'),{'s':req.symbol,'d':req.duration}).mappings().first()
    if not m: raise HTTPException(409,'No trained model available for pair and duration')
    artifact=joblib.load(ROOT/f'{req.symbol.replace("/", "_")}_{req.duration}_{m["version"]}.joblib')
    if not artifact.get('eligible',False): raise HTTPException(409,'Model did not pass held-out selective accuracy and calibration gates')
    X=features(tail).iloc[[-1]][FEATURES]
    if X.isna().any().any(): raise HTTPException(409,'Insufficient indicator data')
    p=float(artifact['calibrator'].predict_proba(artifact['base'].decision_function(X).reshape(-1,1))[0,1])
    direction='NO SIGNAL' if max(p,1-p)<.70 or float(X.volatility.iloc[0])>.003 else ('UP' if p>.5 else 'DOWN')
    explanation=f"Observed RSI {X.rsi.iloc[0]:.1f}; EMA9-EMA20 relative gap {X.ema_gap.iloc[0]:+.5f}; 20-candle return volatility {X.volatility.iloc[0]:.5f}. Model estimate is not a guarantee."
    created=now; expires=now+timedelta(minutes=req.duration)
    record={'id':str(uuid4()),'symbol':req.symbol,'duration':req.duration,'chart_frame':req.chart_frame,'direction':direction,'up_probability':round(p,5),'down_probability':round(1-p,5),'entry_price':float(latest.close),'created_at':iso(created),'expires_at':iso(expires),'model_version':m['version'],'source':latest.source,'explanation':explanation}
    with engine.begin() as db: db.execute(text('INSERT INTO predictions VALUES (:id,:symbol,:duration,:chart_frame,:direction,:up_probability,:down_probability,:entry_price,:created_at,:expires_at,:model_version,:source,:explanation)'),record)
    return record

@app.post('/predictions/auto/{symbol:path}')
def auto_predict(symbol: str, chart_frame: int = 1):
    """Choose among validated horizons; abstain if none qualifies."""
    if symbol not in PAIRS or chart_frame not in FRAMES: raise HTTPException(422, 'Unsupported pair or chart frame')
    if chart_frame != 1: raise HTTPException(409, 'Only 1-minute candle features currently supported')
    f=frame(symbol); now=utc(); latest=f.iloc[-1]
    if (now-latest.ts.to_pydatetime()).total_seconds()>90: raise HTTPException(409, 'Stale candle; NO SIGNAL')
    if len(f)<240 or (f.tail(240).ts.diff().dropna().dt.total_seconds()!=60).any(): raise HTTPException(409, 'Insufficient consecutive candles; NO SIGNAL')
    with engine.connect() as db:
        active=db.execute(text("SELECT 1 FROM predictions p LEFT JOIN results r ON r.prediction_id=p.id WHERE p.symbol=:s AND p.direction IN ('UP','DOWN') AND p.expires_at>:now AND r.prediction_id IS NULL LIMIT 1"), {'s':symbol,'now':iso(now)}).first()
        models=db.execute(text('SELECT * FROM models WHERE symbol=:s'),{'s':symbol}).mappings().all()
    if active: raise HTTPException(409, 'A directional prediction is already active')
    x=features(f.tail(240)).iloc[[-1]][FEATURES]
    if x.isna().any().any(): raise HTTPException(409, 'Indicators unavailable; NO SIGNAL')
    candidates=[]
    for m in models:
        path=ROOT/f'{symbol.replace("/", "_")}_{m["duration"]}_{m["version"]}.joblib'
        if not path.exists(): continue
        model=joblib.load(path)
        n=model.get('selective_n',0); hit=model.get('selective_accuracy')
        if not model.get('eligible') or n<100 or hit is None: continue
        p=float(model['calibrator'].predict_proba(model['base'].decision_function(x).reshape(-1,1))[0,1])
        if max(p,1-p)<.70: continue
        # Wilson lower bound penalizes smaller samples; choose by validated evidence,
        # not simply longest duration or the largest instantaneous confidence.
        z=1.96; lower=(hit+z*z/(2*n)-z*((hit*(1-hit)+z*z/(4*n))/n)**.5)/(1+z*z/n)
        candidates.append((lower, -m['test_brier'],m['duration']))
    if not candidates: return {'direction':'NO SIGNAL','reason':'No horizon met held-out validation and 70% calibrated probability and production validation gates','duration_minutes':None}
    duration=max(candidates)[2]
    return predict(SignalRequest(symbol=symbol,duration=duration,chart_frame=chart_frame))

@app.post('/admin/evaluate')
def evaluate(x_admin_token: str | None = Header(default=None)):
    admin(x_admin_token); count=0
    with engine.begin() as db:
        pending=db.execute(text('SELECT p.* FROM predictions p LEFT JOIN results r ON r.prediction_id=p.id WHERE r.prediction_id IS NULL AND p.expires_at<=:now'),{'now':iso(utc())}).mappings().all()
        for p in pending:
            expiry=datetime.fromisoformat(p['expires_at'].replace('Z','+00:00'))
            expected=expiry.replace(second=0,microsecond=0)
            candle=db.execute(text('SELECT ts,close,source FROM candles WHERE symbol=:s AND ts=:t LIMIT 1'),{'s':p['symbol'],'t':iso(expected)}).mappings().first()
            if not candle: continue # exact expiry-minute candle missing; unresolved, never counted as correct
            if candle['source']!=p['source']: outcome='INVALID DATA'; reason='Mismatched price source'
            elif candle['close']==p['entry_price']: outcome='DRAW'; reason=None
            elif p['direction']=='NO SIGNAL': outcome='NO SIGNAL'; reason=None
            else:
                actual='UP' if candle['close']>p['entry_price'] else 'DOWN'
                outcome='CORRECT' if actual==p['direction'] else 'INCORRECT'; reason=None
            db.execute(text('INSERT INTO results VALUES (:id,:price,:outcome,:at,:reason)'),{'id':p['id'],'price':candle['close'],'outcome':outcome,'at':iso(utc()),'reason':reason}); count+=1
    return {'evaluated':count,'pending_without_expiry_quote':len(pending)-count}

@app.get('/predictions')
def history(symbol: str | None=None, limit:int=50):
    if limit<1 or limit>200: raise HTTPException(422,'limit 1..200')
    with engine.connect() as db:
        rows=db.execute(text('SELECT p.*,r.actual_price,r.outcome FROM predictions p LEFT JOIN results r ON r.prediction_id=p.id WHERE (:s IS NULL OR p.symbol=:s) ORDER BY p.created_at DESC LIMIT :n'),{'s':symbol,'n':limit}).mappings().all()
    return [dict(r) for r in rows]

@app.get('/analytics')
def analytics():
    with engine.connect() as db:
        rows=db.execute(text('SELECT p.direction,p.up_probability,r.outcome FROM predictions p LEFT JOIN results r ON r.prediction_id=p.id')).mappings().all()
    resolved=[r for r in rows if r['direction'] in ('UP','DOWN') and r['outcome'] in ('CORRECT','INCORRECT')]
    return {'total':len(rows),'resolved_directional':len(resolved),'correct':sum(r['outcome']=='CORRECT' for r in resolved),'incorrect':sum(r['outcome']=='INCORRECT' for r in resolved),'accuracy':sum(r['outcome']=='CORRECT' for r in resolved)/len(resolved) if resolved else None,'draw':sum(r['outcome']=='DRAW' for r in rows),'invalid':sum(r['outcome']=='INVALID DATA' for r in rows),'no_signal':sum(r['direction']=='NO SIGNAL' for r in rows),'pending':sum(r['outcome'] is None for r in rows)}

@app.get('/analytics/dashboard')
def dashboard(x_admin_token: str | None = Header(default=None)):
    """Observed outcomes only. Empty periods have null accuracy, never 0% or invented wins."""
    admin(x_admin_token)
    with engine.connect() as db:
        rows=db.execute(text("SELECT p.created_at,p.direction,p.duration,p.up_probability,p.down_probability,r.outcome FROM predictions p LEFT JOIN results r ON r.prediction_id=p.id")).mappings().all()
        latest=db.execute(text("SELECT MAX(ts) FROM candles WHERE symbol='EUR/USD'")).scalar()
    now=utc()
    def aggregate(items):
        valid=[r for r in items if r['direction'] in ('UP','DOWN') and r['outcome'] in ('CORRECT','INCORRECT')]
        wins=sum(r['outcome']=='CORRECT' for r in valid)
        return {'total_predictions':len(items),'winning_predictions':wins,'losing_predictions':len(valid)-wins,
                'resolved':len(valid),'accuracy':wins/len(valid) if valid else None}
    def after(start):
        return aggregate([r for r in rows if datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))>=start])
    last=next((r for r in sorted(rows,key=lambda v:v['created_at'],reverse=True) if r['direction'] in ('UP','DOWN')),None)
    parsed=datetime.fromisoformat(latest.replace('Z','+00:00')) if latest else None
    return {'overall':aggregate(rows),'today':after(now.replace(hour=0,minute=0,second=0,microsecond=0)),
            'weekly':after(now-timedelta(days=7)),'monthly':after(now-timedelta(days=30)),
            'current_ai_confidence':max(last['up_probability'],last['down_probability']) if last else None,
            'selected_duration_minutes':last['duration'] if last else None,
            'live_data_connected':bool(parsed and 0<=(now-parsed).total_seconds()<=90),
            'last_successful_data_update':latest}

@app.get('/ai-signal-config')
def ai_signal_config():
    """KING ONLY 2026-12-18 — Backend-only AI skill->pair config (worst disabled). Frontend fetches at runtime (no-store). Change without Vercel redeploy: edit DATA_DIR/AI_SKILL_PAIR_MAP.json or POST /admin/ai-signal-config."""
    import json
    from pathlib import Path
    # 1) DATA_DIR volume (Railway persistent), 2) repo data/ fallback
    for p in [Path(os.getenv('DATA_DIR','./data')) / 'AI_SKILL_PAIR_MAP.json', Path(__file__).resolve().parent.parent / 'data' / 'AI_SKILL_PAIR_MAP.json']:
        if p.exists():
            try:
                return json.loads(p.read_text())
            except Exception:
                pass
    raise HTTPException(404, 'AI skill pair map not configured')

class AiSignalConfigUpdate(BaseModel):
    config: dict

@app.post('/admin/ai-signal-config')
def save_ai_signal_config(body: AiSignalConfigUpdate, x_admin_token: str | None = Header(default=None)):
    admin(x_admin_token)
    import json
    from pathlib import Path
    p = Path(os.getenv('DATA_DIR','./data')) / 'AI_SKILL_PAIR_MAP.json'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(body.config, indent=2))
    return {'ok': True, 'path': str(p), 'version': body.config.get('version')}

@app.get('/market/{symbol:path}')
def market(symbol:str):
    if symbol not in PAIRS: raise HTTPException(404,'Unsupported pair')
    f=frame(symbol); last=f.iloc[-1]
    return {'symbol':symbol,'price':float(last.close),'timestamp':last.ts.isoformat(),'source':last.source,'stale':(utc()-last.ts.to_pydatetime()).total_seconds()>90,'candles':[{k:(row[k].isoformat() if k=='ts' else float(row[k])) for k in ('ts','open','high','low','close')} for _,row in f.tail(100).iterrows()]}

@app.get('/health')
def health():
    with engine.connect() as db: n=db.execute(text('SELECT COUNT(*) FROM candles')).scalar()
    return {'service':'online','market_candles':n,'market_connected':False,'note':'Import licensed one-minute OHLC; no live provider configured'}

from api.market import router as market_router
from configuration import router as configuration_router
app.include_router(market_router)
app.include_router(configuration_router)

from fastapi.responses import FileResponse
@app.get('/', include_in_schema=False)
def web_app():
    return FileResponse(Path(__file__).resolve().parent.parent / 'web' / 'index.html')

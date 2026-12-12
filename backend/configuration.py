"""Backend-only credential vault and capability probes. No arbitrary outbound URLs."""
import os
import json
import ipaddress
from datetime import datetime, timezone
from urllib.parse import urlsplit
import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import text

router = APIRouter(prefix='/admin/config', tags=['admin configuration'])
HOSTS = {'apinex':'api.apinex.bond','xingchi':'api.xingchiapi.com','dahi':'interface.dahi.global','market':'api.twelvedata.com'}
DEFAULTS = {'apinex':'https://api.apinex.bond/v1','xingchi':'https://api.xingchiapi.com','dahi':'https://interface.dahi.global/v1/chatt','market':'https://api.twelvedata.com'}
STATES = {'NOT CONFIGURED','TESTING','CONNECTED','AUTHENTICATION FAILED','INVALID API URL','RATE LIMITED','SERVICE UNAVAILABLE','CONNECTION ERROR','UNVERIFIED CONTRACT'}

def stamp(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def db_engine():
    from app import engine
    return engine

def vault():
    key = os.getenv('CREDENTIAL_ENCRYPTION_KEY','')
    if not key: raise HTTPException(503,'Server credential vault is not initialized')
    try: return Fernet(key.encode())
    except (ValueError,TypeError): raise HTTPException(503,'Invalid server credential vault key')

def authorize(token):
    import hmac
    expected=os.getenv('ADMIN_TOKEN','')
    if not expected or not token or not hmac.compare_digest(token,expected): raise HTTPException(403,'Admin authentication required')

def safe_url(name,url):
    """Exact verified host + fixed path; blocks SSRF, DNS redirects and URL credentials."""
    try:
        parsed=urlsplit(url)
        if parsed.scheme!='https' or parsed.hostname!=HOSTS[name] or parsed.username or parsed.password or parsed.port not in (None,443) or parsed.query or parsed.fragment: raise ValueError()
        if url.rstrip('/')!=DEFAULTS[name]: raise ValueError()
        return url.rstrip('/')
    except (ValueError,KeyError): raise HTTPException(422,'INVALID API URL: only the verified provider URL is permitted')

def init_config():
    with db_engine().begin() as db:
        db.execute(text('CREATE TABLE IF NOT EXISTS provider_config(name TEXT PRIMARY KEY, base_url TEXT NOT NULL, encrypted_key TEXT NOT NULL, encrypted_secret TEXT, model TEXT, enabled INTEGER NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL, last_success TEXT, updated_at TEXT NOT NULL)'))
        db.execute(text('CREATE TABLE IF NOT EXISTS config_priority(slot INTEGER PRIMARY KEY, provider TEXT NOT NULL)'))
        db.execute(text('CREATE TABLE IF NOT EXISTS setup_state(id INTEGER PRIMARY KEY, phase TEXT NOT NULL, detail TEXT NOT NULL, updated_at TEXT NOT NULL)'))
        db.execute(text("INSERT INTO setup_state(id,phase,detail,updated_at) SELECT 1,'NOT CONFIGURED','Configure market data and a verified AI provider',:t WHERE NOT EXISTS (SELECT 1 FROM setup_state WHERE id=1)"),{'t':stamp()})

def record(name):
    with db_engine().connect() as db: return db.execute(text('SELECT * FROM provider_config WHERE name=:n'),{'n':name}).mappings().first()

def public(r):
    return {'name':r['name'],'base_url':r['base_url'],'model':r['model'],'enabled':bool(r['enabled']),'status':r['status'],'detail':r['detail'],'last_success':r['last_success'],'updated_at':r['updated_at'],'key_mask':'••••••••' if r['encrypted_key'] else None,'secret_mask':'••••••••' if r['encrypted_secret'] else None}

def set_status(name,status,detail):
    assert status in STATES
    with db_engine().begin() as db:
        db.execute(text('UPDATE provider_config SET status=:s,detail=:d,last_success=CASE WHEN :s=:ok THEN :t ELSE last_success END WHERE name=:n'),{'s':status,'d':detail[:300],'ok':'CONNECTED','t':stamp(),'n':name})

class ConfigInput(BaseModel):
    base_url: str
    api_key: str | None = None
    api_secret: str | None = None
    model: str | None = Field(default=None,max_length=120)
    enabled: bool = True

async def probe(name,r):
    if not r['enabled']: return 'NOT CONFIGURED','Disabled',[]
    try: key=vault().decrypt(r['encrypted_key'].encode()).decode()
    except (InvalidToken,UnicodeError): return 'CONNECTION ERROR','Credential cannot be decrypted; check server vault key',[]
    timeout=httpx.Timeout(10,connect=5)
    try:
        async with httpx.AsyncClient(timeout=timeout,follow_redirects=False,trust_env=False) as client:
            if name=='apinex':
                response=await client.get(DEFAULTS[name]+'/models',headers={'Authorization':f'Bearer {key}'})
            elif name=='market':
                response=await client.get(DEFAULTS[name]+'/time_series',params={'symbol':'EUR/USD','interval':'1min','outputsize':5,'apikey':key})
            else:
                return 'UNVERIFIED CONTRACT','No published authentication and test contract verified; no connection attempt',[]
        if response.status_code in (401,403): return 'AUTHENTICATION FAILED',f'HTTP {response.status_code}',[]
        if response.status_code==429: return 'RATE LIMITED','HTTP 429',[]
        if response.status_code>=500: return 'SERVICE UNAVAILABLE',f'HTTP {response.status_code}',[]
        if response.status_code!=200: return 'CONNECTION ERROR',f'HTTP {response.status_code}',[]
        try: payload=response.json()
        except ValueError: return 'CONNECTION ERROR','Unexpected non-JSON response',[]
        if name=='apinex':
            models=payload.get('data') if isinstance(payload,dict) else None
            if not isinstance(models,list) or not models: return 'CONNECTION ERROR','Missing model catalog',[]
            ids=[m.get('id') for m in models if isinstance(m,dict) and isinstance(m.get('id'),str)]
            if not ids: return 'CONNECTION ERROR','Catalog contains no model IDs',[]
            if not r['model'] or r['model'] not in ids: return 'CONNECTION ERROR','Select a model available to this key',ids
            return 'CONNECTED','Authenticated model catalog and selected model verified; inference not yet tested',ids
        if not isinstance(payload,dict) or payload.get('status')=='error':
            code=str(payload.get('code','')) if isinstance(payload,dict) else ''
            message=str(payload.get('message','Provider rejected request'))[:150] if isinstance(payload,dict) else 'Invalid response'
            if code in ('401','403'): return 'AUTHENTICATION FAILED',message,[]
            if code=='429': return 'RATE LIMITED',message,[]
            return 'CONNECTION ERROR',message,[]
        values=payload.get('values')
        if not isinstance(values,list) or not values or not all(isinstance(v,dict) and all(v.get(k) for k in ('datetime','open','high','low','close')) for v in values): return 'CONNECTION ERROR','Historical 1-minute OHLC not available for test pair',[]
        return 'CONNECTED','Historical OHLC verified for EUR/USD only; 6-month depth, other pairs, and live freshness not yet verified',[]
    except httpx.RequestError: return 'SERVICE UNAVAILABLE','Provider request failed or timed out',[]

@router.get('')
def list_config(x_admin_token: str | None=Header(default=None)):
    authorize(x_admin_token);init_config()
    with db_engine().connect() as db:
        rows=db.execute(text('SELECT * FROM provider_config')).mappings().all()
        priorities=db.execute(text('SELECT slot,provider FROM config_priority ORDER BY slot')).mappings().all()
        setup=db.execute(text('SELECT phase,detail,updated_at FROM setup_state WHERE id=1')).mappings().first()
    configs={n:public(next((r for r in rows if r['name']==n),None)) if any(r['name']==n for r in rows) else {'name':n,'base_url':DEFAULTS[n],'enabled':False,'status':'NOT CONFIGURED','detail':'No saved credentials','key_mask':None,'model':None} for n in HOSTS}
    return {'providers':configs,'priority':[dict(p) for p in priorities],'setup':dict(setup),'engine_active':False}

@router.put('/{name}')
async def save(name:str, body:ConfigInput,x_admin_token: str | None=Header(default=None)):
    authorize(x_admin_token);init_config()
    if name not in HOSTS: raise HTTPException(404,'Unknown provider')
    base=safe_url(name,body.base_url)
    prior=record(name)
    if body.enabled and name=='apinex' and not body.model: raise HTTPException(422,'APInex model required')
    if body.api_key is not None and (not body.api_key.strip() or len(body.api_key)>512): raise HTTPException(422,'Invalid key')
    if not body.api_key and not prior and body.enabled: raise HTTPException(422,'API key required')
    encrypted_key=vault().encrypt(body.api_key.strip().encode()).decode() if body.api_key else (prior['encrypted_key'] if prior else '')
    encrypted_secret=vault().encrypt(body.api_secret.encode()).decode() if body.api_secret else (prior['encrypted_secret'] if prior else None)
    with db_engine().begin() as db:
        db.execute(text('DELETE FROM provider_config WHERE name=:n'),{'n':name})
        db.execute(text('INSERT INTO provider_config VALUES (:n,:u,:k,:secret,:model,:enabled,:status,:detail,:success,:updated)'),{'n':name,'u':base,'k':encrypted_key,'secret':encrypted_secret,'model':body.model,'enabled':int(body.enabled),'status':'TESTING' if body.enabled else 'NOT CONFIGURED','detail':'Checking provider' if body.enabled else 'Disabled','success':prior['last_success'] if prior else None,'updated':stamp()})
    status,detail,models=await probe(name,record(name))
    set_status(name,status,detail)
    update_setup()
    return {'provider':public(record(name)),'models':models,'setup':setup_status()}

@router.post('/{name}/test')
async def test(name:str,x_admin_token: str | None=Header(default=None)):
    authorize(x_admin_token);init_config()
    if name not in HOSTS: raise HTTPException(404,'Unknown provider')
    r=record(name)
    if not r: raise HTTPException(409,'Save provider first')
    set_status(name,'TESTING','Checking provider')
    status,detail,models=await probe(name,record(name));set_status(name,status,detail);update_setup()
    return {'provider':public(record(name)),'models':models,'setup':setup_status()}

@router.put('/priority')
def priority(providers:list[str],x_admin_token: str | None=Header(default=None)):
    authorize(x_admin_token);init_config()
    if len(providers)>3 or len(set(providers))!=len(providers) or any(p not in ('apinex','xingchi','dahi') for p in providers): raise HTTPException(422,'Choose up to 3 unique AI providers')
    with db_engine().begin() as db:
        db.execute(text('DELETE FROM config_priority'))
        for i,p in enumerate(providers,1): db.execute(text('INSERT INTO config_priority VALUES (:i,:p)'),{'i':i,'p':p})
    update_setup();return setup_status()

def setup_status():
    with db_engine().connect() as db: return dict(db.execute(text('SELECT phase,detail,updated_at FROM setup_state WHERE id=1')).mappings().first())

def update_setup():
    """Conservative readiness: external connection alone never implies trained models or monitored prices."""
    market=record('market'); ai=record('apinex')
    if not market or market['status']!='CONNECTED': phase,detail='MARKET API NOT READY','Configure and test a supported market-data provider'
    elif not ai or ai['status']!='CONNECTED': phase,detail='AI API NOT READY','Select and test an AI model; undocumented gateways cannot be activated'
    else: phase,detail='DATA SYNC REQUIRED','Providers reachable; six-month coverage, candle sync, model validation and monitoring are not yet implemented'
    with db_engine().begin() as db: db.execute(text('UPDATE setup_state SET phase=:p,detail=:d,updated_at=:t WHERE id=1'),{'p':phase,'d':detail,'t':stamp()})

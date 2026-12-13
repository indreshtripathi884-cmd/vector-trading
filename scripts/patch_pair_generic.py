#!/usr/bin/env python3
"""Pair-generic patch: EUR/USD, GBP/USD, USD/JPY training + prediction.
Edits backend/supabase_app.py and backend/model_runtime.py in place. Idempotent."""
import pathlib
APP = pathlib.Path("backend/supabase_app.py")
MOD = pathlib.Path("backend/model_runtime.py")
s = APP.read_text()
m = MOD.read_text()
changed = []
if "def slashed_symbol" in s and "async def train_all_pairs" in s:
    print("already patched")
    raise SystemExit(0)


def R(text, old, new, label):
    if old in text:
        changed.append(label)
        return text.replace(old, new, 1)
    if new in text:
        return text
    print("MISS", label)
    return text

# --- helpers ---
s = R(s, 'def pair_ok(symbol):\n    if symbol not in PAIRS: raise HTTPException(422,"Vektor currently supports EUR/USD only")',
 'def pair_ok(symbol):\n    if symbol not in PAIRS: raise HTTPException(422,"Unsupported pair")\ndef compact_symbol(symbol):\n    pair_ok(symbol); return symbol.replace("/","").upper()\ndef slashed_symbol(symbol):\n    x=str(symbol).upper().replace(" ","").strip()\n    if "/" not in x and len(x)==6: x=x[:3]+"/"+x[3:]\n    pair_ok(x); return x', 'helpers')

# --- candles(): drop EUR-only branch, normalise symbol (rest already uses compact) ---
OLD_GATE = '''    if symbol != "EUR/USD":
        # Extra pairs are served only from stored, verified Dukascopy M1
        # history. No live tick feed exists for them yet, so they are never
        # labelled live.
        pair_ok(symbol)
        compact_extra=symbol.replace("/","")
        duka=await db_get("fx_dukascopy_candles",{"select":"symbol,candle_time,open,high,low,close,volume,source","symbol":f"eq.{compact_extra}","timeframe":"eq.M1","order":"candle_time.desc","limit":str(bounded)})
        if not duka: raise HTTPException(409,"No verified candles stored for this pair yet")
        extra=[{"symbol":symbol,"candle_time":item["candle_time"],"open":item["open"],"high":item["high"],"low":item["low"],"close":item["close"],"volume":item.get("volume"),"source":item["source"]} for item in duka]
        return sorted(extra,key=lambda r:r["candle_time"])
    pair_ok(symbol)'''
s = R(s, OLD_GATE, '    symbol=slashed_symbol(symbol)', 'candles_gate')

# --- locals for startup/health so blanket eq. replacements stay valid there (EUR/USD only) ---
s = R(s, '            from model_runtime import FEATURE_VERSION\n',
 '            from model_runtime import FEATURE_VERSION\n            symbol="EUR/USD"; compact="EURUSD"\n', 'startup_retrain_locals')
s = R(s, '                from model_runtime import HORIZONS\n',
 '                from model_runtime import HORIZONS\n                symbol="EUR/USD"; compact="EURUSD"\n', 'startup_train_locals')
s = R(s, 'async def health():\n    try:',
 'async def health():\n    compact="EURUSD"\n    try:', 'health_locals')

# --- settle_shadow: use the run's own symbol ---
s = R(s, '"select":"id,direction,entry_price,expires_at,source,model_version",',
 '"select":"id,direction,entry_price,expires_at,source,model_version,symbol",', 'settle_select')
s = R(s, '"select":"minute_ms,c,source","symbol":"eq.EURUSD",',
 "\"select\":\"minute_ms,c,source\",\"symbol\":f\"eq.{run['symbol'].replace('/','')}\",", 'settle_sym')

# --- history artifacts: conditional on optional symbol ---
s = R(s, '''    artifacts=await db_get("fx_model_artifacts",{
        "select":"version,source","symbol":"eq.EUR/USD","limit":"1000"
    })''',
 '''    _ap={"select":"version,source,symbol","limit":"2000"}
    if symbol: _ap["symbol"]=f"eq.{symbol}"
    else: _ap["symbol"]=f"in.({','.join(sorted(PAIRS))})"
    artifacts=await db_get("fx_model_artifacts",_ap)''', 'history_artifacts')

# --- signatures ---
SIGS = [
 ('async def record_model_training_run(status: str, **values):',
  'async def record_model_training_run(status: str, symbol: str = "EUR/USD", **values):', 'record_sig'),
 ('payload={"symbol":"EUR/USD","source":"SiftingIO tick mid","status":status,',
  'payload={"symbol":symbol,"source":values.pop("source","SiftingIO tick mid"),"status":status,', 'record_payload'),
 ('async def maybe_train_models_from_new_data():',
  'async def maybe_train_models_from_new_data(symbol: str = "EUR/USD"):\n    symbol=slashed_symbol(symbol); compact=compact_symbol(symbol)', 'maybe_sig'),
 ('async def _train_models_from_market_data(source: str = "SiftingIO tick mid"):',
  'async def _train_models_from_market_data(source: str = "SiftingIO tick mid", symbol: str = "EUR/USD"):', 'train_sig'),
 ('lock_key = "eurusd_model_training_" + ("siftingio" if source == "SiftingIO tick mid" else "twelvedata")',
  'lock_key = symbol.replace("/","").lower() + "_model_training_" + ("siftingio" if source == "SiftingIO tick mid" else "twelvedata")', 'lock_key'),
 ('return await _train_models_from_market_data_unlocked(source)',
  'return await _train_models_from_market_data_unlocked(source, symbol)', 'unlocked_call'),
 ('async def _train_models_from_market_data_unlocked(source: str = "SiftingIO tick mid"):',
  'async def _train_models_from_market_data_unlocked(source: str = "SiftingIO tick mid", symbol: str = "EUR/USD"):\n    symbol=slashed_symbol(symbol); compact=compact_symbol(symbol)', 'unlocked_sig'),
 ('result=train_horizon(rows,horizon,min_training_rows=min_samples,source=source)',
  'result=train_horizon(rows,horizon,min_training_rows=min_samples,source=source,symbol=symbol)', 'horizon_call'),
 ('version=f"eurusd-{source_tag}-{horizon}-{now().strftime(\'%Y%m%d%H%M%S\')}"',
  'version=f"{compact.lower()}-{source_tag}-{horizon}-{now().strftime(\'%Y%m%d%H%M%S\')}"', 'version_str'),
 ('f"Insufficient {source} EUR/USD M1 bars:', 'f"Insufficient {source} {symbol} M1 bars:', 'insufficient_msg'),
 ('async def model_training_status(limit:int=Query(20,ge=1,le=100)):',
  'async def model_training_status(limit:int=Query(20,ge=1,le=100), symbol:str=Query("EUR/USD")):\n    symbol=slashed_symbol(symbol)', 'status_sig'),
 ('async def prediction_diagnostics():',
  'async def prediction_diagnostics(symbol:str=Query("EUR/USD")):\n    symbol=slashed_symbol(symbol); compact=compact_symbol(symbol)', 'diag_sig'),
 ('async def shadow_model_results(window_hours:int=Query(168,ge=1,le=2160)):',
  'async def shadow_model_results(window_hours:int=Query(168,ge=1,le=2160), symbol:str=Query("EUR/USD")):\n    symbol=slashed_symbol(symbol)', 'shadow_results_sig'),
 ('async def analytics_by_horizon(window_hours:int=Query(24,ge=1,le=720)):',
  'async def analytics_by_horizon(window_hours:int=Query(24,ge=1,le=720), symbol:str=Query("EUR/USD")):\n    symbol=slashed_symbol(symbol)', 'analytics_sig'),
 ('async def run_shadow_predictions():',
  'async def run_shadow_predictions(symbol: str = "EUR/USD"):\n    symbol=slashed_symbol(symbol)', 'shadow_sig'),
 ('async def generate_live_predictions():',
  'async def generate_live_predictions(symbol: str = "EUR/USD"):\n    symbol=slashed_symbol(symbol)', 'gen_sig'),
 ('async def build_prediction(symbol:str,duration_minutes:int):',
  'async def build_prediction(symbol:str,duration_minutes:int):\n    symbol=slashed_symbol(symbol)', 'build_sig'),
 ('async def market_chart(symbol:str,limit:int=Query(300,ge=20,le=1000)):',
  'async def market_chart(symbol:str,limit:int=Query(300,ge=20,le=1000)):\n    symbol=slashed_symbol(symbol)', 'chart_sig'),
 ('async def market_analysis(symbol:str):',
  'async def market_analysis(symbol:str):\n    symbol=slashed_symbol(symbol)', 'analysis_sig'),
 ('pair_ok(symbol); return await news_gate(symbol)',
  'symbol=slashed_symbol(symbol); return await news_gate(symbol)', 'news_status'),
 ('await auth_user(authorization); pair_ok(symbol)',
  'await auth_user(authorization); symbol=slashed_symbol(symbol)', 'predict_auto'),
 ('source:str=Query("SiftingIO tick mid")):',
  'source:str=Query("SiftingIO tick mid"), symbol:str=Query("EUR/USD")):', 'admin_sig'),
 ('return await maybe_train_models_from_new_data()\n    return await _train_models_from_market_data(source)',
  'return await maybe_train_models_from_new_data(slashed_symbol(symbol))\n    return await _train_models_from_market_data(source, slashed_symbol(symbol))', 'admin_body'),
]
for old, new, label in SIGS:
    s = R(s, old, new, label)

# --- wrappers ---
if 'async def train_all_pairs' not in s:
    s = R(s, 'async def _train_models_from_market_data_unlocked(',
     'async def train_all_pairs():\n    results={}\n    for _sym in sorted(PAIRS):\n        try: results[_sym]=await maybe_train_models_from_new_data(_sym)\n        except Exception as exc: results[_sym]={"status":"ERROR","error":type(exc).__name__}\n    return results\n\n\nasync def _train_models_from_market_data_unlocked(', 'train_all_def')
if 'async def generate_all_live_predictions' not in s:
    s = R(s, 'async def generate_live_predictions(',
     'async def generate_all_live_predictions():\n    out={}\n    for _sym in sorted(PAIRS):\n        try: out[_sym]=await generate_live_predictions(_sym)\n        except Exception as exc: out[_sym]={"symbol":_sym,"generated":0,"blocked_reason":type(exc).__name__}\n    return {"pairs":out}\n\nasync def run_all_shadow_predictions():\n    total=0; details={}\n    for _sym in sorted(PAIRS):\n        try:\n            r=await run_shadow_predictions(_sym); details[_sym]=r; total+=int(r.get("created",0))\n        except Exception as exc: details[_sym]={"created":0,"reason":type(exc).__name__}\n    return {"created":total,"pairs":details}\n\nasync def generate_live_predictions(', 'gen_all_def')

# --- internal calls ---
s = s.replace('result=await _train_models_from_market_data("SiftingIO tick mid")',
              'result=await _train_models_from_market_data("SiftingIO tick mid",symbol)')
for st in ("WAITING_FOR_DATA", "WAITING_FOR_NEW_DATA", "RUNNING", "COMPLETED", "FAILED", "COOLDOWN"):
    s = s.replace('record_model_training_run("%s",' % st, 'record_model_training_run("%s",symbol,' % st)
s = s.replace('jobs.append(("prediction", generate_live_predictions))', 'jobs.append(("prediction", generate_all_live_predictions))')
s = s.replace('jobs.append(("shadow_prediction", run_shadow_predictions))', 'jobs.append(("shadow_prediction", run_all_shadow_predictions))')
s = s.replace('jobs.append(("model_training", maybe_train_models_from_new_data))', 'jobs.append(("model_training", train_all_pairs))')
s = R(s, '            result=await generate_live_predictions()\n            log.info("initial live EURUSD prediction cycle generated=%s",result.get("generated",0))',
 '            result=await generate_all_live_predictions()\n            log.info("initial live prediction cycle result=%s",str(result)[:300])', 'startup_live')

# --- status endpoint filter ---
s = R(s, 'rows=await db_get("vektor_model_training_runs",{',
 'rows=await db_get("vektor_model_training_runs",{"symbol":f"eq.{symbol}",', 'status_filter')
s = R(s, '"select":"id,duration_minutes,direction,fx_prediction_results(outcome,evaluated_at)",\n        "created_at":f"gte.{since}"',
 '"select":"id,duration_minutes,direction,fx_prediction_results(outcome,evaluated_at)",\n        "symbol":f"eq.{symbol}","created_at":f"gte.{since}"', 'analytics_filter')
s = R(s, '"select":"model_version,duration_minutes,direction,outcome,created_at,settled_at",\n        "created_at":f"gte.{since}"',
 '"select":"model_version,duration_minutes,direction,outcome,created_at,settled_at",\n        "symbol":f"eq.{symbol}","created_at":f"gte.{since}"', 'shadow_filter')

# --- blanket dynamic symbols (safe now: every remaining site has symbol/compact in scope) ---
s = s.replace('"symbol":"eq.EURUSD"', '"symbol":f"eq.{compact}"')
s = s.replace('"symbol":"eq.EUR/USD"', '"symbol":f"eq.{symbol}"')
s = s.replace('"symbol":"EUR/USD"', '"symbol":symbol')
s = s.replace('candles("EUR/USD",240)', 'candles(symbol,240)')
s = s.replace('build_prediction("EUR/USD",horizon)', 'build_prediction(symbol,horizon)')

APP.write_text(s)

# --- model_runtime ---
m = m.replace('def train_horizon(rows: list[dict[str, Any]], horizon: int, min_training_rows: int = 2500, source: str = "TwelveData"):',
              'def train_horizon(rows: list[dict[str, Any]], horizon: int, min_training_rows: int = 2500, source: str = "TwelveData", symbol: str = "EUR/USD"):', 1)
m = m.replace('"symbol": "EUR/USD",', '"symbol": symbol,', 1)
m = m.replace('artifact.get("symbol") != "EUR/USD"', 'artifact.get("symbol") not in ("EUR/USD", "GBP/USD", "USD/JPY")', 1)
MOD.write_text(m)
print("changed:", ",".join(changed))

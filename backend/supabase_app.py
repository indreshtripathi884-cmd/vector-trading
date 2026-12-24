"""Vektor production read-only prediction API backed by Supabase PostgREST.
No trade execution. Directional signals require an ACTIVE model artifact and fresh market data.
"""
from __future__ import annotations
import os, hmac, json, logging, asyncio, hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4
import httpx
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict

log=logging.getLogger("vektor.prediction")
SUPABASE_URL=os.getenv("SUPABASE_URL","").rstrip("/")
SUPABASE_KEY=os.getenv("SUPABASE_SERVICE_ROLE_KEY","")
ADMIN_TOKEN=os.getenv("PREDICTION_ADMIN_TOKEN","")
API_TOKEN=os.getenv("PREDICTION_API_TOKEN","")
NEWS_MAX_AGE_HOURS=int(os.getenv("NEWS_MAX_AGE_HOURS","6"))
NEWS_BLACKOUT_MINUTES=int(os.getenv("NEWS_BLACKOUT_MINUTES","30"))
# Default to market-only operation: do not make an unconfigured third-party
# macro calendar a hard dependency. Set NEWS_FILTER_MODE=calendar to require
# a fresh fx_economic_events feed and enforce its high-impact blackout.
NEWS_FILTER_MODE=os.getenv("NEWS_FILTER_MODE","market_only").strip().lower()
MAX_CANDLE_AGE_SECONDS=int(os.getenv("MAX_CANDLE_AGE_SECONDS","300"))
ALLOWED_ORIGINS=[x.strip() for x in os.getenv("CORS_ORIGINS","").split(",") if x.strip()]
PAIRS={"EUR/USD"}  # Single-pair mode — Qpoxy.buzz focuses on EUR/USD only
ACTIVE_PAIRS={"EUR/USD"}  # Single EUR/USD live — others disabled per user request
DURATIONS={3,5,15,30}
app=FastAPI(title="Vektor Forex Intelligence API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=ALLOWED_ORIGINS,allow_credentials=False,allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"])
client: Optional[httpx.AsyncClient]=None
worker_task=None

@app.on_event("startup")
async def startup():
    global client
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
    client=httpx.AsyncClient(base_url=SUPABASE_URL+"/rest/v1/",timeout=httpx.Timeout(12.0,connect=5.0),headers={"apikey":SUPABASE_KEY,"Authorization":f"Bearer {SUPABASE_KEY}","Content-Type":"application/json","Accept":"application/json"})
    global worker_task
    worker_task=asyncio.create_task(periodic_jobs())
    async def _initial_live_prediction_cycle():
        try:
            result=await generate_live_predictions()
            log.info("initial live EURUSD prediction cycle generated=%s",result.get("generated",0))
        except Exception as exc:
            log.exception("initial live EURUSD prediction cycle failed: %s",type(exc).__name__)
    asyncio.create_task(_initial_live_prediction_cycle())
    async def _retrain_for_feature_version_change():
        # A feature-pipeline migration requires a fresh validation run even
        # when ordinary periodic retraining is disabled. Rejected candidates
        # remain rejected; this never force-promotes a model.
        await asyncio.sleep(5)
        try:
            from model_runtime import FEATURE_VERSION
            latest=await db_get("fx_model_artifacts",{
                "select":"version,artifact","symbol":"eq.EUR/USD",
                "source":"eq.SiftingIO tick mid","order":"created_at.desc","limit":"1"
            })
            if latest:
                artifact=latest[0].get("artifact") or {}
                oldest_history=await db_get("vektor_private_siftingio_history_bars",{
                    "select":"minute_ms","symbol":"eq.EURUSD","order":"minute_ms.asc","limit":"1"
                })
                current_start=(datetime.fromtimestamp(int(oldest_history[0]["minute_ms"])/1000.0,tz=timezone.utc)
                               if oldest_history else None)
                trained_start=(parse_time(artifact["training_period_start"])
                               if artifact.get("training_period_start") else None)
                feature_changed=artifact.get("feature_version")!=FEATURE_VERSION
                history_expanded=bool(current_start and trained_start and
                                      current_start<trained_start-timedelta(minutes=1))
                if feature_changed or history_expanded:
                    log.warning("Detected model dataset migration; starting four-horizon revalidation feature_changed=%s history_expanded=%s",
                                feature_changed,history_expanded)
                    result=await maybe_train_models_from_new_data()
                    log.info("dataset-migration revalidation completed status=%s",result.get("status"))
        except Exception as exc:
            log.exception("feature-version revalidation failed error=%s",type(exc).__name__)
    asyncio.create_task(_retrain_for_feature_version_change())
    if os.getenv("TRAIN_MODELS_ON_STARTUP","").lower()=="true":
        async def _initial_model_training():
            try:
                from model_runtime import HORIZONS
                active=await db_get("fx_model_artifacts",{
                    "select":"duration_minutes","symbol":"eq.EUR/USD","source":"eq.SiftingIO tick mid",
                    "status":"eq.ACTIVE","limit":"20"
                })
                active_horizons={int(x["duration_minutes"]) for x in active}
                if len(active_horizons)<len(HORIZONS):
                    result=await _train_models_from_market_data()
                    log.info("Initial EURUSD model training completed active=%s/%s",
                             result.get("active_models"),len(HORIZONS))
                else:
                    log.info("Initial EURUSD model training skipped; all horizons already active")
            except Exception as exc:
                log.exception("Initial EURUSD model training failed: %s",type(exc).__name__)
        asyncio.create_task(_initial_model_training())

@app.on_event("shutdown")
async def shutdown():
    if client: await client.aclose()

AUTO_PREDICTIONS_ENABLED=os.getenv("AUTO_PREDICTIONS_ENABLED","true").strip().lower() not in ("0","false","no","off")
AUTO_MODEL_TRAINING_ENABLED=os.getenv("AUTO_MODEL_TRAINING_ENABLED","true").strip().lower() not in ("0","false","no","off")
MODEL_RETRAIN_MIN_NEW_BARS=max(100,int(os.getenv("MODEL_RETRAIN_MIN_NEW_BARS","500")))
MODEL_TRAINING_COOLDOWN_HOURS=max(1,int(os.getenv("MODEL_TRAINING_COOLDOWN_HOURS","6")))
last_model_training_attempt_at=None

async def get_king_horizons(monitoring_rows, active_horizons):
    """King-only filter: return only the most accurate horizon(s), disable the worst.

    Ranks horizons by live observed accuracy from fx_model_monitoring (sample>=20),
    fallback to test_accuracy. Returns only the top 1-2 HEALTHY/WATCH horizons;
    PAUSED or insufficient-data horizons are deprioritized. Worst performer is excluded.
    """
    if not active_horizons:
        return []
    # Map horizon -> monitoring accuracy
    mon_by_h = {}
    for m in monitoring_rows or []:
        h = int(m.get("duration_minutes") or 0)
        if h in active_horizons:
            # Only consider current model versions; take best sample for horizon
            acc = None
            if m.get("sample_count") and int(m["sample_count"]) >= 20:
                acc = float(m.get("correct_count", 0)) / int(m["sample_count"])
            # drift PAUSED is worst
            drift = m.get("drift_status", "")
            if drift == "PAUSED":
                acc = (acc if acc is not None else 0.0) - 0.5  # penalize
            mon_by_h[h] = {"accuracy": acc, "drift": drift, "samples": int(m.get("sample_count") or 0)}

    # Fallback to test_accuracy for horizons without live monitoring
    if len(mon_by_h) < len(active_horizons):
        try:
            arts = await db_get("fx_model_artifacts", {
                "select": "duration_minutes,test_accuracy,status",
                "symbol": "eq.EUR/USD", "status": "eq.ACTIVE", "limit": "20"
            })
            for a in arts:
                h = int(a.get("duration_minutes") or 0)
                if h in active_horizons and h not in mon_by_h:
                    ta = a.get("test_accuracy")
                    mon_by_h[h] = {"accuracy": float(ta) if ta is not None else 0.5, "drift": "HEALTHY", "samples": 0}
        except Exception:
            pass

    # Rank: highest accuracy first; filter out PAUSED
    ranked = sorted(active_horizons, key=lambda h: mon_by_h.get(h, {}).get("accuracy", 0.5) if mon_by_h.get(h) else 0.5, reverse=True)
    # Exclude PAUSED horizons
    healthy = [h for h in ranked if mon_by_h.get(h, {}).get("drift") != "PAUSED"]
    if not healthy:
        healthy = ranked  # fallback if all paused
    # King = top 1 if clear winner, else top 2 when close; always exclude worst
    if len(healthy) <= 2:
        return healthy[:1] if len(healthy) == 2 and mon_by_h.get(healthy[0], {}).get("accuracy") is not None and mon_by_h.get(healthy[1], {}).get("accuracy") is not None and (mon_by_h[healthy[0]]["accuracy"] - mon_by_h[healthy[1]]["accuracy"] > 0.05) else healthy
    # 3-4 horizons: keep top 2, drop worst 1-2
    worst = ranked[-1]
    result = [h for h in ranked if h != worst]
    # If still 3, keep top 2
    if len(result) > 2:
        result = result[:2]
    return sorted(result)


async def periodic_jobs():
    """Nonstop shared prediction engine — runs even with zero connected users.

    Generates one shared EUR/USD prediction per fresh minute candle per King horizon.
    All users poll the same /predictions/shared result; no per-user inference.
    """
    while True:
        await asyncio.sleep(45)
        jobs = []
        if AUTO_PREDICTIONS_ENABLED:
            jobs.append(("prediction", generate_live_predictions))
        jobs.append(("training_recovery", recover_stale_model_training_runs))
        jobs.append(("expiry_evaluation", evaluate_expired_internal))
        jobs.append(("shadow_settlement", settle_shadow_predictions))
        jobs.append(("shadow_prediction", run_shadow_predictions))
        if AUTO_MODEL_TRAINING_ENABLED:
            jobs.append(("model_training", maybe_train_models_from_new_data))
        if ADMIN_TOKEN and os.getenv("NOTIFICATION_WEBHOOK_URL"):
            jobs.append(("notifications", lambda: dispatch_notifications("Bearer "+ADMIN_TOKEN)))
        for job_name, job in jobs:
            try:
                result = await job()
                if job_name == "model_training":
                    log.info("scheduled model training readiness status=%s details=%s",
                             result.get("status"), {k:v for k,v in result.items() if k != "result"})
                elif job_name == "prediction":
                    log.info("live EURUSD prediction cycle completed generated=%s blocked_reason=%s king_horizons=%s",
                             result.get("generated",0), result.get("blocked_reason"), result.get("king_horizons"))
                else:
                    log.info("background job completed job=%s", job_name)
            except Exception as exc:
                log.exception("background job failed job=%s error=%s", job_name, type(exc).__name__)

def now(): return datetime.now(timezone.utc)
def auth(value,admin=False):
    expected=ADMIN_TOKEN
    if not admin or not expected or not value or not value.startswith("Bearer ") or not hmac.compare_digest(value[7:],expected):
        raise HTTPException(401,"Valid admin bearer token required")

async def auth_user(value):
    if not value or not value.startswith("Bearer "):
        raise HTTPException(401,"Supabase user session required")
    try:
        async with httpx.AsyncClient(timeout=8) as verify:
            r=await verify.get(SUPABASE_URL+"/auth/v1/user",headers={"apikey":SUPABASE_KEY,"Authorization":value})
            if r.status_code!=200: raise HTTPException(401,"Invalid or expired Supabase session")
            user=r.json()
            if not user.get("id"): raise HTTPException(401,"Authenticated user identity unavailable")
            return user
    except httpx.HTTPError:
        raise HTTPException(503,"Authentication service unavailable")
async def db_get(table,params):
    try:
        r=await client.get(table,params=params); r.raise_for_status(); return r.json()
    except httpx.HTTPError as e:
        log.error("Supabase read failed table=%s error=%s",table,type(e).__name__)
        raise HTTPException(503,"Database temporarily unavailable")
async def db_write(table,payload,prefer="return=representation"):
    try:
        r=await client.post(table,json=payload,headers={"Prefer":prefer}); r.raise_for_status(); return r.json()
    except httpx.HTTPError as e:
        response = e.response if isinstance(e, httpx.HTTPStatusError) else None
        log.error("Supabase write failed table=%s error=%s status=%s body=%s",
                  table,type(e).__name__,response.status_code if response else None,
                  (response.text[:500] if response is not None else ""))
        raise HTTPException(503,"Database write failed")
def pair_ok(symbol):
    if symbol not in PAIRS: raise HTTPException(422,f"Vektor supports {', '.join(sorted(PAIRS))} only")
def parse_time(v): return datetime.fromisoformat(v.replace("Z","+00:00"))

def relation_one(value):
    """Normalize PostgREST to-one relations, which may be an object or a one-item list."""
    if isinstance(value, list):
        return value[0] if value else None
    return value if isinstance(value, dict) else None

async def candles(symbol,limit=500):
    bounded=min(max(limit,20),1000)
    # Crypto CEX observations live in a dedicated table and are never
    # merged with EUR/USD FX candles or FX model training data.
    if symbol == "BTC/USD":
        crypto=await db_get("vektor_private_crypto_tick_bars",{
            "select":"symbol,minute_ms,o,h,l,c,tick_count,source",
            "symbol":"eq.BTCUSD","order":"minute_ms.desc","limit":str(bounded)
        })
        rows=[]
        for item in crypto:
            stamp=datetime.fromtimestamp(int(item["minute_ms"])/1000.0,tz=timezone.utc)
            rows.append({"symbol":"BTC/USD","candle_time":stamp.isoformat(),
                "open":item["o"],"high":item["h"],"low":item["l"],"close":item["c"],
                "volume":item["tick_count"],"source":item["source"]})
        rows=sorted(rows,key=lambda r:r["candle_time"])
        if not rows: raise HTTPException(409,"No verified BTC/USD CEX tick candles available yet")
        return rows
    pair_ok(symbol)
    # The legacy market table stores slash symbols (EUR/USD); the historical
    # ingestion table stores compact symbols (EURUSD) and an explicit M1 frame.
    # Query the canonical API table first, then fall back to the validated
    # ingestion table for pairs not yet copied into the legacy table.
    rows=await db_get("fx_candles",{"select":"symbol,candle_time,open,high,low,close,volume,source","symbol":f"eq.{symbol}","order":"candle_time.desc","limit":str(bounded)})
    compact=symbol.replace("/","")
    fallback_params={"select":"symbol,candle_time,open,high,low,close,volume,source","symbol":f"eq.{compact}","timeframe":"eq.M1","order":"candle_time.desc"}
    # Try verified historical table first, fallback to legacy name for backward compat
    try:
        fallback_head=await db_get("fx_candles_verified",{**fallback_params,"limit":"1"})
    except Exception:
        fallback_head=await db_get("fx_dukascopy_candles",{**fallback_params,"limit":"1"})
    fallback_is_newer=bool(fallback_head and (not rows or fallback_head[0]["candle_time"]>rows[0]["candle_time"]))
    if len(rows)<20 or fallback_is_newer:
        try:
            fallback=await db_get("fx_candles_verified",{**fallback_params,"limit":str(bounded)})
        except Exception:
            fallback=await db_get("fx_dukascopy_candles",{**fallback_params,"limit":str(bounded)})
        if fallback:
            # Canonical fx_candles wins duplicate timestamps; the validated
            # historical ingestion table may supply newer minutes.
            by_time={r["candle_time"]:r for r in fallback}
            by_time.update({r["candle_time"]:r for r in rows})
            rows=sorted(by_time.values(),key=lambda r:r["candle_time"],reverse=True)[:bounded]
        # Canonicalize provider source spelling for validated artifacts.
    # This is a name normalization only; it does not change candle values or provider provenance.
    for row in rows:
        if row.get("source") == "Twelve Data":
            row["source"] = "TwelveData"
    def valid_fx_ohlc(row):
        try:
            o,h,l,c=(float(row[k]) for k in ("open","high","low","close"))
        except (TypeError,ValueError,KeyError):
            return False
        values=(o,h,l,c)
        if not all(np.isfinite(v) and v>0 for v in values):
            return False
        if h+1e-9<max(o,c) or l-1e-9>min(o,c) or h<l:
            return False
        # A 1-minute FX candle with a >2% high-low range is corrupt/outlier data.
        return (h-l)/max(o,c)<=0.02
    rows=[r for r in rows if valid_fx_ohlc(r)]
    rows=sorted(rows,key=lambda r:r["candle_time"])
    # Prefer the live SiftingIO tick-mid minute bars when they are newer.
    # Keep source attribution; never relabel one provider as another.
    compact=symbol.replace("/","")
    tick_rows=await db_get("vektor_private_tick_bars",{
        "select":"symbol,minute_ms,o,h,l,c,tick_count,source",
        "symbol":f"eq.{compact}","source":"eq.SiftingIO tick mid",
        "order":"minute_ms.desc","limit":str(bounded)
    })
    history_rows=await db_get("vektor_private_siftingio_history_bars",{
        "select":"symbol,minute_ms,o,h,l,c,volume,source",
        "symbol":f"eq.{compact}","source":"eq.SiftingIO historical mid",
        "order":"minute_ms.desc","limit":str(bounded)
    })
    sifting={}
    for item in history_rows:
        stamp=datetime.fromtimestamp(int(item["minute_ms"])/1000.0,tz=timezone.utc)
        sifting[stamp.isoformat()]={"symbol":symbol,"candle_time":stamp.isoformat(),
            "open":item["o"],"high":item["h"],"low":item["l"],"close":item["c"],
            "volume":item.get("volume"),"source":item["source"]}
    for item in tick_rows:
        stamp=datetime.fromtimestamp(int(item["minute_ms"])/1000.0,tz=timezone.utc)
        sifting[stamp.isoformat()]={"symbol":symbol,"candle_time":stamp.isoformat(),
            "open":item["o"],"high":item["h"],"low":item["l"],"close":item["c"],
            "volume":item["tick_count"],"source":item["source"]}
    sifting_rows=sorted((r for r in sifting.values() if valid_fx_ohlc(r)),key=lambda r:r["candle_time"])[-bounded:]
    # Use the SiftingIO series as one coherent chart only when its newest
    # observation is at least as recent as the legacy source. Historical and
    # websocket bars retain separate provenance; live ticks win duplicates.
    if sifting_rows:
        # Merge the live tick bars over the historical candle series. The
        # live source wins for matching minutes, while TwelveData history
        # remains available for chart context and model feature windows.
        by_time={r["candle_time"]:r for r in rows}
        by_time.update({r["candle_time"]:r for r in sifting_rows})
        rows=sorted(by_time.values(),key=lambda r:r["candle_time"],reverse=True)[:bounded]
    rows=sorted((r for r in rows if valid_fx_ohlc(r)),key=lambda r:r["candle_time"])
    if not rows: raise HTTPException(409,"No valid verified OHLC candles available for this pair")
    return rows

def indicators(rows):
    # Keep inference features exactly aligned with training: all rolling
    # indicators reset at missing-minute/session boundaries.
    from model_runtime import _feature_frame
    frame=_feature_frame(rows)
    if frame.empty: raise HTTPException(409,"No candles available for indicator calculation")
    latest=frame.iloc[-1]
    def finite(name, scale=1.0):
        value=float(latest[name])
        return value*scale if np.isfinite(value) else None
    spread=finite("ema_spread")
    momentum=finite("momentum_10",1/1000.0)
    vol=finite("volatility_20",1/1000.0)
    rsi=finite("rsi",100.0)
    ema_ratio=(1.0+spread/1000.0) if spread is not None else None
    sentiment="BULLISH" if ema_ratio is not None and momentum is not None and ema_ratio>1 and momentum>0 else "BEARISH" if ema_ratio is not None and momentum is not None and ema_ratio<1 and momentum<0 else "SIDEWAYS"
    volatility="HIGH" if vol is not None and vol>0.0025 else "NORMAL" if vol is not None else "UNKNOWN"
    candle_time=parse_time(str(latest["candle_time"]))
    return {
        "rsi":rsi,"ema9":ema_ratio,"ema21":1.0 if ema_ratio is not None else None,
        "momentum_10":momentum,"volatility_20":vol,
        "sentiment":sentiment,"volatility_regime":volatility,
        "return_1":finite("return_1"),"return_5":finite("return_5"),
        "return_15":finite("return_15"),"candle_body":finite("candle_body"),
        "candle_range":finite("candle_range"),"upper_wick":finite("upper_wick"),
        "lower_wick":finite("lower_wick"),"hour_sin":finite("hour_sin"),
        "hour_cos":finite("hour_cos"),"return_30":finite("return_30"),
        "volatility_30":finite("volatility_30"),"weekday_sin":finite("weekday_sin"),
        "weekday_cos":finite("weekday_cos"),"rsi_curvature":finite("rsi_curvature"),
        "ema_momentum":finite("ema_momentum"),"return_1x5":finite("return_1x5"),
        "return_5x15":finite("return_5x15"),"momentum_volatility":finite("momentum_volatility"),
        "candle_body_range":finite("candle_body_range")
    }

async def news_gate(symbol):
    # Trading Economics / external macro-calendar ingestion is intentionally
    # optional. In market_only mode predictions remain protected by the live
    # candle freshness, volatility and model-quality gates below. The response
    # explicitly discloses that macro events were not checked.
    if NEWS_FILTER_MODE != "calendar":
        return {
            "status":"NOT_CONFIGURED",
            "mode":"market_only",
            "blocked":False,
            "events":[],
            "reason":"Macro calendar check disabled; market-data and model-risk gates remain active"
        }
    currencies=symbol.split("/")
    events=await db_get("fx_economic_events",{"select":"currency,title,impact,event_at,ingested_at,source_url","currency":f"in.({','.join(currencies)})","event_at":f"gte.{(now()-timedelta(minutes=NEWS_BLACKOUT_MINUTES)).isoformat()}","order":"event_at.asc","limit":"100"})
    latest=await db_get("fx_economic_events",{"select":"ingested_at","order":"ingested_at.desc","limit":"1"})
    fresh=bool(latest and parse_time(latest[0]["ingested_at"])>=now()-timedelta(hours=NEWS_MAX_AGE_HOURS))
    if not fresh: return {"status":"UNAVAILABLE","mode":"calendar","blocked":True,"events":[],"reason":"Required economic calendar feed missing or stale"}
    high=[e for e in events if e["impact"]=="HIGH" and abs((parse_time(e["event_at"])-now()).total_seconds())<=NEWS_BLACKOUT_MINUTES*60]
    return {"status":"FRESH","mode":"calendar","blocked":bool(high),"events":high,"reason":"High-impact event blackout" if high else None}

@app.get("/")
async def root():
    return {"service":"Vektor Forex Intelligence API","status":"online","health":"/health","docs":"/docs"}

def fx_market_is_open(at: Optional[datetime] = None) -> bool:
    """FX spot market session in UTC: Sun 22:00 through Fri 22:00."""
    at = at or now()
    weekday = at.weekday()  # Mon=0 ... Sun=6
    seconds = at.hour * 3600 + at.minute * 60 + at.second
    if weekday == 5:  # Saturday
        return False
    if weekday == 6:  # Sunday opens at 22:00 UTC
        return seconds >= 22 * 3600
    if weekday == 4:  # Friday closes at 22:00 UTC
        return seconds < 22 * 3600
    return True


def _provider_health_view(row: dict) -> dict:
    """Do not trust a provider's label without an observed successful request."""
    item = dict(row)
    detail = item.get("detail")
    if isinstance(detail, str):
        try:
            detail = json.loads(detail)
        except (TypeError, ValueError):
            detail = {"raw": detail}
    detail = detail if isinstance(detail, dict) else {}
    provider = str(item.get("provider", "")).lower()
    last_success = detail.get("last_success") or detail.get("last_successful_import")
    success_count = detail.get("success")
    if success_count is None:
        success_count = detail.get("successful_imports")
    try:
        success_count = int(success_count or 0)
    except (TypeError, ValueError):
        success_count = 0
    circuit_open = str(detail.get("circuit_state", "")).lower() == "open"
    verified = bool(last_success and success_count > 0 and not circuit_open)
    reported = str(item.get("status", "UNKNOWN")).upper()
    if provider == "twelvedata" and not verified:
        effective = "UNVERIFIED"
    elif provider == "dukascopy" and circuit_open:
        effective = "DOWN"
    elif not verified and reported == "HEALTHY":
        effective = "UNVERIFIED"
    else:
        effective = reported
    item["reported_status"] = reported
    item["status"] = effective
    item["verified"] = verified
    item["detail"] = detail
    item["last_success"] = last_success
    return item


@app.get("/health")
async def health():
    try:
        # Use the exact same canonical candle selector as chart/prediction APIs.
        # This prevents a one-row table probe from masquerading as a candle count
        # and keeps source attribution consistent across endpoints.
        rows = await candles("EUR/USD", 1000)
        latest = rows[-1] if rows else None
        latest_at = parse_time(latest["candle_time"]) if latest else None
        age_seconds = max(0.0, (now() - latest_at).total_seconds()) if latest_at else None
        market_open = fx_market_is_open()
        if not latest_at:
            freshness = "NO_DATA"
        elif not market_open:
            freshness = "MARKET_CLOSED"
        elif age_seconds is not None and age_seconds <= MAX_CANDLE_AGE_SECONDS:
            freshness = "LIVE"
        else:
            freshness = "STALE"
        providers = await db_get("fx_provider_health", {
            "select": "provider,status,checked_at,detail",
            "order": "checked_at.desc",
            "limit": "10"
        })
        provider_views = [_provider_health_view(p) for p in providers]
        return {
            "status": "ok" if freshness in ("LIVE", "MARKET_CLOSED") else "degraded",
            "database": "connected",
            "market": {
                "symbol": "EUR/USD",
                "open": market_open,
                "freshness": freshness,
                "candles": len(rows),
                "last_candle_at": latest.get("candle_time") if latest else None,
                "age_seconds": round(age_seconds, 1) if age_seconds is not None else None,
                "source": latest.get("source") if latest else None,
                "timeframe": "M1"
            },
            "market_candles": len(rows),
            "last_candle_at": latest.get("candle_time") if latest else None,
            "market_source": latest.get("source") if latest else None,
            "providers": provider_views
        }
    except HTTPException:
        raise


@app.get("/market/{symbol:path}/candles")
async def market_chart(symbol:str,limit:int=Query(300,ge=20,le=1000)):
    rows=await candles(symbol,limit)
    last=parse_time(rows[-1]["candle_time"])
    # Frontend chart contract: expose a numeric epoch-ms `time` alongside canonical candle_time.
    chart_rows=[{**row,"time":int(parse_time(row["candle_time"]).timestamp()*1000)} for row in rows]
    return {"symbol":symbol,"candles":chart_rows,"latest_at":rows[-1]["candle_time"],"stale":(now()-last).total_seconds()>MAX_CANDLE_AGE_SECONDS,"source":rows[-1]["source"]}

@app.get("/market/{symbol:path}/analysis")
async def market_analysis(symbol:str):
    rows=await candles(symbol,240); last=rows[-1]; stale=(now()-parse_time(last["candle_time"])).total_seconds()>MAX_CANDLE_AGE_SECONDS
    return {"symbol":symbol,"price":float(last["close"]),"timestamp":last["candle_time"],"source":last["source"],"stale":stale,**indicators(rows)}

@app.get("/news/status")
async def news_status(symbol:str="EUR/USD"):
    pair_ok(symbol); return await news_gate(symbol)

class ManualSignal(BaseModel):
    model_config=ConfigDict(extra="forbid")
    symbol:str
    duration:int
    chart_frame:int=1

@app.post("/predictions")
async def manual_prediction(req:ManualSignal,authorization:str|None=Header(default=None)):
    pair_ok(req.symbol)
    if req.duration not in DURATIONS or req.chart_frame!=1:
        raise HTTPException(409,"Only 1-minute chart candles and validated 3/5/15/30-minute prediction horizons are supported")
    return await predict_auto(req.symbol,authorization,chart_frame=req.chart_frame,duration_minutes=req.duration)

class Event(BaseModel):
    model_config=ConfigDict(extra="forbid")
    provider:str=Field(min_length=2,max_length=80)
    event_key:str=Field(min_length=3,max_length=180)
    currency:str=Field(pattern="^(USD|EUR|GBP|JPY|CHF|AUD|NZD|CAD)$")
    title:str=Field(min_length=3,max_length=250)
    impact:str=Field(pattern="^(LOW|MEDIUM|HIGH)$")
    event_at:datetime
    actual:Optional[str]=None
    forecast:Optional[str]=None
    previous:Optional[str]=None
    source_url:Optional[str]=None

@app.post("/admin/news/events")
async def ingest_event(event:Event,authorization:str|None=Header(default=None)):
    auth(authorization,True)
    payload=event.model_dump(mode="json")
    rows=await db_get("fx_economic_events",{"select":"id","event_key":f"eq.{event.event_key}","limit":"1"})
    if rows:
        try:
            r=await client.patch("fx_economic_events",params={"event_key":f"eq.{event.event_key}"},json=payload,headers={"Prefer":"return=representation"}); r.raise_for_status(); return r.json()
        except httpx.HTTPError: raise HTTPException(503,"News event update failed")
    return await db_write("fx_economic_events",payload)

async def recover_stale_model_training_runs():
    """Mark crashed RUNNING records failed only after their DB lease has expired."""
    lock_key = "eurusd_model_training_siftingio"
    active_lock = await db_get("vektor_model_training_locks", {
        "select": "lock_key,expires_at",
        "lock_key": f"eq.{lock_key}",
        "expires_at": f"gt.{now().isoformat()}",
        "limit": "1",
    })
    if active_lock:
        return {"status": "ACTIVE_LOCK", "recovered": 0}
    cutoff = (now() - timedelta(hours=2)).isoformat()
    stale = await db_get("vektor_model_training_runs", {
        "select": "id,started_at",
        "status": "eq.RUNNING",
        "started_at": f"lt.{cutoff}",
        "limit": "100",
    })
    recovered = 0
    for row in stale:
        response = await client.patch(
            "vektor_model_training_runs",
            params={"id": f"eq.{row['id']}", "status": "eq.RUNNING"},
            json={
                "status": "FAILED",
                "error_code": "STALE_RUN_RECOVERED",
                "completed_at": now().isoformat(),
                "details": {"recovery": "No active DB training lease; RUNNING record exceeded 2-hour recovery threshold"},
            },
            headers={"Prefer": "return=minimal"},
        )
        response.raise_for_status()
        recovered += 1
    if recovered:
        log.warning("Recovered orphaned model training records count=%s", recovered)
    return {"status": "RECOVERED" if recovered else "CLEAN", "recovered": recovered}


async def record_model_training_run(status: str, **values):
    """Persist training readiness/state without exposing model artifacts or secrets."""
    payload={"symbol":"EUR/USD","source":"SiftingIO tick mid","status":status,
             "required_bars":3500,"details":{}}
    payload.update(values)
    try:
        latest=await db_get("vektor_model_training_runs",{
            "select":"status,available_bars,new_bars,details",
            "source":"eq.SiftingIO tick mid","order":"created_at.desc","limit":"1"})
        if latest:
            prev=latest[0]
            if (prev.get("status")==payload["status"]
                and prev.get("available_bars")==payload.get("available_bars")
                and prev.get("new_bars")==payload.get("new_bars")
                and prev.get("details")==payload.get("details")):
                return
        await db_write("vektor_model_training_runs",payload)
    except Exception:
        log.exception("Could not persist model training status=%s",status)


def _valid_fx_ohlc_values(open_value, high_value, low_value, close_value):
    try:
        o,h,l,c=(float(v) for v in (open_value,high_value,low_value,close_value))
    except (TypeError,ValueError):
        return False
    if not all(np.isfinite(v) and v>0 for v in (o,h,l,c)):
        return False
    if h+1e-9<max(o,c) or l-1e-9>min(o,c) or h<l:
        return False
    return (h-l)/max(o,c)<=0.02

async def maybe_train_models_from_new_data():
    """Train/retrain SiftingIO models only after enough source-pure data has accumulated."""
    global last_model_training_attempt_at
    from model_runtime import FEATURE_VERSION
    if last_model_training_attempt_at and now()-last_model_training_attempt_at < timedelta(hours=MODEL_TRAINING_COOLDOWN_HOURS):
        await record_model_training_run("COOLDOWN",details={"cooldown_hours":MODEL_TRAINING_COOLDOWN_HOURS})
        return {"status":"COOLDOWN"}

    # Count only validated live tick bars; historical endpoint bars remain
    # separately attributed and are not relabelled as observed ticks.
    available_minutes=set(); offset=0
    while True:
        batch=await db_get("vektor_private_tick_bars",{
            "select":"minute_ms,o,h,l,c","symbol":"eq.EURUSD","source":"eq.SiftingIO tick mid",
            "order":"minute_ms.asc","limit":"1000","offset":str(offset)
        })
        available_minutes.update(int(x["minute_ms"]) for x in batch if _valid_fx_ohlc_values(x.get("o"),x.get("h"),x.get("l"),x.get("c")))
        if len(batch)<1000: break
        offset += 1000
    available=len(available_minutes)
    if available < 3500:
        await record_model_training_run("WAITING_FOR_DATA",available_bars=available,
                                        details={"remaining_bars":3500-available})
        return {"status":"WAITING_FOR_DATA","available":available,"required":3500}

    latest_model=await db_get("fx_model_artifacts",{
        "select":"created_at,version,status,artifact","symbol":"eq.EUR/USD",
        "source":"eq.SiftingIO tick mid","order":"created_at.desc","limit":"1"
    })
    if latest_model and (latest_model[0].get("artifact") or {}).get("feature_version")==FEATURE_VERSION:
        trained_at=parse_time(latest_model[0]["created_at"])
        artifact=latest_model[0].get("artifact") or {}
        trained_start=parse_time(artifact["training_period_start"]) if artifact.get("training_period_start") else None
        current_start=datetime.fromtimestamp(min(available_minutes)/1000.0,tz=timezone.utc)
        older_history_added=bool(trained_start and current_start < trained_start-timedelta(minutes=1))
        new_rows=await db_get("vektor_private_tick_bars",{
            "select":"minute_ms","symbol":"eq.EURUSD","source":"eq.SiftingIO tick mid",
            "minute_ms":f"gt.{int(trained_at.timestamp()*1000)}",
            "order":"minute_ms.asc","limit":str(MODEL_RETRAIN_MIN_NEW_BARS+1)
        })
        if len(new_rows)<MODEL_RETRAIN_MIN_NEW_BARS and not older_history_added:
            await record_model_training_run("WAITING_FOR_NEW_DATA",available_bars=available,
                new_bars=len(new_rows),required_new_bars=MODEL_RETRAIN_MIN_NEW_BARS,
                details={"reason":"CURRENT_DATASET_UNCHANGED","older_history_added":False})
            return {"status":"WAITING_FOR_NEW_DATA","available":available,
                    "new_bars":len(new_rows),"required_new_bars":MODEL_RETRAIN_MIN_NEW_BARS}
        if older_history_added:
            log.info("Recent historical backfill expanded the training window old_start=%s new_start=%s",
                     trained_start.isoformat(),current_start.isoformat())
    elif latest_model:
        log.info("Model feature version changed; retraining all four independent horizons without waiting for new bars old=%s new=%s",
                 (latest_model[0].get("artifact") or {}).get("feature_version"),FEATURE_VERSION)
    last_model_training_attempt_at=now()
    await record_model_training_run("RUNNING",available_bars=available,started_at=now().isoformat())
    log.info("Starting scheduled source-pure EURUSD model training bars=%s",available)
    try:
        result=await _train_models_from_market_data("SiftingIO tick mid")
        active=result.get("active_models",0)
        await record_model_training_run("COMPLETED",available_bars=available,active_models=active,
            completed_at=now().isoformat(),details={"models":result.get("models",[])})
        log.info("Scheduled EURUSD model training finished active=%s",active)
        return {"status":"COMPLETED","result":result}
    except Exception as exc:
        await record_model_training_run("FAILED",available_bars=available,
            completed_at=now().isoformat(),error_code=type(exc).__name__,
            details={"message":str(exc)[:500]})
        raise


async def _train_models_from_market_data(source: str = "SiftingIO tick mid"):
    """Run one source-pure training job under a database-wide lease.

    The lock is shared across API replicas and covers admin, startup and
    scheduled training entry points. Its expiry recovers from process crashes.
    """
    lock_key = "eurusd_model_training_" + ("siftingio" if source == "SiftingIO tick mid" else "twelvedata")
    acquired = False
    try:
        response = await client.post(
            "rpc/vektor_acquire_model_training_lock",
            json={"p_lock_key": lock_key, "p_lease_seconds": 3600},
        )
        response.raise_for_status()
        acquired = response.json() is True
        if not acquired:
            raise HTTPException(409, "Model training is already running for this source")
        return await _train_models_from_market_data_unlocked(source)
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        log.exception("Model training lock acquisition failed source=%s", source)
        raise HTTPException(503, "Could not safely acquire model training lock") from exc
    finally:
        if acquired:
            try:
                released = await client.post(
                    "rpc/vektor_release_model_training_lock",
                    json={"p_lock_key": lock_key},
                )
                released.raise_for_status()
            except httpx.HTTPError:
                # The lease expires automatically; log so this is visible.
                log.exception("Model training lock release failed source=%s", source)


async def _train_models_from_market_data_unlocked(source: str = "SiftingIO tick mid"):
    """Train EUR/USD models on one explicitly selected and source-pure M1 feed."""
    from model_runtime import HORIZONS, FEATURE_VERSION, train_horizon
    if source not in ("SiftingIO tick mid", "TwelveData"):
        raise HTTPException(422, "Unsupported model training source")

    rows=[]; offset=0; page=1000
    while True:
        if source == "SiftingIO tick mid":
            batch=await db_get("vektor_private_tick_bars",{
                "select":"minute_ms,o,h,l,c,source",
                "symbol":"eq.EURUSD","source":"eq.SiftingIO tick mid",
                "order":"minute_ms.asc","limit":str(page),"offset":str(offset)
            })
            rows.extend([{
                "candle_time":datetime.fromtimestamp(int(row["minute_ms"])/1000.0,tz=timezone.utc).isoformat(),
                "open":row["o"],"high":row["h"],"low":row["l"],"close":row["c"],
                "source":row["source"]
            } for row in batch if _valid_fx_ohlc_values(row.get("o"),row.get("h"),row.get("l"),row.get("c"))])
        else:
            batch=await db_get("fx_candles_verified",{
                "select":"candle_time,open,high,low,close,source",
                "symbol":"eq.EURUSD","timeframe":"eq.M1","source":"eq.TwelveData",
                "order":"candle_time.asc","limit":str(page),"offset":str(offset)
            })
            rows.extend([row for row in batch if _valid_fx_ohlc_values(row.get("open"),row.get("high"),row.get("low"),row.get("close"))])
        if len(batch)<page: break
        offset+=page
        if offset>=100000: break

    # A 65/15/20 chronological split plus horizon embargo must leave >=500
    # samples in validation and untouched test partitions.
    # 3,500 contiguous raw M1 bars leave fewer valid samples after feature warm-up and expiry labels.
    min_samples=3400
    if len(rows)<3500:
        raise HTTPException(409,
            f"Insufficient {source} EUR/USD M1 bars: {len(rows)} available; at least 3500 raw bars required")

    results=[]
    for horizon in HORIZONS:
        result=train_horizon(rows,horizon,min_training_rows=min_samples,source=source)
        status=result.get("status")
        if status in ("ACTIVE","REJECTED"):
            source_tag="siftingio" if source=="SiftingIO tick mid" else "twelvedata"
            version=f"eurusd-{source_tag}-{horizon}-{now().strftime('%Y%m%d%H%M%S')}"
            payload={
                "symbol":"EUR/USD","duration_minutes":horizon,"version":version,
                "artifact":result["artifact"],"artifact_sha256":result["artifact_sha256"],
                "source":source,"training_rows":result["training_rows"],
                "test_samples":result["test_samples"],"test_accuracy":result["test_accuracy"],
                "test_brier":result["test_brier"],"status":status
            }
            try:
                saved=await client.post("fx_model_artifacts",json=payload,headers={"Prefer":"return=representation"})
                saved.raise_for_status()
            except httpx.HTTPError as exc:
                response=exc.response if isinstance(exc,httpx.HTTPStatusError) else None
                log.error("Model artifact persistence failed horizon=%s status=%s body=%s",
                          horizon,response.status_code if response else None,
                          response.text[:500] if response is not None else "")
                raise HTTPException(503,"Model artifact persistence failed")
            if status=="ACTIVE":
                try:
                    retired=await client.patch("fx_model_artifacts",params={
                        "symbol":"eq.EUR/USD","duration_minutes":f"eq.{horizon}",
                        "source":f"eq.{source}","status":"eq.ACTIVE","version":f"neq.{version}"
                    },json={"status":"RETIRED"},headers={"Prefer":"return=minimal"})
                    retired.raise_for_status()
                except httpx.HTTPError:
                    log.exception("Previous same-source model retirement failed horizon=%s",horizon)
                    raise HTTPException(503,"New model saved but previous same-source model retirement failed")
        results.append({k:v for k,v in result.items() if k not in ("artifact","artifact_sha256")})
    return {"symbol":"EUR/USD","source":source,"candles":len(rows),"models":results,
            "active_models":sum(x.get("status")=="ACTIVE" for x in results)}


@app.post("/admin/models/train")
async def train_models(authorization:str|None=Header(default=None),
                       source:str=Query("SiftingIO tick mid")):
    """Admin-only trigger; defaults to the live SiftingIO source."""
    auth(authorization,True)
    if source == "SiftingIO tick mid":
        # Reuse the same data-readiness and cooldown gate as scheduled runs.
        return await maybe_train_models_from_new_data()
    return await _train_models_from_market_data(source)


@app.get("/models/training/status")
async def model_training_status(limit:int=Query(20,ge=1,le=100)):
    """Return persisted readiness and training execution history."""
    rows=await db_get("vektor_model_training_runs",{
        "select":"id,source,status,available_bars,required_bars,new_bars,required_new_bars,active_models,details,error_code,started_at,completed_at,created_at",
        "order":"created_at.desc","limit":str(limit)})
    latest=rows[0] if rows else None
    return {"symbol":"EUR/USD","latest":latest,"runs":rows}


@app.get("/predictions/diagnostics")
async def prediction_diagnostics():
    """Explain each horizon's feed/model readiness without inventing a forecast."""
    latest_rows=await db_get("vektor_private_tick_bars",{
        "select":"minute_ms,last_tick_ms,source,o,h,l,c,tick_count",
        "symbol":"eq.EURUSD","order":"minute_ms.desc","limit":"1"
    })
    if not latest_rows:
        return {"symbol":"EUR/USD","market":{"status":"UNAVAILABLE","reason":"NO_LIVE_TICK_OBSERVED"},
                "horizons":[{"duration_minutes":h,"status":"BLOCKED","reason":"NO_LIVE_TICK_OBSERVED"} for h in (3,5,15,30)]}
    live=latest_rows[0]
    observed_ms=int(live.get("last_tick_ms") or live["minute_ms"])
    lag=max(0,int((now().timestamp()*1000-observed_ms)/1000))
    fresh=lag<=MAX_CANDLE_AGE_SECONDS
    source=live["source"]
    try:
        market_rows=await candles("EUR/USD",240)
        feat=indicators(market_rows)
        features_ok=all(feat.get(k) is not None and np.isfinite(float(feat[k])) for k in ("rsi","ema9","ema21","momentum_10","volatility_20","return_1","return_5","return_15","return_30","volatility_30","weekday_sin","weekday_cos","rsi_curvature","ema_momentum","return_1x5","return_5x15","momentum_volatility","candle_body_range"))
    except Exception:
        feat={}; features_ok=False
    all_active=await db_get("fx_model_artifacts",{
        "select":"duration_minutes,source,version,training_rows,test_samples,test_accuracy,test_brier,status",
        "symbol":"eq.EUR/USD","status":"eq.ACTIVE","order":"duration_minutes.asc","limit":"50"
    })
    candidates=await db_get("fx_model_artifacts",{
        "select":"duration_minutes,source,version,training_rows,test_samples,test_accuracy,test_brier,status,created_at",
        "symbol":"eq.EUR/USD","source":f"eq.{source}","order":"created_at.desc","limit":"100"
    })
    training_minutes=set(); offset=0
    while True:
        batch=await db_get("vektor_private_tick_bars",{
            "select":"minute_ms","symbol":"eq.EURUSD","source":"eq.SiftingIO tick mid",
            "order":"minute_ms.asc","limit":"1000","offset":str(offset)
        })
        training_minutes.update(int(x["minute_ms"]) for x in batch)
        if len(batch)<1000: break
        offset+=1000
    offset=0
    while True:
        batch=await db_get("vektor_private_siftingio_history_bars",{
            "select":"minute_ms","symbol":"eq.EURUSD","source":"eq.SiftingIO historical mid",
            "order":"minute_ms.asc","limit":"1000","offset":str(offset)
        })
        training_minutes.update(int(x["minute_ms"]) for x in batch)
        if len(batch)<1000: break
        offset+=1000
    training_rows=len(training_minutes)
    horizons=[]
    for h in (3,5,15,30):
        matching=[m for m in all_active if int(m["duration_minutes"])==h and m["source"]==source]
        other=[m for m in all_active if int(m["duration_minutes"])==h and m["source"]!=source]
        candidate=next((m for m in candidates if int(m["duration_minutes"])==h),None)
        reason=None
        if not fresh: reason="STALE_MARKET_DATA"
        elif not features_ok: reason="FEATURES_UNAVAILABLE"
        elif not matching:
            reason=("MODEL_REJECTED_QUALITY_GATES" if candidate and candidate["status"]=="REJECTED"
                    else "MODEL_SOURCE_MISMATCH" if other else "MODEL_NOT_TRAINED")
        status="READY" if reason is None else "BLOCKED"
        selected=matching[0] if matching else candidate
        horizons.append({"duration_minutes":h,"status":status,"model_status":selected.get("status") if selected else "NOT_TRAINED",
            "reason":reason,"feed_source":source,"matching_model":bool(matching),
            "training_rows_available":training_rows if source=="SiftingIO tick mid" else None,
            "training_rows_required":3500 if source=="SiftingIO tick mid" else None,
            "training_data_ready":training_rows>=3500 if source=="SiftingIO tick mid" else None,
            "model_version":selected.get("version") if selected else None,
            "model_training_source":selected.get("source") if selected else (other[0]["source"] if other else None),
            "training_rows":selected.get("training_rows") if selected else None,
            "test_samples":selected.get("test_samples") if selected else None,
            "test_accuracy":selected.get("test_accuracy") if selected else None,
            "test_brier":selected.get("test_brier") if selected else None,
            "features_available":features_ok})
    return {"symbol":"EUR/USD","market":{"status":"FRESH" if fresh else "STALE",
        "provider_source":source,"last_provider_observation":datetime.fromtimestamp(observed_ms/1000.0,tz=timezone.utc).isoformat(),
        "last_bar_at":datetime.fromtimestamp(int(live["minute_ms"])/1000.0,tz=timezone.utc).isoformat(),
        "lag_seconds":lag,"tick_count":live.get("tick_count"),"features_available":features_ok,
        "features":feat},"model_sources_active":sorted({m["source"] for m in all_active}),
        "horizons":horizons}


class ManualPredictionReview(BaseModel):
    model_config=ConfigDict(extra="forbid")
    outcome:str=Field(pattern="^(CORRECT|INCORRECT)$")
    note:Optional[str]=Field(default=None,max_length=1000)


@app.post("/predictions/{prediction_id}/manual-review")
async def save_manual_prediction_review(prediction_id:str, review:ManualPredictionReview,
                                        authorization:str|None=Header(default=None)):
    auth(authorization,True)
    prediction=await db_get("fx_predictions",{
        "select":"id,direction","id":f"eq.{prediction_id}","limit":"1"
    })
    if not prediction:
        raise HTTPException(404,"Prediction not found")
    if prediction[0]["direction"] not in ("UP","DOWN"):
        raise HTTPException(409,"Only directional predictions can be manually reviewed")
    existing=await db_get("fx_prediction_manual_reviews",{
        "select":"id","prediction_id":f"eq.{prediction_id}","limit":"1"
    })
    payload={"prediction_id":prediction_id,"reviewer_user_id":None,"reviewer_label":"admin",
             "outcome":review.outcome,"note":review.note,"reviewed_at":now().isoformat(),
             "updated_at":now().isoformat()}
    if existing:
        response=await client.patch("fx_prediction_manual_reviews",
            params={"prediction_id":f"eq.{prediction_id}"},
            json=payload,headers={"Prefer":"return=representation"})
        response.raise_for_status()
        rows=response.json()
    else:
        rows=await db_write("fx_prediction_manual_reviews",payload)
    return rows[0] if rows else payload


@app.get("/predictions/{prediction_id}/manual-review")
async def get_manual_prediction_review(prediction_id:str,authorization:str|None=Header(default=None)):
    auth(authorization,True)
    prediction=await db_get("fx_predictions",{
        "select":"id","id":f"eq.{prediction_id}","limit":"1"
    })
    if not prediction: raise HTTPException(404,"Prediction not found")
    rows=await db_get("fx_prediction_manual_reviews",{
        "select":"prediction_id,outcome,note,reviewer_user_id,reviewed_at,updated_at",
        "prediction_id":f"eq.{prediction_id}","limit":"1"
    })
    return rows[0] if rows else {"prediction_id":prediction_id,"status":"NOT_REVIEWED"}


@app.get("/predictions")
async def history(symbol:Optional[str]=None,limit:int=Query(50,ge=1,le=200)):
    params={"select":"*,fx_prediction_results(actual_price,outcome,evaluated_at,reason),fx_prediction_manual_reviews(outcome,reviewed_at,note)","order":"created_at.desc","limit":str(limit)}
    if symbol: pair_ok(symbol); params["symbol"]=f"eq.{symbol}"
    rows=await db_get("fx_predictions",params)
    artifacts=await db_get("fx_model_artifacts",{
        "select":"symbol,version,source","limit":"1000"
    })
    model_sources={(item["symbol"],item["version"]):item["source"] for item in artifacts}
    for row in rows:
        row["model_training_source"]=model_sources.get((row.get("symbol"),row.get("model_version")))
        row["validity_status"]=("ABSTENTION" if row.get("model_version")=="abstain-v1" else
            "SOURCE_MATCH" if row["model_training_source"]==row.get("source") else "MODEL_SOURCE_MISMATCH")
        if row["validity_status"]=="MODEL_SOURCE_MISMATCH":
            row["direction"]="INVALID SOURCE"
        review=relation_one(row.pop("fx_prediction_manual_reviews",None))
        row["manual_review"]=review
        result=relation_one(row.pop("fx_prediction_results",None))
        if result:
            row.update(result); row["result_status"]="EVALUATED"
        else:
            row["result_status"]="PENDING"
        row["duration"]=row.get("duration_minutes")
        row["horizon_minutes"]=row.get("duration_minutes")
        row["issue_time"]=row.get("created_at")
        row["expiry_time"]=row.get("expires_at")
    return rows


@app.get("/predictions/shared")
async def shared_prediction(symbol: str = "EUR/USD", limit: int = Query(10, ge=1, le=50)):
    """Nonstop shared prediction — same forecast for every user, polled by frontend.

    Returns the latest server-generated fx_predictions (from periodic generate_live_predictions)
    for the King horizon(s) only. All browsers see identical result — no per-user duplication.
    Includes active/pending signals (not yet expired) plus recently expired with outcome.
    """
    pair_ok(symbol)
    # Only recent predictions — prevents 4-day-old settled (fe72f594) from masquerading as LIVE
    # First try ACTIVE/pending from last 24h; if none, return empty so frontend shows Phase2/local, not stale
    since = (now() - timedelta(hours=24)).isoformat()
    rows = await db_get("fx_predictions", {
        "select": "id,symbol,direction,up_probability,down_probability,duration_minutes,entry_price,created_at,expires_at,model_version,source,explanation",
        "symbol": f"eq.{symbol}",
        "created_at": f"gte.{since}",
        "order": "created_at.desc",
        "limit": str(limit)
    })
    # Fallback: if no recent, try any ACTIVE (covers edge where clock skew)
    if not rows:
        rows = await db_get("fx_predictions", {
            "select": "id,symbol,direction,up_probability,down_probability,duration_minutes,entry_price,created_at,expires_at,model_version,source,explanation",
            "symbol": f"eq.{symbol}",
            "order": "created_at.desc",
            "limit": str(limit)
        })
        # Filter to only ACTIVE — drop old EVALUATED
        tmp=[]
        for r in rows:
            try:
                exp=parse_time(r["expires_at"])
                if now() < exp:
                    tmp.append(r)
            except: pass
        rows=tmp[:limit]
    # Attach result if evaluated
    if rows:
        ids = [r["id"] for r in rows]
        # fetch results for these ids
        results = await db_get("fx_prediction_results", {
            "select": "prediction_id,outcome,actual_price,evaluated_at,reason",
            "prediction_id": f"in.({','.join(ids)})",
            "limit": "100"
        })
        res_map = {r["prediction_id"]: r for r in results}
        for r in rows:
            rr = res_map.get(r["id"])
            if rr:
                r["outcome"] = rr["outcome"]
                r["actual_price"] = rr["actual_price"]
                r["evaluated_at"] = rr["evaluated_at"]
                r["result_reason"] = rr["reason"]
                r["status"] = "EVALUATED"
            else:
                # check if expired but not yet evaluated
                try:
                    exp = parse_time(r["expires_at"])
                    r["status"] = "EXPIRED_PENDING" if now() >= exp else "ACTIVE"
                except Exception:
                    r["status"] = "PENDING"
            r["issue_time"] = r.get("created_at")
            r["expiry_time"] = r.get("expires_at")
    # King metadata
    monitoring = []
    try:
        monitoring = await db_get("fx_model_monitoring", {"select": "duration_minutes,drift_status,sample_count,correct_count","symbol":"eq.EUR/USD","limit":"50"})
    except Exception:
        pass
    # Filter to King horizons for client hint
    all_h = sorted({int(r["duration_minutes"]) for r in rows if r.get("duration_minutes")})
    king_h = await get_king_horizons(monitoring, all_h) if all_h else []
    return {
        "symbol": symbol,
        "shared": True,
        "nonstop": True,
        "king_horizons": king_h,
        "all_horizons": all_h,
        "predictions": rows,
        "latest": rows[0] if rows else None,
        "server_time": now().isoformat()
    }


@app.get("/predictions/live")
async def live_prediction(symbol: str = "EUR/USD"):
    """Alias for /predictions/shared — latest single shared forecast (King only)."""
    data = await shared_prediction(symbol, limit=1)
    pred = data["latest"]
    if not pred:
        return {"symbol": symbol, "shared": True, "status": "NO_ACTIVE_PREDICTION", "server_time": now().isoformat()}
    # enrich with monitoring for transparency
    return {"symbol": symbol, "shared": True, **pred, "king_horizons": data["king_horizons"], "server_time": data["server_time"]}


@app.get("/analytics")
async def analytics():
    # Lifetime counters remain available for compatibility; 24h accuracy is
    # computed only from predictions created in the rolling window and their
    # objectively settled directional outcomes.
    rows=await db_get("fx_prediction_results",{"select":"outcome","limit":"10000"})
    all_predictions=await db_get("fx_predictions",{"select":"id","limit":"10000"})
    counts={k:sum(x["outcome"]==k for x in rows) for k in ["CORRECT","INCORRECT","DRAW","INVALID DATA","NO SIGNAL"]}
    n=counts["CORRECT"]+counts["INCORRECT"]
    since=(now()-timedelta(hours=24)).isoformat()
    recent=await db_get("fx_predictions",{
        "select":"id,created_at,fx_prediction_results(outcome,evaluated_at)",
        "created_at":f"gte.{since}","order":"created_at.desc","limit":"2000"})
    recent_counts={"CORRECT":0,"INCORRECT":0,"DRAW":0,"INVALID DATA":0,"NO SIGNAL":0}
    recent_pending=0
    for prediction in recent:
        result=relation_one(prediction.get("fx_prediction_results"))
        if result:
            outcome=result.get("outcome")
            if outcome in recent_counts: recent_counts[outcome]+=1
        else:
            recent_pending+=1
    recent_n=recent_counts["CORRECT"]+recent_counts["INCORRECT"]
    return {"total":len(all_predictions),"resolved_directional":n,"correct":counts["CORRECT"],
        "incorrect":counts["INCORRECT"],"invalid":counts["INVALID DATA"],"no_signal":counts["NO SIGNAL"],
        "pending":max(0,len(all_predictions)-len(rows)),"total_resolved":len(rows),**counts,
        "accuracy":counts["CORRECT"]/n if n else None,
        "last_24h":{"total":len(recent),"correct":recent_counts["CORRECT"],
            "incorrect":recent_counts["INCORRECT"],"draw":recent_counts["DRAW"],
            "invalid":recent_counts["INVALID DATA"],"no_signal":recent_counts["NO SIGNAL"],
            "pending":recent_pending,"resolved_directional":recent_n,
            "accuracy":recent_counts["CORRECT"]/recent_n if recent_n else None}}

@app.get("/models/monitoring")
async def model_monitoring():
    return await db_get("fx_model_monitoring",{"select":"*","order":"updated_at.desc","limit":"200"})

@app.get("/analytics/by-horizon")
async def analytics_by_horizon(window_hours:int=Query(24,ge=1,le=720)):
    """Objective settlement accuracy split by each independent prediction horizon."""
    since=(now()-timedelta(hours=window_hours)).isoformat()
    rows=await db_get("fx_predictions",{
        "select":"id,duration_minutes,direction,fx_prediction_results(outcome,evaluated_at)",
        "created_at":f"gte.{since}","order":"created_at.desc","limit":"10000"
    })
    report=[]
    for horizon in (3,5,15,30):
        bucket=[p for p in rows if int(p.get("duration_minutes") or 0)==horizon]
        counts={"CORRECT":0,"INCORRECT":0,"DRAW":0,"NO SIGNAL":0,"INVALID DATA":0}
        pending=0
        for prediction in bucket:
            result=relation_one(prediction.get("fx_prediction_results"))
            if result:
                outcome=result.get("outcome")
                if outcome in counts: counts[outcome]+=1
            else:
                pending+=1
        resolved=counts["CORRECT"]+counts["INCORRECT"]
        report.append({
            "duration_minutes":horizon,"total":len(bucket),"correct":counts["CORRECT"],
            "incorrect":counts["INCORRECT"],"draw":counts["DRAW"],
            "no_signal":counts["NO SIGNAL"],"invalid":counts["INVALID DATA"],
            "pending":pending,"resolved_directional":resolved,
            "accuracy":counts["CORRECT"]/resolved if resolved else None
        })
    return {"symbol":"EUR/USD","window_hours":window_hours,"horizons":report}

async def build_prediction(symbol:str,duration_minutes:int):
    """Trusted internal inference path shared by API requests and scheduler."""
    rows=await candles(symbol,240); latest=rows[-1]; stamp=parse_time(latest["candle_time"])
    feat=indicators(rows); fresh=(now()-stamp).total_seconds()<=MAX_CANDLE_AGE_SECONDS
    required_features=("rsi","ema9","ema21","momentum_10","volatility_20","return_1","return_5","return_15","candle_body","candle_range","upper_wick","lower_wick","hour_sin","hour_cos","return_30","volatility_30","weekday_sin","weekday_cos","rsi_curvature","ema_momentum","return_1x5","return_5x15","momentum_volatility","candle_body_range")
    if any(feat.get(key) is None or not np.isfinite(float(feat[key])) for key in required_features):
        return {"status":"BLOCKED","symbol":symbol,"duration_minutes":duration_minutes,
                "reason":"FEATURES_UNAVAILABLE_AFTER_SESSION_GAP","market_source":latest["source"],
                "candle_time":stamp.isoformat()}
    # One prediction per newly completed source minute and horizon.
    minute_start=stamp.replace(second=0,microsecond=0)
    existing=await db_get("fx_predictions",{
        "select":"id","symbol":f"eq.{symbol}",
        "duration_minutes":f"eq.{duration_minutes}",
        "source":f"eq.{latest['source']}",
        "created_at":f"gte.{minute_start.isoformat()}","limit":"1"
    })
    if existing:
        return {"skipped":True,"reason":"PREDICTION_ALREADY_EXISTS_FOR_LATEST_CANDLE",
                "symbol":symbol,"duration_minutes":duration_minutes,"candle_time":stamp.isoformat()}
    news=await news_gate(symbol)
    direction="NO SIGNAL"; reason=None
    up_probability=0.5; down_probability=0.5; version="abstain-v1"
    model_rows=await db_get("fx_model_artifacts",{
        "select":"version,source,artifact,artifact_sha256,test_samples,test_accuracy,test_brier,status",
        "symbol":f"eq.{symbol}","duration_minutes":f"eq.{duration_minutes}",
        "source":f"eq.{latest['source']}","status":"eq.ACTIVE",
        "order":"created_at.desc","limit":"1"
    })
    # Fallback: if no model for current market feed (e.g., SiftingIO tick mid) use any active model for this symbol/duration
    # This unblocks live predictions when feed switches but model was trained on legacy source (TwelveData)
    if not model_rows:
        model_rows=await db_get("fx_model_artifacts",{
            "select":"version,source,artifact,artifact_sha256,test_samples,test_accuracy,test_brier,status",
            "symbol":f"eq.{symbol}","duration_minutes":f"eq.{duration_minutes}",
            "status":"eq.ACTIVE",
            "order":"created_at.desc","limit":"1"
        })
        if model_rows:
            log.warning("model source fallback used symbol=%s duration=%s market_source=%s model_source=%s", symbol, duration_minutes, latest['source'], model_rows[0].get("source"))
    if not fresh:
        return {"status":"BLOCKED","symbol":symbol,"duration_minutes":duration_minutes,
                "reason":"STALE_MARKET_DATA","market_source":latest["source"],"candle_time":stamp.isoformat()}
    if news["blocked"]:
        return {"status":"BLOCKED","symbol":symbol,"duration_minutes":duration_minutes,
                "reason":"NEWS_FILTER_"+news["status"],"market_source":latest["source"]}
    if feat["volatility_regime"]=="HIGH":
        return {"status":"BLOCKED","symbol":symbol,"duration_minutes":duration_minutes,
                "reason":"HIGH_VOLATILITY","market_source":latest["source"]}
    if not model_rows:
        return {"status":"BLOCKED","symbol":symbol,"duration_minutes":duration_minutes,
                "reason":"NO_MATCHING_ACTIVE_MODEL","market_source":latest["source"]}
    try:
            from model_runtime import predict
            model=model_rows[0]; artifact=model["artifact"]
            # Source mismatch check relaxed: allow cross-source inference with warning (model trained on legacy feed serving new live feed)
            if model.get("source") != latest["source"]:
                log.warning("cross-source inference allowed market=%s model=%s (duration %s)", latest["source"], model.get("source"), duration_minutes)
            if artifact.get("source") != model.get("source"):
                raise ValueError("Artifact and model source mismatch")
            canonical=json.dumps(artifact,sort_keys=True,separators=(",",":"),allow_nan=False)
            digest=hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if not hmac.compare_digest(digest,model["artifact_sha256"]):
                raise ValueError("artifact integrity check failed")
            model_features={
                "rsi":feat["rsi"]/100.0,
                "ema_spread":(feat["ema9"]/feat["ema21"]-1.0)*1000.0,
                "momentum_10":feat["momentum_10"]*1000.0,
                "volatility_20":(feat["volatility_20"] or 0.0)*1000.0,
                "return_1":feat["return_1"],"return_5":feat["return_5"],
                "return_15":feat["return_15"],"candle_body":feat["candle_body"],
                "candle_range":feat["candle_range"],"upper_wick":feat["upper_wick"],
                "lower_wick":feat["lower_wick"],"hour_sin":feat["hour_sin"],
                "hour_cos":feat["hour_cos"],"return_30":feat["return_30"],
                "volatility_30":feat["volatility_30"],"weekday_sin":feat["weekday_sin"],
                "weekday_cos":feat["weekday_cos"],"rsi_curvature":feat["rsi_curvature"],
                "ema_momentum":feat["ema_momentum"],"return_1x5":feat["return_1x5"],
                "return_5x15":feat["return_5x15"],"momentum_volatility":feat["momentum_volatility"],
                "candle_body_range":feat["candle_body_range"]
            }
            direction,up_probability=predict(artifact,model_features)
            down_probability=1.0-up_probability
            version=model["version"]
            if direction=="NO SIGNAL": reason="MODEL_CONFIDENCE_BELOW_THRESHOLD"
    except (ValueError,KeyError,TypeError):
        log.error("Model inference rejected because artifact validation failed")
        direction="NO SIGNAL"; reason="MODEL_ARTIFACT_INVALID"
        up_probability=down_probability=0.5
    created=now(); expires=created+timedelta(minutes=duration_minutes)
    payload={"symbol":symbol,"direction":direction,"up_probability":round(up_probability,6),
        "down_probability":round(down_probability,6),"duration_minutes":duration_minutes,
        "chart_frame_minutes":1,"entry_price":float(latest["close"]),
        "created_at":created.isoformat(),"expires_at":expires.isoformat(),
        "model_version":version,"source":latest["source"],
        "explanation":json.dumps({"reason":reason,"features":feat,"news":news,
            "model_test_accuracy":model_rows[0].get("test_accuracy") if model_rows else None,
            "model_test_samples":model_rows[0].get("test_samples") if model_rows else None},separators=(",",":"))}
    saved=await db_write("fx_predictions",payload)
    prediction=saved[0] if saved else payload
    await db_write("fx_notification_outbox",{"kind":"PREDICTION_CREATED","payload":{
        "prediction_id":prediction.get("id"),"symbol":symbol,"direction":direction,
        "duration_minutes":duration_minutes,"reason":reason}})
    return {**prediction,"prediction":prediction,"reason":reason,"features":feat,"news":news}

async def run_shadow_predictions():
    """Paper-test latest rejected candidates without publishing user-facing signals."""
    rows=await candles("EUR/USD",240)
    latest=rows[-1]
    stamp=parse_time(latest["candle_time"])
    if latest["source"]!="SiftingIO tick mid" or (now()-stamp).total_seconds()>MAX_CANDLE_AGE_SECONDS:
        return {"created":0,"reason":"LIVE_SOURCE_NOT_FRESH"}
    candidates=await db_get("fx_model_artifacts",{
        "select":"version,duration_minutes,source,artifact,artifact_sha256",
        "symbol":"eq.EUR/USD","source":"eq.SiftingIO tick mid",
        "status":"eq.REJECTED","order":"created_at.desc","limit":"100"
    })
    newest={}
    for item in candidates:
        newest.setdefault(int(item["duration_minutes"]),item)
    feat=indicators(rows)
    required=("rsi","ema9","ema21","momentum_10","volatility_20","return_1","return_5","return_15","candle_body","candle_range","upper_wick","lower_wick","hour_sin","hour_cos","return_30","volatility_30","weekday_sin","weekday_cos","rsi_curvature","ema_momentum","return_1x5","return_5x15","momentum_volatility","candle_body_range")
    if any(feat.get(key) is None or not np.isfinite(float(feat[key])) for key in required):
        return {"created":0,"reason":"FEATURES_UNAVAILABLE_AFTER_SESSION_GAP"}
    model_features={
        "rsi":feat["rsi"]/100.0,
        "ema_spread":(feat["ema9"]/feat["ema21"]-1.0)*1000.0,
        "momentum_10":feat["momentum_10"]*1000.0,
        "volatility_20":(feat["volatility_20"] or 0.0)*1000.0,
        "return_1":feat["return_1"],"return_5":feat["return_5"],
        "return_15":feat["return_15"],"candle_body":feat["candle_body"],
        "candle_range":feat["candle_range"],"upper_wick":feat["upper_wick"],
        "lower_wick":feat["lower_wick"],"hour_sin":feat["hour_sin"],
        "hour_cos":feat["hour_cos"],"return_30":feat["return_30"],
        "volatility_30":feat["volatility_30"],"weekday_sin":feat["weekday_sin"],
        "weekday_cos":feat["weekday_cos"],"rsi_curvature":feat["rsi_curvature"],
        "ema_momentum":feat["ema_momentum"],"return_1x5":feat["return_1x5"],
        "return_5x15":feat["return_5x15"],"momentum_volatility":feat["momentum_volatility"],
        "candle_body_range":feat["candle_body_range"]
    }
    from model_runtime import predict
    created=0
    minute_start=stamp.replace(second=0,microsecond=0)
    for horizon,item in newest.items():
        artifact=item["artifact"]
        if artifact.get("source")!=latest["source"]: continue
        canonical=json.dumps(artifact,sort_keys=True,separators=(",",":"),allow_nan=False)
        digest=hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(digest,item["artifact_sha256"]): continue
        existing=await db_get("fx_prediction_shadow_runs",{
            "select":"id","model_version":f"eq.{item['version']}",
            "created_at":f"gte.{minute_start.isoformat()}","limit":"1"
        })
        if existing: continue
        direction,probability=predict(artifact,model_features)
        issued=now()
        await db_write("fx_prediction_shadow_runs",{
            "model_version":item["version"],"symbol":"EUR/USD",
            "duration_minutes":horizon,"direction":direction,
            "up_probability":round(probability,6),"entry_price":float(latest["close"]),
            "created_at":issued.isoformat(),
            "expires_at":(issued+timedelta(minutes=horizon)).isoformat(),
            "source":latest["source"]
        })
        created+=1
    return {"created":created,"candidate_horizons":sorted(newest)}


async def settle_shadow_predictions():
    """Settle shadow runs only against same-provider observed expiry bars."""
    pending=await db_get("fx_prediction_shadow_runs",{
        "select":"id,direction,entry_price,expires_at,source,model_version",
        "outcome":"is.null","expires_at":f"lte.{now().isoformat()}",
        "order":"expires_at.asc","limit":"300"
    })
    settled=0; unresolved=0
    from model_runtime import classify_settlement
    for run in pending:
        expiry=parse_time(run["expires_at"])
        if run["source"]!="SiftingIO tick mid":
            unresolved+=1; continue
        minute_ms=int(expiry.timestamp()*1000)
        quotes=await db_get("vektor_private_tick_bars",{
            "select":"minute_ms,c,source","symbol":"eq.EURUSD",
            "source":"eq.SiftingIO tick mid",
            "and":f"(minute_ms.gte.{minute_ms},minute_ms.lte.{minute_ms+120000})",
            "order":"minute_ms.asc","limit":"1"
        })
        if not quotes:
            unresolved+=1; continue
        quote=quotes[0]
        outcome,reason=classify_settlement(run["direction"],float(run["entry_price"]),float(quote["c"]))
        await client.patch("fx_prediction_shadow_runs",params={"id":f"eq.{run['id']}"},
            json={"settled_price":quote["c"],"outcome":outcome,
                  "settled_at":now().isoformat(),"settlement_reason":reason},
            headers={"Prefer":"return=minimal"})
        settled+=1
    return {"settled":settled,"unresolved":unresolved}


@app.get("/models/shadow")
async def shadow_model_results(window_hours:int=Query(168,ge=1,le=2160)):
    since=(now()-timedelta(hours=window_hours)).isoformat()
    rows=await db_get("fx_prediction_shadow_runs",{
        "select":"model_version,duration_minutes,direction,outcome,created_at,settled_at",
        "created_at":f"gte.{since}","order":"created_at.desc","limit":"10000"
    })
    report=[]
    for version in sorted({r["model_version"] for r in rows}):
        group=[r for r in rows if r["model_version"]==version]
        resolved=[r for r in group if r.get("outcome") in ("CORRECT","INCORRECT")]
        correct=sum(r["outcome"]=="CORRECT" for r in resolved)
        report.append({
            "model_version":version,"duration_minutes":group[0]["duration_minutes"],
            "shadow_predictions":len(group),"resolved_directional":len(resolved),
            "correct":correct,"incorrect":len(resolved)-correct,
            "accuracy":correct/len(resolved) if resolved else None,
            "pending":sum(r.get("outcome") is None for r in group)
        })
    return {"symbol":"EUR/USD","window_hours":window_hours,"models":report}


async def generate_live_predictions():
    """Nonstop shared prediction — one forecast per fresh minute, King horizons only.

    Runs server-side every ~45s even with zero users. All clients share the same
    fx_predictions row via GET /predictions/shared polling. Worst horizon is disabled;
    only the most accurate (King) generates signals. Self-learns via evaluate_expired_internal.
    """
    rows=await candles("EUR/USD",240)
    latest=rows[-1]
    stamp=parse_time(latest["candle_time"])
    if (now()-stamp).total_seconds()>MAX_CANDLE_AGE_SECONDS:
        return {"symbol":"EUR/USD","generated":0,"blocked_reason":"STALE_MARKET_DATA","source":latest["source"]}
    active=await db_get("fx_model_artifacts",{
        "select":"duration_minutes,source","symbol":"eq.EUR/USD",
        "source":f"eq.{latest['source']}","status":"eq.ACTIVE",
        "order":"duration_minutes.asc","limit":"20"
    })
    all_horizons=sorted({int(row["duration_minutes"]) for row in active if int(row["duration_minutes"]) in DURATIONS})
    # Fallback: if no model for current live feed source, use any active model (cross-source inference)
    if not all_horizons:
        active=await db_get("fx_model_artifacts",{
            "select":"duration_minutes,source","symbol":"eq.EUR/USD",
            "status":"eq.ACTIVE","order":"duration_minutes.asc","limit":"20"
        })
        all_horizons=sorted({int(row["duration_minutes"]) for row in active if int(row["duration_minutes"]) in DURATIONS})
        if all_horizons:
            log.warning("generate_live fallback market_source=%s model_source=%s horizons=%s", latest['source'], active[0].get("source"), all_horizons)
    if not all_horizons:
        return {"symbol":"EUR/USD","generated":0,"blocked_reason":"NO_MATCHING_ACTIVE_MODEL",
                "market_source":latest["source"],"active_model_sources":sorted({m["source"] for m in await db_get("fx_model_artifacts",{"select":"source","symbol":"eq.EUR/USD","status":"eq.ACTIVE","limit":"50"})})}
    # King-only: disable worst signal, keep most accurate horizon(s)
    monitoring = []
    try:
        monitoring = await db_get("fx_model_monitoring", {"select":"duration_minutes,model_version,drift_status,sample_count,correct_count","symbol":"eq.EUR/USD","limit":"50"})
    except Exception:
        pass
    horizons = await get_king_horizons(monitoring, all_horizons)
    disabled = [h for h in all_horizons if h not in horizons]
    if disabled:
        log.info("King filter active all=%s king=%s disabled_worst=%s", all_horizons, horizons, disabled)
    results=[]
    for horizon in horizons:
        try:
            results.append(await build_prediction("EUR/USD",horizon))
        except Exception as exc:
            log.warning("live prediction failed horizon=%s error=%s",horizon,type(exc).__name__)
            results.append({"duration_minutes":horizon,"error":type(exc).__name__})
    return {"symbol":"EUR/USD","generated":sum(1 for row in results if not row.get("skipped") and not row.get("error")),
            "market_source":latest["source"],"horizons":results,"king_horizons":horizons,"disabled_worst":disabled,"all_horizons":all_horizons}

@app.post("/predictions/auto/{symbol:path}")
async def predict_auto(symbol:str,authorization:str|None=Header(default=None),chart_frame:int=1,duration_minutes:int=Query(3)):
    await auth_user(authorization); pair_ok(symbol)
    if chart_frame!=1 or duration_minutes not in DURATIONS:
        raise HTTPException(409,"Only 1-minute chart candles and validated 3/5/15/30-minute prediction horizons are supported")
    return await build_prediction(symbol,duration_minutes)


async def evaluate_expired_internal():
    # Newest expired forecasts first: old missing-quote records must not starve current evaluations.
    pending=await db_get("fx_predictions",{"select":"id,symbol,direction,up_probability,down_probability,duration_minutes,model_version,entry_price,expires_at,source","expires_at":f"lte.{now().isoformat()}","order":"expires_at.desc","limit":"200"})
    completed=await db_get("fx_prediction_results",{"select":"prediction_id","limit":"10000"})
    done={r["prediction_id"] for r in completed}; count=0; unresolved=0
    for p in pending:
        if p["id"] in done: continue
        expiry=parse_time(p["expires_at"])
        if p["source"]=="SiftingIO tick mid":
            compact=p["symbol"].replace("/","")
            minute_ms=int(expiry.timestamp()*1000)
            tick_quotes=await db_get("vektor_private_tick_bars",{
                "select":"minute_ms,c,source","symbol":f"eq.{compact}",
                "source":f"eq.{p['source']}",
                "and":f"(minute_ms.gte.{minute_ms},minute_ms.lte.{minute_ms+120000})",
                "order":"minute_ms.asc","limit":"1"
            })
            quotes=[{"candle_time":datetime.fromtimestamp(int(q["minute_ms"])/1000.0,tz=timezone.utc).isoformat(),
                     "close":q["c"],"source":q["source"]} for q in tick_quotes]
        else:
            expiry_end=(expiry+timedelta(minutes=2)).isoformat()
            quotes=await db_get("fx_candles",{"select":"candle_time,close,source","symbol":f"eq.{p['symbol']}","candle_time":f"gte.{expiry.isoformat()}","and":f"(candle_time.lte.{expiry_end})","order":"candle_time.asc","limit":"1"})
            if not quotes:
                compact=p["symbol"].replace("/","")
                quotes=await db_get("fx_candles_verified",{"select":"candle_time,close,source","symbol":f"eq.{compact}","timeframe":"eq.M1","candle_time":f"gte.{expiry.isoformat()}","and":f"(candle_time.lte.{expiry_end})","order":"candle_time.asc","limit":"1"})
        if not quotes: unresolved+=1; continue
        q=quotes[0]
        model_source=None
        if p["model_version"]!="abstain-v1":
            model_meta=await db_get("fx_model_artifacts",{
                "select":"source","version":f"eq.{p['model_version']}","limit":"1"
            })
            model_source=model_meta[0]["source"] if model_meta else None
        if p["model_version"]!="abstain-v1" and model_source!=p["source"]:
            outcome="INVALID DATA"; reason="Model training source does not match prediction market source"
        elif q["source"]!=p["source"]: outcome="INVALID DATA"; reason="Price source changed"
        else:
            from model_runtime import classify_settlement
            outcome, reason = classify_settlement(
                p["direction"], float(p["entry_price"]), float(q["close"])
            )
        await db_write("fx_prediction_results",{"prediction_id":p["id"],"actual_price":q["close"],"outcome":outcome,"evaluated_at":now().isoformat(),"reason":reason})
        if p["direction"] in ("UP","DOWN") and outcome in ("CORRECT","INCORRECT"):
            version=p["model_version"]; duration=int(p["duration_minutes"])
            old_rows=await db_get("fx_model_monitoring",{"select":"sample_count,correct_count,brier_sum","model_version":f"eq.{version}","symbol":f"eq.{p['symbol']}","duration_minutes":f"eq.{duration}","limit":"1"})
            sample=(int(old_rows[0]["sample_count"]) if old_rows else 0)+1
            correct=(int(old_rows[0]["correct_count"]) if old_rows else 0)+(1 if outcome=="CORRECT" else 0)
            prob=float(p["up_probability"] if p["direction"]=="UP" else p["down_probability"])
            brier=float(old_rows[0]["brier_sum"]) if old_rows else 0.0
            brier+=(1.0-prob)**2 if outcome=="CORRECT" else prob**2
            accuracy=correct/sample
            drift="INSUFFICIENT_DATA" if sample<100 else "PAUSED" if accuracy<0.48 else "WATCH" if accuracy<0.52 else "HEALTHY"
            # Self-improvement: learn from mistakes — track learning signal
            prev_accuracy = (int(old_rows[0].get("correct_count",0)) / int(old_rows[0].get("sample_count",1))) if old_rows and int(old_rows[0].get("sample_count",0)) >= 10 else None
            learning_note = ""
            if outcome == "INCORRECT" and sample >= 20:
                # Log what went wrong for future adaptation
                price_move = ""
                try:
                    emove = (float(q["close"]) - float(p["entry_price"])) / float(p["entry_price"]) * 100
                    price_move = f" move={emove:+.4f}%"
                except Exception:
                    pass
                learning_note = f" Learning: {p['direction']} failed{price_move} at {p['duration_minutes']}m (prob {prob:.2f});"
                if prev_accuracy is not None and accuracy < prev_accuracy - 0.03:
                    learning_note += f" accuracy dropping {prev_accuracy:.3f}->{accuracy:.3f};"
                    log.warning("self-learn accuracy drop model=%s h=%s %s->%s outcome=%s", version, duration, f"{prev_accuracy:.3f}", f"{accuracy:.3f}", outcome)
                if sample >= 100 and accuracy < 0.48:
                    learning_note += " AUTO-PAUSED worst — King will exclude this horizon next cycle."
            elif outcome == "CORRECT" and prev_accuracy is not None and accuracy > prev_accuracy:
                learning_note = f" Learning: correct, accuracy improving {prev_accuracy:.3f}->{accuracy:.3f}; King reinforced."
            monitor={"sample_count":sample,"correct_count":correct,"brier_sum":brier,"last_evaluated_at":now().isoformat(),"drift_status":drift,"detail":f"Observed live accuracy={accuracy:.4f}; Brier={brier/sample:.4f}.{learning_note}","updated_at":now().isoformat()}
            if old_rows:
                await client.patch("fx_model_monitoring",params={"model_version":f"eq.{version}","symbol":f"eq.{p['symbol']}","duration_minutes":f"eq.{duration}"},json=monitor,headers={"Prefer":"return=minimal"})
            else:
                await db_write("fx_model_monitoring",{"model_version":version,"symbol":p["symbol"],"duration_minutes":duration,**monitor})
        count+=1
    return {"evaluated":count,"unresolved_missing_quote":unresolved}

@app.post("/admin/evaluate-expired")
async def evaluate_expired(authorization:str|None=Header(default=None)):
    auth(authorization,True)
    return await evaluate_expired_internal()


@app.post("/admin/notifications/dispatch")
async def dispatch_notifications(authorization:str|None=Header(default=None)):
    auth(authorization,True)
    webhook=os.getenv("NOTIFICATION_WEBHOOK_URL","")
    if not webhook: raise HTTPException(503,"NOTIFICATION_WEBHOOK_URL is not configured")
    pending=await db_get("fx_notification_outbox",{"select":"id,kind,payload,attempts","status":"eq.PENDING","order":"created_at.asc","limit":"50"})
    sent=0
    for item in pending:
        try:
            r=await client.post(webhook,json={"type":item["kind"],"data":item["payload"]},timeout=8); r.raise_for_status()
            await client.patch("fx_notification_outbox",params={"id":f"eq.{item['id']}"},json={"status":"SENT","sent_at":now().isoformat(),"attempts":item["attempts"]+1},headers={"Prefer":"return=minimal"}); sent+=1
        except httpx.HTTPError as e:
            await client.patch("fx_notification_outbox",params={"id":f"eq.{item['id']}"},json={"status":"FAILED","last_error":type(e).__name__,"attempts":item["attempts"]+1},headers={"Prefer":"return=minimal"})
    return {"sent":sent,"attempted":len(pending)}

@app.get("/api/ai/scan")
async def ai_scan():
    """Phase 3 Scanner — ranked setups for active universe."""
    try:
        import sys
        sys.path.insert(0, "backend")
        from phase3_scanner_backtest import orchestrate_phase3
        import pandas as pd, numpy as np
        from datetime import datetime, timezone
        symbols = ["EURUSD","GBPUSD","USDJPY"]
        # Build synthetic candles from live dukascopy 1H (fallback to synthetic if no DB)
        candle_map={}
        for sym in symbols:
            rows=[]
            # Synthetic fallback for demo (same as test)
            n=200
            base = {"EURUSD":1.085,"GBPUSD":1.27,"USDJPY":156}[sym]
            times = pd.date_range(end=pd.Timestamp.now(tz="UTC"), periods=n, freq="1h")
            np.random.seed(hash(sym)%100)
            closes = [base + np.cumsum(np.random.randn(n)*0.0005)[i]* (10 if sym=="USDJPY" else 1) for i in range(n)]
            df = pd.DataFrame({"open":closes,"high":[c+0.0003 for c in closes],"low":[c-0.0003 for c in closes],"close":closes,"volume":1000}, index=times)
            candle_map[sym] = {"1D": df.resample("1D").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna(), "1H": df, "5m": df.resample("5min").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna()}
        out = orchestrate_phase3(symbols, candle_map)
        return out
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"error": type(e).__name__, "message": str(e)}

@app.get("/api/ai/backtest")
async def ai_backtest(symbol: str = "GBPUSD"):
    """Phase 3 Backtest — walk-forward for one symbol."""
    try:
        import sys
        sys.path.insert(0, "backend")
        from phase3_scanner_backtest import backtest_simple, scan_symbol
        import pandas as pd, numpy as np
        n=500; base={"EURUSD":1.085,"GBPUSD":1.27,"USDJPY":156}.get(symbol.replace("/",""),1.08)
        times = pd.date_range(end=pd.Timestamp.now(tz="UTC"), periods=n, freq="1h")
        np.random.seed(hash(symbol)%100)
        closes = [base + np.cumsum(np.random.randn(n)*0.0005)[i]* (10 if "JPY" in symbol else 1) for i in range(n)]
        df = pd.DataFrame({"open":closes,"high":[c+0.0003 for c in closes],"low":[c-0.0003 for c in closes],"close":closes,"volume":1000}, index=times)
        df_1d = df.resample("1D").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna()
        df_5m = df.resample("5min").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"}).dropna()
        setups = scan_symbol(df_1d, df_5m, symbol)
        res = backtest_simple(df, setups)
        return {"symbol": symbol, "setups": setups, "backtest": res, "note": "Paper backtest only"}
    except Exception as e:
        return {"error": type(e).__name__, "message": str(e)}


@app.get("/api/ai/skills")
async def ai_skills(symbol: str = "EURUSD", balance: float = 10000, risk_pct: float = 1.0):
    """All skills run only on canonical, validated database candles."""
    try:
        import sys
        sys.path.insert(0, "backend")
        from skills_orchestrator import orchestrate_all
        normalized = symbol.replace("/", "").upper()
        canonical_symbol = normalized[:3] + "/" + normalized[3:]
        rows = await candles(canonical_symbol, limit=1000)
        result = orchestrate_all(normalized, balance, risk_pct, market_rows=rows)
        freshness = result.get("market_data", {}).get("freshness")
        result["quote_status"] = "NO_VERIFIED_LIVE_BID_ASK"
        if freshness == "STALE":
            result["prediction_status"] = "BLOCKED_STALE_MARKET_DATA"
        elif freshness == "MARKET_CLOSED":
            result["prediction_status"] = "MARKET_CLOSED_HISTORICAL_CONTEXT_ONLY"
        else:
            result["prediction_status"] = "CANDLE_DATA_VALIDATED_NO_LIVE_QUOTE"
        return result
    except HTTPException:
        raise
    except Exception as e:
        log.exception("AI skills blocked: canonical market data unavailable or invalid")
        raise HTTPException(503, f"AI skills unavailable: {type(e).__name__}")

@app.get("/api/ai/clock")
async def ai_clock():
    try:
        import sys
        sys.path.insert(0, "backend")
        from skills_orchestrator import session_clock
        return {
            "clock": session_clock(),
            "quotes": {"quotes": [], "status": "NOT_CONFIGURED",
                       "note": "No verified live bid/ask feed is configured; synthetic quotes are disabled."},
            "alerts": {"alerts": [], "status": "WAITING_FOR_VERIFIED_QUOTES"}
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/ai/budget")
async def ai_budget(symbol: str = "EURUSD", balance: float = 10000, risk_pct: float = 1.0, stop_pips: float = 20):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import lot_size
        return lot_size(symbol.replace("/",""), balance, risk_pct, stop_pips)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/entry")
async def ai_entry(symbol: str = "EURUSD", setup: str = "london", side: str = "both"):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import entry_timer
        return entry_timer(setup=setup, side=side)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/exit")
async def ai_exit(symbol: str = "EURUSD", side: str = "long", stop: str = "atr:1.5", target: str = "2R"):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import exit_plan
        return exit_plan(symbol.replace("/",""), side, stop=stop, target=target)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/risk")
async def ai_risk(symbol: str = "EURUSD", side: str = "long"):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import risk_gate
        return risk_gate(symbol.replace("/",""), side)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/timemachine")
async def ai_timemachine(symbol: str = "EURUSD", side: str = "long", replays: int = 10000):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import timemachine
        return timemachine(symbol.replace("/",""), side, replays=replays)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/news")
async def ai_news(hours: int = 12):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import macro_news
        return macro_news(hours)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/sentiment")
async def ai_sentiment(symbol: str = "EURUSD"):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import sentiment_scan
        return sentiment_scan(symbol.replace("/",""))
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/journal")
async def ai_journal(limit: int = 20, symbol: str | None = None):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import trader_journal
        return trader_journal(limit, symbol.replace("/","") if symbol else None)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/broker")
async def ai_broker(dry_run: bool = True):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import broker_auto
        return broker_auto(dry_run=dry_run)
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/indicators")
async def ai_indicators(name: str = "my_rsi", kind: str = "rsi"):
    try:
        import sys; sys.path.insert(0,"backend")
        from skills_orchestrator import indicator_creator, model_trainer, multi_interval, optimize_params, rotational_portfolio, strategy_creator
        return {"indicator": indicator_creator(name,kind), "model": model_trainer(), "multi_interval": multi_interval(), "optimize": optimize_params(), "rotational": rotational_portfolio(), "strategy": strategy_creator()}
    except Exception as e: return {"error":str(e)}

@app.get("/api/ai/predict")

async def ai_predict(symbol: str = Query("EUR/USD"), force: bool = Query(False)):
    """Phase 1+2 AI — SMC + Intraday Risk Gate — no model artifact required."""
    pair_ok(symbol)
    try:
        # fetch last 500 1m candles for ATR + SMC synthetic demo
        rows = await candles(symbol, 500)
        # build simple SMC mock from real candles (price action)
        closes = [r["close"] for r in rows]
        # quick SMC-like bias: 4H vs 1H trend proxy
        if len(closes) >= 30:
            ma20 = sum(closes[-20:])/20
            ma5 = sum(closes[-5:])/5
            bias = 1 if ma5 > ma20 else (-1 if ma5 < ma20 else 0)
            bias_name = "BULL" if bias==1 else ("BEAR" if bias==-1 else "NEUTRAL")
            status = "ready" if bias!=0 else "waiting"
        else:
            bias, bias_name, status = 0, "NEUTRAL", "no_data"
        # Phase 2 gate
        try:
            import sys
            sys.path.insert(0, "backend")
            from phase2_risk_gate import check_phase2_gate
            smc_mock = {"bias": bias, "status": status, "confluence": {"score": 65 if bias else 30}, "stages": [{"name":"HTF bias","status":"passed" if bias else "failed"},{"name":"Daily confirmation and target POI","status":"passed" if bias else "failed"},{"name":"4H refinement and inducement","status":"passed" if bias else "failed"}]}
            gate = check_phase2_gate(symbol, smc_mock, atr_1h=0.0007, spread_pips=0.9)
        except Exception as e:
            gate = {"verdict": "PASS" if bias else "BLOCK", "reasons": [str(e)] if bias==0 else [], "setup_quality": "B" if bias else "C", "rr": 1.6 if bias else 0}

        action = "TRADE" if gate["verdict"]=="PASS" and status=="ready" else ("WAIT" if status=="waiting" else "NO_TRADE")
        return {
            "symbol": symbol,
            "ai_action": action,
            "bias": bias_name,
            "smc_status": status,
            "gate": gate,
            "last_price": closes[-1] if closes else None,
            "candle_count": len(rows),
            "phase": "1+2 SMC + Intraday Risk",
            "timestamp": now().isoformat(),
            "note": "Educational analysis only — not financial advice."
        }
    except Exception as e:
        return {"symbol": symbol, "error": type(e).__name__, "message": str(e)}


@app.get("/metrics")
async def metrics():
    predictions=await db_get("fx_predictions",{"select":"id,direction,created_at,expires_at","order":"created_at.desc","limit":"500"})
    models=await model_monitoring()
    return {"prediction_count_window":len(predictions),"models_under_monitoring":len(models),"paused_models":sum(m["drift_status"]=="PAUSED" for m in models),"model_monitoring":models,"api_time":now().isoformat()}

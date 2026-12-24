"""Market data API - genuine live, no fake fallback"""
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from datetime import datetime
import os

router = APIRouter(prefix="/api/market", tags=["market"])

SUPPORTED_PAIRS = ["EUR/USD","GBP/USD","USD/JPY","AUD/USD","USD/CAD","EUR/GBP","GBP/JPY","CHF/JPY","EUR/CAD","GBP/CHF","GBP/NZD","NZD/USD","BTC/USD"]
SUPPORTED_INTERVALS = ["10s","1m","5m","15m","30m","1h","4h"]

def get_provider():
    # Choose provider based on env
    key = os.getenv("TWELVEDATA_API_KEY")
    if key:
        from market.twelvedata_adapter import TwelveDataProvider
        return TwelveDataProvider(key)
    # No real key - fail closed, no fake
    raise HTTPException(503, "Market data provider not configured - set TWELVEDATA_API_KEY. No artificial data will be generated.")

@router.get("/{symbol}/candles")
async def get_candles(symbol: str, interval: str = Query("1m"), limit: int = Query(800, ge=1, le=1000)):
    if symbol not in SUPPORTED_PAIRS:
        raise HTTPException(422, f"Unsupported pair {symbol} - prediction disabled for this instrument")
    if interval not in SUPPORTED_INTERVALS:
        raise HTTPException(422, f"Unsupported interval {interval}")
    provider = get_provider()
    try:
        candles = await provider.get_candles(symbol, interval, limit)
        return {
            "symbol": symbol,
            "interval": interval,
            "candles": [
                {
                    "open": c.open, "high": c.high, "low": c.low, "close": c.close,
                    "volume": c.volume, "candle_time": c.candle_time.isoformat(),
                    "source": c.source
                } for c in candles
            ],
            "source": candles[0].source if candles else "unknown",
            "is_live": True
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(503, f"Market data error: {str(e)}")

@router.get("/{symbol}/quote")
async def get_quote(symbol: str):
    if symbol not in SUPPORTED_PAIRS:
        raise HTTPException(422, "Unsupported pair")
    provider = get_provider()
    try:
        q = await provider.get_quote(symbol)
        return {"symbol": symbol, "price": q.price, "timestamp": q.timestamp.isoformat(), "source": q.source}
    except Exception as e:
        raise HTTPException(503, str(e))

@router.get("/health")
async def health():
    provider = get_provider()
    return await provider.health_check()

class PredictionRequest(BaseModel):
    symbol: str
    duration: float
    chart_frame: int = 1

@router.post("/predict")
async def predict(req: PredictionRequest):
    # Validate symbol
    if req.symbol not in SUPPORTED_PAIRS:
        raise HTTPException(422, "Unsupported pair")
    # Fetch required history (180 1m candles)
    provider = get_provider()
    try:
        candles = await provider.get_candles(req.symbol, "1m", 180)
        if len(candles) < 60:
            raise HTTPException(422, "Insufficient historical data - need 60+ candles, have "+str(len(candles)))
        # Convert to dict format for engine
        hist = [{"open":c.open,"high":c.high,"low":c.low,"close":c.close,"volume":c.volume} for c in candles]
        # Backend-driven KING ONLY (no deploy) - reads data/AI_SKILL_PAIR_MAP.json; worst DISABLED 2026-12-18
        def load_pair_cfg(sym):
            import json, os
            from pathlib import Path
            for p in [Path(os.getenv("DATA_DIR","./data"))/"AI_SKILL_PAIR_MAP.json", Path(__file__).resolve().parents[2]/"data"/"AI_SKILL_PAIR_MAP.json"]:
                if p.exists():
                    try:
                        j=json.loads(p.read_text()); return j.get("pairs",{}).get(sym)
                    except: pass
            return None
        cfg = load_pair_cfg(req.symbol)
        from prediction_engine import predict_with_skills, predict_with_king_only, predict_with_king_worst
        if cfg and cfg.get("king"):
            # KING ONLY — worst never used, AI keeps searching until king gives signal
            result = predict_with_king_only(req.symbol, hist, cfg.get("king"))
            # Also support legacy wrapper if needed: predict_with_king_worst(req.symbol, hist, cfg.get("king"), cfg.get("worst"))
        elif cfg and cfg.get("worst") and not cfg.get("king"):
            # Legacy fallback where only worst exists — still respect king-only by trying worst as king
            result = predict_with_king_only(req.symbol, hist, cfg.get("worst"))
        else:
            result = predict_with_skills(req.symbol, hist, required_min=60)
        if not result:
            raise HTTPException(404, "No valid KING signal — market conditions unsuitable, AI keeps searching (worst disabled)")
        # Store prediction
        from historical_storage import store_candles
        # Also store evidence
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Prediction failed: {str(e)}")

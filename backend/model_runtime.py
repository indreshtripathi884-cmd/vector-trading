"""Safe JSON-only EUR/USD model training and inference runtime.

Each artifact is trained and evaluated on one explicitly selected market-data
source. No pickle/joblib artifacts are loaded in production. Training is
chronological and embargoed.
"""
from __future__ import annotations
import hashlib
import json
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, brier_score_loss

FEATURE_NAMES = ["rsi", "ema_spread", "momentum_10", "volatility_20"]
HORIZONS = (1, 3, 5, 15, 30)


def _feature_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows).copy()
    if frame.empty:
        return frame
    frame["candle_time"] = pd.to_datetime(frame["candle_time"], utc=True)
    frame = frame.sort_values("candle_time").drop_duplicates("candle_time").reset_index(drop=True)
    for col in ("open", "high", "low", "close"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    close = frame["close"]
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    frame["rsi"] = (100 - 100 / (1 + gain / (loss + 1e-12))) / 100.0
    ema9 = close.ewm(span=9, adjust=False).mean()
    ema21 = close.ewm(span=21, adjust=False).mean()
    frame["ema_spread"] = (ema9 / ema21 - 1.0) * 1000.0
    frame["momentum_10"] = close.pct_change(10) * 1000.0
    frame["volatility_20"] = close.pct_change().rolling(20).std() * 1000.0
    frame["minute_ms"] = (frame["candle_time"].astype("int64") // 1_000_000).astype("int64")
    return frame


def _dataset(frame: pd.DataFrame, horizon: int):
    x, y, indices = [], [], []
    if len(frame) <= 30 + horizon:
        return np.empty((0, 4)), np.empty(0, dtype=int), np.empty(0, dtype=int)
    times = frame["minute_ms"].to_numpy()
    closes = frame["close"].to_numpy(dtype=float)
    features = frame[FEATURE_NAMES].to_numpy(dtype=float)
    for i in range(21, len(frame) - horizon):
        # No training sample may cross a missing minute.
        if times[i] - times[i - 20] != 20 * 60_000:
            continue
        if times[i + horizon] - times[i] != horizon * 60_000:
            continue
        if not np.isfinite(features[i]).all() or not np.isfinite(closes[i:i+horizon+1]).all():
            continue
        x.append(features[i])
        y.append(int(closes[i + horizon] > closes[i]))
        indices.append(i)
    return np.asarray(x, dtype=float), np.asarray(y, dtype=int), np.asarray(indices, dtype=int)


def train_horizon(rows: list[dict[str, Any]], horizon: int, min_training_rows: int = 2500, source: str = "TwelveData"):
    if horizon not in HORIZONS:
        raise ValueError("Unsupported prediction horizon")
    if source not in ("TwelveData", "SiftingIO tick mid"):
        raise ValueError("Unsupported model training source")
    observed_sources = {str(row["source"]) for row in rows if row.get("source") is not None}
    if observed_sources and observed_sources != {source}:
        raise ValueError("Training data must contain exactly one matching market source")
    frame = _feature_frame(rows)
    x, y, idx = _dataset(frame, horizon)
    if len(y) < min_training_rows:
        return {"status": "INSUFFICIENT_DATA", "horizon": horizon, "samples": int(len(y))}
    # Chronological train / validation / untouched test with horizon embargo.
    n = len(y)
    train_end = int(n * 0.65)
    val_start = train_end + horizon + 20
    val_end = int(n * 0.80)
    test_start = val_end + horizon + 20
    if min(train_end, val_end - val_start, n - test_start) < 500:
        return {"status": "INSUFFICIENT_SPLITS", "horizon": horizon, "samples": int(n)}
    if len(np.unique(y[:train_end])) < 2:
        return {"status": "ONE_CLASS_TRAINING", "horizon": horizon, "samples": int(n)}
    scaler = StandardScaler()
    x_train = scaler.fit_transform(x[:train_end])
    model = LogisticRegression(C=0.1, max_iter=2000, class_weight="balanced", random_state=17)
    model.fit(x_train, y[:train_end])
    val_prob = model.predict_proba(scaler.transform(x[val_start:val_end]))[:, 1]
    test_prob = model.predict_proba(scaler.transform(x[test_start:]))[:, 1]
    val_acc = float(accuracy_score(y[val_start:val_end], val_prob >= 0.5))
    test_acc = float(accuracy_score(y[test_start:], test_prob >= 0.5))
    test_brier = float(brier_score_loss(y[test_start:], test_prob))
    artifact = {
        "format": "vektor-logistic-v1",
        "symbol": "EUR/USD",
        "source": source,
        "timeframe": "M1",
        "duration_minutes": horizon,
        "feature_names": FEATURE_NAMES,
        "mean": scaler.mean_.astype(float).tolist(),
        "scale": scaler.scale_.astype(float).tolist(),
        "coefficients": model.coef_[0].astype(float).tolist(),
        "intercept": float(model.intercept_[0]),
        "decision_threshold": 0.55,
        "validation_accuracy": val_acc,
        "trained_at": pd.Timestamp.now(tz="UTC").isoformat(),
    }
    # Require a real holdout, reasonable calibration, and repeatable validation.
    active = len(test_prob) >= 500 and test_acc >= 0.52 and val_acc >= 0.51 and test_brier < 0.25
    canonical = json.dumps(artifact, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {
        "status": "ACTIVE" if active else "REJECTED",
        "source": source,
        "horizon": horizon,
        "training_rows": int(train_end),
        "validation_samples": int(len(val_prob)),
        "test_samples": int(len(test_prob)),
        "validation_accuracy": round(val_acc, 6),
        "test_accuracy": round(test_acc, 6),
        "test_brier": round(test_brier, 6),
        "artifact": artifact,
        "artifact_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }


def predict(artifact: dict[str, Any], features: dict[str, float]):
    if artifact.get("format") != "vektor-logistic-v1" or artifact.get("symbol") != "EUR/USD":
        raise ValueError("Unsupported model artifact")
    if artifact.get("feature_names") != FEATURE_NAMES:
        raise ValueError("Model feature schema mismatch")
    values = np.asarray([features[k] for k in FEATURE_NAMES], dtype=float)
    mean = np.asarray(artifact["mean"], dtype=float)
    scale = np.asarray(artifact["scale"], dtype=float)
    coef = np.asarray(artifact["coefficients"], dtype=float)
    if any(a.shape != (4,) for a in (values, mean, scale, coef)) or not np.isfinite(values).all() or not np.isfinite(mean).all() or not np.isfinite(scale).all() or not np.isfinite(coef).all() or np.any(scale <= 0):
        raise ValueError("Invalid model parameters or features")
    z = float(np.dot((values - mean) / scale, coef) + float(artifact["intercept"]))
    probability = 1.0 / (1.0 + float(np.exp(-np.clip(z, -40, 40))))
    threshold = float(artifact.get("decision_threshold", 0.55))
    if probability >= threshold:
        direction = "UP"
    elif probability <= 1.0 - threshold:
        direction = "DOWN"
    else:
        direction = "NO SIGNAL"
    return direction, probability

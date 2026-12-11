import numpy as np
import pandas as pd

from backend.model_runtime import _dataset, _feature_frame, predict, train_horizon


def make_rows(n=6000):
    rng = np.random.default_rng(42)
    close = 1.08 + np.cumsum(rng.normal(0, 0.00008, n))
    start = pd.Timestamp("2026-01-01T00:00:00Z")
    rows = []
    for i, price in enumerate(close):
        stamp = start + pd.Timedelta(minutes=i)
        rows.append({
            "candle_time": stamp.isoformat(),
            "open": float(price - 0.00001),
            "high": float(price + 0.00004),
            "low": float(price - 0.00004),
            "close": float(price),
            "source": "TwelveData",
        })
    return rows


def test_dataset_skips_missing_minutes():
    rows = make_rows(100)
    rows.pop(50)
    frame = _feature_frame(rows)
    x, y, idx = _dataset(frame, 3)
    assert len(x) == len(y) == len(idx)
    assert all(frame.iloc[i + 3]["minute_ms"] - frame.iloc[i]["minute_ms"] == 180000 for i in idx)


def test_train_returns_safe_json_artifact_or_quality_rejection():
    result = train_horizon(make_rows(), 3, min_training_rows=1000)
    assert result["status"] in {"ACTIVE", "REJECTED", "INSUFFICIENT_SPLITS", "ONE_CLASS_PARTITION"}
    if result["status"] in {"ACTIVE", "REJECTED"}:
        artifact = result["artifact"]
        assert artifact["format"] == "vektor-logistic-v1"
        assert len(artifact["coefficients"]) == 4
        direction, probability = predict(artifact, {
            "rsi": 0.5, "ema_spread": 0.0, "momentum_10": 0.0, "volatility_20": 0.1
        })
        assert direction in {"UP", "DOWN", "NO SIGNAL"}
        assert 0.0 <= probability <= 1.0


def test_predict_rejects_wrong_symbol():
    artifact = {
        "format": "vektor-logistic-v1", "symbol": "GBP/USD",
        "feature_names": ["rsi", "ema_spread", "momentum_10", "volatility_20"]
    }
    try:
        predict(artifact, {"rsi": 0.5, "ema_spread": 0, "momentum_10": 0, "volatility_20": 0})
    except ValueError as exc:
        assert "Unsupported" in str(exc)
    else:
        raise AssertionError("non-EURUSD artifact must be rejected")

def test_training_artifact_preserves_siftingio_source():
    rows = make_rows()
    for row in rows:
        row["source"] = "SiftingIO tick mid"
    result = train_horizon(rows, 3, min_training_rows=1000, source="SiftingIO tick mid")
    assert result["source"] == "SiftingIO tick mid"
    if result["status"] in {"ACTIVE", "REJECTED"}:
        assert result["artifact"]["source"] == "SiftingIO tick mid"


def test_training_rejects_mixed_market_sources():
    rows = make_rows(100)
    rows[-1]["source"] = "SiftingIO tick mid"
    try:
        train_horizon(rows, 3, min_training_rows=20, source="TwelveData")
    except ValueError as exc:
        assert "exactly one matching market source" in str(exc)
    else:
        raise AssertionError("mixed-source training data must be rejected")


def test_one_minute_prediction_horizon_is_not_supported():
    try:
        train_horizon(make_rows(100), 1, min_training_rows=20)
    except ValueError as exc:
        assert "Unsupported prediction horizon" in str(exc)
    else:
        raise AssertionError("1-minute horizon must remain disabled")


def test_calibrated_artifact_has_baseline_and_coverage_metrics():
    result = train_horizon(make_rows(), 3, min_training_rows=1000)
    if result["status"] in {"ACTIVE", "REJECTED"}:
        assert "calibration" in result["artifact"]
        assert "baseline_majority_accuracy" in result
        assert "baseline_momentum_accuracy" in result
        assert "selective_coverage" in result
        assert "promotion_checks" in result

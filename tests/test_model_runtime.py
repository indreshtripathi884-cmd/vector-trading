import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

from backend.model_runtime import _dataset, _feature_frame, _reliability_bins, _walk_forward_evaluation, _serialize_forest, _forest_predict_proba, classify_settlement, predict, train_horizon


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
        assert artifact["format"] in {"vektor-logistic-v2", "vektor-randomforest-v1"}
        assert len(artifact["dataset_sha256"]) == 64
        assert artifact["feature_version"] == "eurusd-m1-feature-set-v7-logistic-randomforest-validation"
        assert artifact["training_period_start"] < artifact["training_period_end"]
        if artifact["format"] == "vektor-logistic-v2":
            assert len(artifact["coefficients"]) == len(artifact["feature_names"])
        else:
            assert artifact["model_type"] == "random_forest"
            assert len(artifact["forest_trees"]) > 0
        direction, probability = predict(artifact, {
            "rsi": 0.5, "ema_spread": 0.0, "momentum_10": 0.0, "volatility_20": 0.1,
            "return_1": 0.0, "return_5": 0.0, "return_15": 0.0,
            "candle_body": 0.0, "candle_range": 0.1, "upper_wick": 0.05,
            "lower_wick": 0.05, "hour_sin": 0.0, "hour_cos": 1.0,
            "return_30": 0.0, "volatility_30": 0.1, "weekday_sin": 0.0,
            "weekday_cos": 1.0, "rsi_curvature": 0.0, "ema_momentum": 0.0,
            "return_1x5": 0.0, "return_5x15": 0.0,
            "momentum_volatility": 0.0, "candle_body_range": 0.0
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


def test_training_accepts_siftingio_historical_mid_with_live_mid():
    rows = make_rows()
    for i, row in enumerate(rows):
        row["source"] = "SiftingIO tick mid" if i < len(rows) // 2 else "SiftingIO historical mid"
    result = train_horizon(rows, 3, min_training_rows=1000, source="SiftingIO tick mid")
    assert result["source"] == "SiftingIO tick mid"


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
        config = result["artifact"]["model_config"]
        if config["type"] == "logistic":
            assert config["C"] in {0.01, 0.1, 1.0}
            assert config["class_weight"] in {"balanced", None}
        else:
            assert config["type"] == "random_forest"
            assert config["n_estimators"] in {48, 64}
        assert "baseline_majority_accuracy" in result
        assert "baseline_momentum_accuracy" in result
        assert "selective_coverage" in result
        assert "promotion_checks" in result



def test_reliability_bins_cover_only_observed_probability_groups():
    y = np.array([0, 1, 1, 0, 1, 0])
    p = np.array([0.05, 0.15, 0.55, 0.65, 0.85, 0.95])
    bins = _reliability_bins(y, p, bins=5)
    assert sum(item["samples"] for item in bins) == len(y)
    assert all(0 <= item["mean_probability"] <= 1 for item in bins)


def test_walk_forward_evaluation_is_chronological_and_reports_folds():
    rng = np.random.default_rng(13)
    n = 8000
    x = rng.normal(size=(n, 4))
    momentum = rng.normal(size=n)
    y = (0.3 * x[:, 0] + 0.2 * momentum + rng.normal(size=n) > 0).astype(int)
    folds = _walk_forward_evaluation(x, y, momentum, 5)
    assert len(folds) >= 2
    assert all(fold["train_samples"] < n for fold in folds)
    assert all(fold["test_samples"] >= 500 for fold in folds)
    assert all("beats_best_baseline" in fold for fold in folds)


def test_training_output_exposes_walk_forward_and_reliability_report():
    result = train_horizon(make_rows(9000), 5, min_training_rows=1000)
    if result["status"] in {"ACTIVE", "REJECTED"}:
        assert "walk_forward_folds" in result
        assert "walk_forward_pass" in result
        assert "reliability_bins" in result
        assert "walk_forward_stability" in result["promotion_checks"]



def test_training_reports_feature_ablation_and_block_uncertainty():
    result = train_horizon(make_rows(9000), 5, min_training_rows=1000)
    if result["status"] in {"ACTIVE", "REJECTED"}:
        assert len(result["feature_ablation"]) == len(result["artifact"]["feature_names"])
        assert all("removed_feature" in item for item in result["feature_ablation"])
        assert "test_accuracy_95ci_day_block" in result



def test_feature_frame_contains_expanded_live_compatible_features():
    frame = _feature_frame(make_rows(100))
    expected = {
        "return_1", "return_5", "return_15", "candle_body", "candle_range",
        "upper_wick", "lower_wick", "hour_sin", "hour_cos"
    }
    assert expected.issubset(frame.columns)
    assert np.isfinite(frame.iloc[-1][list(expected)].to_numpy(dtype=float)).all()


def test_legacy_four_feature_artifacts_remain_readable():
    artifact = {
        "format": "vektor-logistic-v1", "symbol": "EUR/USD",
        "feature_names": ["rsi", "ema_spread", "momentum_10", "volatility_20"],
        "mean": [0, 0, 0, 0], "scale": [1, 1, 1, 1],
        "coefficients": [0, 0, 0, 0], "intercept": 0,
        "calibration": {"slope": 1, "intercept": 0},
        "decision_threshold": 0.55,
    }
    direction, probability = predict(artifact, {
        "rsi": 0.5, "ema_spread": 0, "momentum_10": 0, "volatility_20": 0
    })
    assert direction == "NO SIGNAL"
    assert probability == 0.5


def test_v4_interaction_features_are_finite_after_warmup():
    rows = make_rows(240)
    frame = _feature_frame(rows)
    latest = frame.iloc[-1]
    for name in ("return_30", "volatility_30", "weekday_sin", "weekday_cos",
                 "rsi_curvature", "ema_momentum", "return_1x5", "return_5x15",
                 "momentum_volatility", "candle_body_range"):
        assert np.isfinite(latest[name])


def test_features_reset_after_market_session_gap():
    rows = make_rows(180)
    for row in rows[90:]:
        stamp = pd.Timestamp(row["candle_time"]) + pd.Timedelta(days=2)
        row["candle_time"] = stamp.isoformat()
    frame = _feature_frame(rows)
    after_gap = frame.iloc[90]
    assert np.isnan(after_gap["return_15"])
    assert np.isnan(after_gap["volatility_20"])
    assert np.isfinite(frame.iloc[115]["return_15"])


def test_settlement_classifier_correct_wrong_draw_and_no_signal():
    assert classify_settlement("UP", 1.08, 1.081) == ("CORRECT", None)
    assert classify_settlement("UP", 1.08, 1.079) == ("INCORRECT", None)
    assert classify_settlement("DOWN", 1.08, 1.08) == ("DRAW", None)
    assert classify_settlement("NO SIGNAL", 1.08, 1.081) == ("NO SIGNAL", None)


def test_settlement_classifier_rejects_invalid_quotes():
    outcome, reason = classify_settlement("UP", 0, 1.08)
    assert outcome == "INVALID DATA"
    assert reason



def test_random_forest_json_serialization_matches_sklearn():
    rng = np.random.default_rng(91)
    x = rng.normal(size=(1200, 5))
    y = ((x[:, 0] * 0.8 - x[:, 1] * 0.4 + rng.normal(size=1200) * 0.5) > 0).astype(int)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(x)
    model = RandomForestClassifier(
        n_estimators=12, max_depth=4, min_samples_leaf=15,
        max_features=0.8, random_state=17, n_jobs=-1
    )
    model.fit(scaled, y)
    serialized = _serialize_forest(model)
    actual = model.predict_proba(scaled[:100])[:, 1]
    restored = _forest_predict_proba(serialized, scaled[:100])
    assert np.allclose(actual, restored, rtol=1e-7, atol=1e-9)

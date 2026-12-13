"""Safe JSON-only EUR/USD model training and inference runtime.

Artifacts are source-pure, chronologically evaluated and probability-calibrated.
No pickle/joblib artifacts are loaded in production. Prediction only; no orders.
"""
from __future__ import annotations
import hashlib
import json
import os
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss

FEATURE_NAMES = ["rsi", "ema_spread", "momentum_10", "volatility_20", "return_1", "return_5", "return_15", "candle_body", "candle_range", "upper_wick", "lower_wick", "hour_sin", "hour_cos", "return_30", "volatility_30", "weekday_sin", "weekday_cos", "rsi_curvature", "ema_momentum", "return_1x5", "return_5x15", "momentum_volatility", "candle_body_range"]
LEGACY_FEATURE_NAMES = ["rsi", "ema_spread", "momentum_10", "volatility_20"]
HORIZONS = (3, 5, 15, 30)
FEATURE_VERSION = "eurusd-m1-feature-set-v7-logistic-randomforest-validation"


def _feature_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Build indicators independently inside contiguous M1 sessions.

    A market closure or missing minute resets rolling/EMA state. This prevents
    Friday indicators from leaking into Sunday/Monday features.
    """
    frame = pd.DataFrame(rows).copy()
    if frame.empty:
        return frame
    frame["candle_time"] = pd.to_datetime(frame["candle_time"], utc=True)
    frame = frame.sort_values("candle_time").drop_duplicates("candle_time").reset_index(drop=True)
    for col in ("open", "high", "low", "close"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame["minute_ms"] = (frame["candle_time"].astype("int64") // 1_000_000).astype("int64")
    frame["session_id"] = frame["minute_ms"].diff().ne(60_000).cumsum()

    for _, indexes in frame.groupby("session_id", sort=False).groups.items():
        idx = list(indexes)
        part = frame.loc[idx]
        close = part["close"]
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
        frame.loc[idx, "rsi"] = (100 - 100 / (1 + gain / (loss + 1e-12))) / 100.0
        ema9 = close.ewm(span=9, adjust=False).mean()
        ema21 = close.ewm(span=21, adjust=False).mean()
        frame.loc[idx, "ema_spread"] = (ema9 / ema21 - 1.0) * 1000.0
        frame.loc[idx, "momentum_10"] = close.pct_change(10) * 1000.0
        frame.loc[idx, "volatility_20"] = close.pct_change().rolling(20).std() * 1000.0
        frame.loc[idx, "return_1"] = close.pct_change(1) * 1000.0
        frame.loc[idx, "return_5"] = close.pct_change(5) * 1000.0
        frame.loc[idx, "return_15"] = close.pct_change(15) * 1000.0
        frame.loc[idx, "return_30"] = close.pct_change(30) * 1000.0
        frame.loc[idx, "volatility_30"] = close.pct_change().rolling(30).std() * 1000.0
        frame.loc[idx, "candle_body"] = (part["close"] - part["open"]) / close * 1000.0
        frame.loc[idx, "candle_range"] = (part["high"] - part["low"]) / close * 1000.0
        frame.loc[idx, "upper_wick"] = (part["high"] - part[["open", "close"]].max(axis=1)) / close * 1000.0
        frame.loc[idx, "lower_wick"] = (part[["open", "close"]].min(axis=1) - part["low"]) / close * 1000.0

    utc_hour = frame["candle_time"].dt.hour + frame["candle_time"].dt.minute / 60.0
    frame["hour_sin"] = np.sin(2 * np.pi * utc_hour / 24.0)
    frame["hour_cos"] = np.cos(2 * np.pi * utc_hour / 24.0)
    weekday = frame["candle_time"].dt.dayofweek
    frame["weekday_sin"] = np.sin(2 * np.pi * weekday / 7.0)
    frame["weekday_cos"] = np.cos(2 * np.pi * weekday / 7.0)
    frame["rsi_curvature"] = (frame["rsi"] - 0.5) ** 2
    frame["ema_momentum"] = frame["ema_spread"] * frame["momentum_10"]
    frame["return_1x5"] = frame["return_1"] * frame["return_5"]
    frame["return_5x15"] = frame["return_5"] * frame["return_15"]
    frame["momentum_volatility"] = frame["momentum_10"] * frame["volatility_20"]
    frame["candle_body_range"] = frame["candle_body"] * frame["candle_range"]
    return frame

def _dataset(frame: pd.DataFrame, horizon: int):
    x, y, indices = [], [], []
    if len(frame) <= 30 + horizon:
        return np.empty((0, len(FEATURE_NAMES))), np.empty(0, dtype=int), np.empty(0, dtype=int)
    times = frame["minute_ms"].to_numpy()
    closes = frame["close"].to_numpy(dtype=float)
    features = frame[FEATURE_NAMES].to_numpy(dtype=float)
    for i in range(21, len(frame) - horizon):
        # Require a contiguous feature window and an exactly observed expiry bar.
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


def classify_settlement(direction: str, entry_price: float, actual_price: float) -> tuple[str, str | None]:
    """Classify an objectively observed expiry quote without guessing."""
    if direction == "NO SIGNAL":
        return "NO SIGNAL", None
    if direction not in ("UP", "DOWN"):
        return "INVALID DATA", "Unsupported prediction direction"
    if not np.isfinite([entry_price, actual_price]).all() or entry_price <= 0 or actual_price <= 0:
        return "INVALID DATA", "Invalid entry or settlement quote"
    if actual_price == entry_price:
        return "DRAW", None
    actual_direction = "UP" if actual_price > entry_price else "DOWN"
    return ("CORRECT" if actual_direction == direction else "INCORRECT"), None


def _logit(probabilities: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(probabilities, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def _calibrate(validation_prob: np.ndarray, validation_y: np.ndarray) -> dict[str, float]:
    """Fit a one-dimensional Platt calibrator on validation data only."""
    if len(np.unique(validation_y)) < 2:
        return {"slope": 1.0, "intercept": 0.0}
    calibrator = LogisticRegression(C=1e3, solver="lbfgs", max_iter=1000)
    calibrator.fit(_logit(validation_prob), validation_y)
    return {
        "slope": float(calibrator.coef_[0][0]),
        "intercept": float(calibrator.intercept_[0]),
    }


def _apply_calibration(probabilities: np.ndarray, calibration: dict[str, float]) -> np.ndarray:
    z = calibration["slope"] * _logit(probabilities).ravel() + calibration["intercept"]
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40, 40)))


def _select_model(x_train: np.ndarray, y_train: np.ndarray,
                  x_validation: np.ndarray, y_validation: np.ndarray):
    """Select linear or shallow-tree model on chronological validation only."""
    candidates = (
        {"type": "logistic", "C": 0.01, "class_weight": "balanced"},
        {"type": "logistic", "C": 0.1, "class_weight": "balanced"},
        {"type": "logistic", "C": 1.0, "class_weight": "balanced"},
        {"type": "logistic", "C": 0.1, "class_weight": None},
        {"type": "random_forest", "n_estimators": 48, "max_depth": 4,
         "min_samples_leaf": 150, "max_features": 0.8},
        {"type": "random_forest", "n_estimators": 64, "max_depth": 5,
         "min_samples_leaf": 250, "max_features": 0.8},
    )
    best = None
    scaler = StandardScaler()
    scaled_train = scaler.fit_transform(x_train)
    scaled_validation = scaler.transform(x_validation)
    for config in candidates:
        if config["type"] == "logistic":
            model = LogisticRegression(
                C=config["C"], max_iter=2000,
                class_weight=config["class_weight"], random_state=17
            )
        else:
            model = RandomForestClassifier(
                n_estimators=config["n_estimators"],
                max_depth=config["max_depth"],
                min_samples_leaf=config["min_samples_leaf"],
                max_features=config["max_features"],
                class_weight=None, n_jobs=-1, random_state=17
            )
        model.fit(scaled_train, y_train)
        validation_raw = model.predict_proba(scaled_validation)[:, 1]
        score = float(brier_score_loss(y_validation, validation_raw))
        if best is None or score < best["score"] - 1e-9:
            best = {
                "score": score, "scaler": scaler, "model": model,
                "validation_raw": validation_raw, "config": dict(config)
            }
    return best["scaler"], best["model"], best["validation_raw"], best["config"]


def _serialize_forest(model: RandomForestClassifier) -> list[dict[str, Any]]:
    """Export a forest as safe JSON arrays; never pickle executable objects."""
    output = []
    for estimator in model.estimators_:
        tree = estimator.tree_
        values = tree.value[:, 0, :]
        output.append({
            "children_left": tree.children_left.astype(int).tolist(),
            "children_right": tree.children_right.astype(int).tolist(),
            "feature": tree.feature.astype(int).tolist(),
            "threshold": tree.threshold.astype(float).tolist(),
            "values": values.astype(float).tolist(),
        })
    return output


def _forest_predict_proba(forest: list[dict[str, Any]], x: np.ndarray) -> np.ndarray:
    """Vectorized inference matching sklearn RandomForestClassifier.predict_proba."""
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        x = x.reshape(1, -1)
    if x.ndim != 2 or not np.isfinite(x).all() or not forest:
        raise ValueError("Invalid forest input")
    totals = np.zeros(x.shape[0], dtype=float)
    for tree in forest:
        left = np.asarray(tree["children_left"], dtype=int)
        right = np.asarray(tree["children_right"], dtype=int)
        feature = np.asarray(tree["feature"], dtype=int)
        threshold = np.asarray(tree["threshold"], dtype=float)
        values = np.asarray(tree["values"], dtype=float)
        node = np.zeros(x.shape[0], dtype=int)
        active = np.ones(x.shape[0], dtype=bool)
        while active.any():
            indices = np.flatnonzero(active)
            current = node[indices]
            leaf = left[current] == right[current]
            if leaf.any():
                active[indices[leaf]] = False
            branch_indices = indices[~leaf]
            if branch_indices.size:
                branch_nodes = current[~leaf]
                branch_features = feature[branch_nodes]
                go_left = x[branch_indices, branch_features] <= threshold[branch_nodes]
                node[branch_indices] = np.where(
                    go_left, left[branch_nodes], right[branch_nodes]
                )
        leaf_values = values[node]
        denominator = leaf_values.sum(axis=1)
        totals += np.divide(
            leaf_values[:, 1], denominator,
            out=np.zeros_like(denominator, dtype=float), where=denominator > 0
        )
    return totals / float(len(forest))

def _walk_forward_evaluation(x: np.ndarray, y: np.ndarray, momentum: np.ndarray, horizon: int) -> list[dict[str, Any]]:
    """Expanding-window folds; model selection/calibration use only each fold's past."""
    folds = []
    n = len(y)
    for train_fraction in (0.35, 0.45, 0.55):
        train_end = int(n * train_fraction)
        val_start = train_end + horizon + 20
        val_end = int(n * (train_fraction + 0.15))
        test_start = val_end + horizon + 20
        test_end = int(n * (train_fraction + 0.30))
        if min(train_end, val_end - val_start, test_end - test_start) < 300:
            continue
        y_train, y_val, y_test = y[:train_end], y[val_start:val_end], y[test_start:test_end]
        if len(np.unique(y_train)) < 2 or len(np.unique(y_val)) < 2 or len(np.unique(y_test)) < 2:
            continue
        scaler, model, val_raw, model_config = _select_model(
            x[:train_end], y_train, x[val_start:val_end], y_val
        )
        calibration = _calibrate(val_raw, y_val)
        test_raw = model.predict_proba(scaler.transform(x[test_start:test_end]))[:, 1]
        probabilities = _apply_calibration(test_raw, calibration)
        majority_prob = float(np.mean(y_train))
        majority_pred = np.full(len(y_test), int(majority_prob >= 0.5), dtype=int)
        momentum_pred = (momentum[test_start:test_end] > 0).astype(int)
        model_accuracy = float(accuracy_score(y_test, probabilities >= 0.5))
        majority_accuracy = float(accuracy_score(y_test, majority_pred))
        momentum_accuracy = float(accuracy_score(y_test, momentum_pred))
        model_brier = float(brier_score_loss(y_test, probabilities))
        majority_brier = float(brier_score_loss(y_test, np.full(len(y_test), majority_prob)))
        folds.append({
            "train_samples": int(train_end), "validation_samples": int(len(y_val)),
            "test_samples": int(len(y_test)), "accuracy": model_accuracy,
            "brier": model_brier, "majority_accuracy": majority_accuracy,
            "momentum_accuracy": momentum_accuracy, "majority_brier": majority_brier,
            "model_config": model_config,
            "beats_best_baseline": model_accuracy >= max(majority_accuracy, momentum_accuracy) + 0.01,
            "beats_majority_brier": model_brier < majority_brier,
        })
    return folds

def _reliability_bins(y_true: np.ndarray, probabilities: np.ndarray, bins: int = 10) -> list[dict[str, float]]:
    edges = np.linspace(0.0, 1.0, bins + 1)
    output = []
    for index in range(bins):
        mask = ((probabilities >= edges[index]) &
                (probabilities < edges[index + 1] if index < bins - 1 else probabilities <= edges[index + 1]))
        if mask.any():
            output.append({
                "lower": float(edges[index]), "upper": float(edges[index + 1]),
                "samples": int(mask.sum()), "mean_probability": float(probabilities[mask].mean()),
                "observed_up_rate": float(y_true[mask].mean()),
            })
    return output


def _feature_ablation(x: np.ndarray, y: np.ndarray, names: list[str],
                      train_end: int, val_start: int, val_end: int,
                      test_start: int) -> list[dict[str, float]]:
    """Measure each feature's marginal value on the same chronological holdout."""
    reports = []
    for drop_index, name in enumerate(names):
        keep = [i for i in range(x.shape[1]) if i != drop_index]
        scaler = StandardScaler()
        train_x = scaler.fit_transform(x[:train_end, keep])
        model = LogisticRegression(C=0.1, max_iter=2000, class_weight="balanced", random_state=17)
        model.fit(train_x, y[:train_end])
        val_raw = model.predict_proba(scaler.transform(x[val_start:val_end, keep]))[:, 1]
        calibration = _calibrate(val_raw, y[val_start:val_end])
        test_raw = model.predict_proba(scaler.transform(x[test_start:, keep]))[:, 1]
        test_prob = _apply_calibration(test_raw, calibration)
        reports.append({
            "removed_feature": name,
            "test_accuracy": float(accuracy_score(y[test_start:], test_prob >= 0.5)),
            "test_brier": float(brier_score_loss(y[test_start:], test_prob)),
        })
    return reports


def _day_block_accuracy_interval(y_true: np.ndarray, predictions: np.ndarray,
                                 days: np.ndarray, seed: int = 29,
                                 iterations: int = 500) -> dict[str, float] | None:
    """Bootstrap whole UTC-day blocks to avoid pretending minute rows are independent."""
    unique_days = np.unique(days)
    if len(unique_days) < 2:
        return None
    rng = np.random.default_rng(seed)
    scores = []
    grouped = {day: np.flatnonzero(days == day) for day in unique_days}
    for _ in range(iterations):
        sampled_days = rng.choice(unique_days, size=len(unique_days), replace=True)
        indices = np.concatenate([grouped[day] for day in sampled_days])
        if len(indices):
            scores.append(float(np.mean(y_true[indices] == predictions[indices])))
    if not scores:
        return None
    return {
        "lower_95": float(np.quantile(scores, 0.025)),
        "upper_95": float(np.quantile(scores, 0.975)),
        "day_blocks": int(len(unique_days)),
        "bootstrap_iterations": int(iterations),
    }


def train_horizon(rows: list[dict[str, Any]], horizon: int, min_training_rows: int = 2500, source: str = "TwelveData", symbol: str = "EUR/USD"):
    if horizon not in HORIZONS:
        raise ValueError("Unsupported prediction horizon")
    if source not in ("TwelveData", "SiftingIO tick mid"):
        raise ValueError("Unsupported model training source")
    observed_sources = {str(row["source"]) for row in rows if row.get("source") is not None}
    # SiftingIO historical OHLC and its live websocket are separate ingestion
    # paths but both represent SiftingIO's aggregated EURUSD mid-price series.
    # Permit only this exact provider-family pair; never mix TwelveData or
    # Dukascopy observations into the SiftingIO training set.
    allowed_sources = (
        {"SiftingIO tick mid", "SiftingIO historical mid"}
        if source == "SiftingIO tick mid" else {source}
    )
    if observed_sources and not observed_sources.issubset(allowed_sources):
        raise ValueError("Training data must contain exactly one matching market source from the selected provider family")

    frame = _feature_frame(rows)
    x, y, _ = _dataset(frame, horizon)
    if len(y) < min_training_rows:
        return {"status": "INSUFFICIENT_DATA", "horizon": horizon, "samples": int(len(y)),
                "required_samples": int(min_training_rows)}

    # Strict chronological train/validation/test. Horizon embargo prevents
    # labels crossing partition boundaries. Scaler/model fit only on train.
    n = len(y)
    train_end = int(n * 0.65)
    val_start = train_end + horizon + 20
    val_end = int(n * 0.80)
    test_start = val_end + horizon + 20
    if min(train_end, val_end - val_start, n - test_start) < 300:
        return {"status": "INSUFFICIENT_SPLITS", "horizon": horizon, "samples": int(n)}
    y_train, y_val, y_test = y[:train_end], y[val_start:val_end], y[test_start:]
    if len(np.unique(y_train)) < 2 or len(np.unique(y_val)) < 2:
        return {"status": "ONE_CLASS_PARTITION", "horizon": horizon, "samples": int(n)}

    scaler, model, val_raw, model_config = _select_model(
        x[:train_end], y_train, x[val_start:val_end], y_val
    )
    test_raw = model.predict_proba(scaler.transform(x[test_start:]))[:, 1]
    calibration = _calibrate(val_raw, y_val)
    val_prob = _apply_calibration(val_raw, calibration)
    test_prob = _apply_calibration(test_raw, calibration)

    # Compare against predeclared simple baselines on the exact same test rows.
    majority_class = int(np.mean(y_train) >= 0.5)
    majority_prob = float(np.mean(y_train))
    majority_pred = np.full(len(y_test), majority_class, dtype=int)
    majority_brier = float(brier_score_loss(y_test, np.full(len(y_test), majority_prob)))
    model_acc = float(accuracy_score(y_test, test_prob >= 0.5))
    val_acc = float(accuracy_score(y_val, val_prob >= 0.5))
    test_brier = float(brier_score_loss(y_test, test_prob))
    test_log_loss = float(log_loss(y_test, np.clip(test_prob, 1e-6, 1 - 1e-6), labels=[0, 1]))
    majority_acc = float(accuracy_score(y_test, majority_pred))

    # Momentum comparator and walk-forward folds use only features available at issue time.
    test_indices = np.arange(test_start, n)
    _, _, dataset_indices = _dataset(frame, horizon)
    momentum_values = frame["momentum_10"].to_numpy(dtype=float)[dataset_indices]
    momentum_test = momentum_values[test_indices]
    momentum_pred = (momentum_test > 0).astype(int)
    momentum_acc = float(accuracy_score(y_test, momentum_pred))
    walk_forward = _walk_forward_evaluation(x, y, momentum_values, horizon)
    stable_folds = sum(bool(fold["beats_best_baseline"] and fold["beats_majority_brier"]) for fold in walk_forward)
    walk_forward_pass = len(walk_forward) >= 2 and stable_folds >= max(2, int(np.ceil(len(walk_forward) * 2 / 3)))
    reliability = _reliability_bins(y_test, test_prob)
    ablation = _feature_ablation(x, y, FEATURE_NAMES, train_end, val_start, val_end, test_start)
    _, _, dataset_indices = _dataset(frame, horizon)
    test_days = frame["candle_time"].dt.strftime("%Y-%m-%d").to_numpy()[dataset_indices[test_start:]]
    accuracy_interval = _day_block_accuracy_interval(y_test, (test_prob >= 0.5).astype(int), test_days)

    coverage = float(np.mean((test_prob >= 0.55) | (test_prob <= 0.45)))
    selected = (test_prob >= 0.55) | (test_prob <= 0.45)
    selective_accuracy = float(accuracy_score(y_test[selected], (test_prob[selected] >= 0.55).astype(int))) if selected.any() else None

    dataset_canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False)
    dataset_sha256 = hashlib.sha256(dataset_canonical.encode("utf-8")).hexdigest()
    model_type = model_config.get("type", "logistic")
    if model_type == "random_forest":
        forest_trees = _serialize_forest(model)
        serialized_test_raw = _forest_predict_proba(forest_trees, scaler.transform(x[test_start:]))
        if not np.allclose(serialized_test_raw, test_raw, rtol=1e-7, atol=1e-9):
            raise ValueError("Random forest JSON artifact does not reproduce training probabilities")
        artifact_format = "vektor-randomforest-v1"
        coefficients = []
        intercept = 0.0
    else:
        forest_trees = None
        artifact_format = "vektor-logistic-v2"
        coefficients = model.coef_[0].astype(float).tolist()
        intercept = float(model.intercept_[0])
    artifact = {
        "format": artifact_format,
        "model_type": model_type,
        "symbol": symbol,
        "source": source,
        "timeframe": "M1",
        "duration_minutes": horizon,
        "feature_version": FEATURE_VERSION,
        "feature_names": FEATURE_NAMES,
        "model_config": model_config,
        "dataset_sha256": dataset_sha256,
        "training_period_start": frame["candle_time"].iloc[0].isoformat(),
        "training_period_end": frame["candle_time"].iloc[-1].isoformat(),
        "code_revision": os.getenv("GIT_COMMIT_SHA", "unknown"),
        "mean": scaler.mean_.astype(float).tolist(),
        "scale": scaler.scale_.astype(float).tolist(),
        "coefficients": coefficients,
        "intercept": intercept,
        "forest_trees": forest_trees,
        "calibration": calibration,
        "decision_threshold": 0.55,
        "validation_accuracy": val_acc,
        "trained_at": pd.Timestamp.now(tz="UTC").isoformat(),
        "walk_forward_folds": walk_forward,
        "feature_ablation": ablation,
    }

    # Promotion gate: must beat both naive baselines on untouched test data,
    # improve probabilistic score over the training-prior baseline, and have
    # adequate coverage. This intentionally favours abstention over false claims.
    baseline_accuracy = max(majority_acc, momentum_acc)
    active = (
        len(test_prob) >= 500
        and model_acc >= baseline_accuracy + 0.01
        and test_brier < majority_brier
        and coverage >= 0.10
        and val_acc >= 0.50
        and walk_forward_pass
    )
    canonical = json.dumps(artifact, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {
        "status": "ACTIVE" if active else "REJECTED",
        "source": source,
        "horizon": horizon,
        "training_rows": int(train_end),
        "validation_samples": int(len(val_prob)),
        "test_samples": int(len(test_prob)),
        "validation_accuracy": round(val_acc, 6),
        "test_accuracy": round(model_acc, 6),
        "test_brier": round(test_brier, 6),
        "test_log_loss": round(test_log_loss, 6),
        "baseline_majority_accuracy": round(majority_acc, 6),
        "baseline_momentum_accuracy": round(momentum_acc, 6),
        "baseline_majority_brier": round(majority_brier, 6),
        "walk_forward_folds": walk_forward,
        "walk_forward_pass": walk_forward_pass,
        "feature_ablation": ablation,
        "test_accuracy_95ci_day_block": accuracy_interval,
        "walk_forward_passing_folds": stable_folds,
        "reliability_bins": reliability,
        "selective_coverage": round(coverage, 6),
        "selective_accuracy": None if selective_accuracy is None else round(selective_accuracy, 6),
        "promotion_checks": {
            "beats_best_baseline_by_1pp": model_acc >= baseline_accuracy + 0.01,
            "beats_majority_brier": test_brier < majority_brier,
            "minimum_coverage": coverage >= 0.10,
            "minimum_test_samples": len(test_prob) >= 500,
            "walk_forward_stability": walk_forward_pass,
        },
        "artifact": artifact,
        "artifact_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }


def predict(artifact: dict[str, Any], features: dict[str, float]):
    artifact_format = artifact.get("format")
    if artifact_format not in ("vektor-logistic-v1", "vektor-logistic-v2", "vektor-randomforest-v1") or artifact.get("symbol") not in ("EUR/USD", "GBP/USD", "USD/JPY"):
        raise ValueError("Unsupported model artifact")
    feature_names = artifact.get("feature_names")
    if feature_names not in (FEATURE_NAMES, LEGACY_FEATURE_NAMES):
        raise ValueError("Model feature schema mismatch")
    values = np.asarray([features[k] for k in feature_names], dtype=float)
    mean = np.asarray(artifact["mean"], dtype=float)
    scale = np.asarray(artifact["scale"], dtype=float)
    if any(a.shape != (len(feature_names),) for a in (values, mean, scale)) or not np.isfinite(values).all() or not np.isfinite(mean).all() or not np.isfinite(scale).all() or np.any(scale <= 0):
        raise ValueError("Invalid model parameters or features")
    scaled = ((values - mean) / scale).reshape(1, -1)
    if artifact_format == "vektor-randomforest-v1":
        raw_probability = float(_forest_predict_proba(artifact.get("forest_trees") or [], scaled)[0])
    else:
        coef = np.asarray(artifact["coefficients"], dtype=float)
        if coef.shape != (len(feature_names),) or not np.isfinite(coef).all():
            raise ValueError("Invalid logistic model coefficients")
        z = float(np.dot(scaled[0], coef) + float(artifact["intercept"]))
        raw_probability = 1.0 / (1.0 + float(np.exp(-np.clip(z, -40, 40))))
    calibration = artifact.get("calibration", {"slope": 1.0, "intercept": 0.0})
    calibrated_z = calibration["slope"] * float(_logit(np.asarray([raw_probability]))[0, 0]) + calibration["intercept"]
    probability = 1.0 / (1.0 + float(np.exp(-np.clip(calibrated_z, -40, 40))))
    threshold = float(artifact.get("decision_threshold", 0.55))
    if probability >= threshold:
        direction = "UP"
    elif probability <= 1.0 - threshold:
        direction = "DOWN"
    else:
        direction = "NO SIGNAL"
    return direction, probability

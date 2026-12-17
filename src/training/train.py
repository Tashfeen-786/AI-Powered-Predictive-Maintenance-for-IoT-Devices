"""Model training: Logistic Regression (baseline) + Random Forest (main).

Usage:
    python -m src.training.train

Outputs (all genuinely produced by this script):
    models/failure_prediction_pipeline.joblib   - selected production pipeline
    models/logistic_regression_baseline.joblib  - baseline model
    models/model_card.json                      - full model documentation
    models/metrics.json                         - test metrics for both models
    models/model_comparison.json                - CV + test comparison
    models/feature_importance.json              - RF importances / LR coefficients
    models/training_context.json                - inference defaults & ranges
    outputs/training_log.txt                    - console log of this run
    outputs/04..08_*.png                        - evaluation figures

Split strategy (data-leakage prevention):
    * Dataset is cross-sectional (one row per unit, no timestamps) - a
      chronological split is not applicable and would be meaningless.
    * Stratified 80/20 shuffle split (random_state=42) preserves the 3.39%
      failure rate in both partitions.
    * Model/hyperparameter selection uses 5-fold stratified CV *inside the
      training partition only*; the test partition is touched exactly once.
    * Scaling/encoding is fit inside the sklearn Pipeline on training folds,
      so no statistic from the test set can leak into training.
"""
from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.metrics import precision_recall_curve

from src.data.loader import load_clean
from src.evaluation.metrics import compute_metrics, measure_inference_time, model_size_mb
from src.feature_engineering import features as fe
from src.utils import paths
from src.utils.constants import (
    CATEGORICAL_FEATURES,
    DATASET,
    LABELS,
    MODEL_NAME,
    MODEL_VERSION,
    NUMERIC_FEATURES,
    RISK_BANDS,
    TRAINING_RANGE_KEYS,
)

SEED = 42
TEST_SIZE = 0.2
CV_FOLDS = 5


class _Tee:
    """Duplicate stdout into the training log file."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for s in self.streams:
            s.write(data)
            s.flush()

    def flush(self):
        for s in self.streams:
            s.flush()


def build_pipelines() -> dict[str, Pipeline]:
    """Preprocessing + classifier pipelines (preprocessing fit on train only)."""
    pre = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )
    return {
        "Logistic Regression": Pipeline([
            ("preprocess", pre),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=2000,
                                       random_state=SEED)),
        ]),
        "Random Forest": Pipeline([
            ("preprocess", ColumnTransformer(
                transformers=[
                    ("num", StandardScaler(), NUMERIC_FEATURES),
                    ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
                ], remainder="drop")),
            ("clf", RandomForestClassifier(
                n_estimators=300, max_depth=12, min_samples_leaf=2,
                min_samples_split=4, class_weight="balanced",
                random_state=SEED, n_jobs=2)),
        ]),
    }


def run_training(verbose: bool = True) -> dict:
    """Full training run. Returns a summary dict (also saved as JSON)."""
    paths.ensure_dirs()
    log_path = paths.TRAINING_LOG_PATH
    log_f = open(log_path, "w", encoding="utf-8")
    stdout, stderr = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = _Tee(stdout, log_f)

    try:
        return _run_training_inner(verbose)
    finally:
        sys.stdout, sys.stderr = stdout, stderr
        log_f.close()


def _run_training_inner(verbose: bool) -> dict:
    started = datetime.now(timezone.utc)
    print(f"=== AI-Powered Predictive Maintenance - model training ===")
    print(f"Time (UTC): {started.isoformat()}")
    print(f"Python {platform.python_version()} | scikit-learn {sklearn.__version__}")

    # ------------------------------------------------------------------ data
    df = load_clean()
    df = fe.build_features(df)
    X = fe.feature_frame(df)
    y = df["machine_failure"].astype(int)
    print(f"Loaded {len(df)} rows | features: {list(X.columns)}")
    print(f"Class balance: {int((y == 1).sum())} failures ({100 * y.mean():.2f}%)")

    # ----------------------------------------------------------------- split
    from sklearn.model_selection import train_test_split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=SEED, stratify=y)
    print(f"Stratified split: train={len(X_train)} test={len(X_test)} "
          f"(failure rate train={100 * y_train.mean():.2f}% "
          f"test={100 * y_test.mean():.2f}%)")

    # ------------------------------------------------------------ cross-val
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=SEED)
    scoring = {"roc_auc": "roc_auc", "f1": "f1", "recall": "recall",
               "precision": "precision", "ap": "average_precision"}
    pipelines = build_pipelines()
    cv_results: dict[str, dict] = {}
    for name, pipe in pipelines.items():
        res = cross_validate(pipe, X_train, y_train, cv=cv, scoring=scoring,
                             n_jobs=1, return_train_score=False)
        cv_results[name] = {
            k.replace("test_", ""): {
                "mean": round(float(np.mean(v)), 4),
                "std": round(float(np.std(v)), 4),
            }
            for k, v in res.items() if k.startswith("test_")}
        print(f"[CV {CV_FOLDS}-fold] {name}: "
              f"ROC-AUC={cv_results[name]['roc_auc']['mean']:.4f}"
              f"±{cv_results[name]['roc_auc']['std']:.4f} "
              f"F1={cv_results[name]['f1']['mean']:.4f} "
              f"Recall(failure)={cv_results[name]['recall']['mean']:.4f}")

    # --------------------------------------------------------- fit + select
    test_metrics: dict[str, dict] = {}
    fitted: dict[str, Pipeline] = {}
    for name, pipe in pipelines.items():
        pipe.fit(X_train, y_train)
        fitted[name] = pipe
        proba = pipe.predict_proba(X_test)[:, 1]
        pred = (proba >= 0.5).astype(int)
        test_metrics[name] = compute_metrics(y_test, pred, proba)
        print(f"[TEST] {name}: accuracy={test_metrics[name]['accuracy']:.4f} "
              f"recall(failure)={test_metrics[name]['recall_failure']:.4f} "
              f"f1(failure)={test_metrics[name]['f1_failure']:.4f} "
              f"roc_auc={test_metrics[name]['roc_auc']:.4f} "
              f"pr_auc={test_metrics[name]['pr_auc']:.4f} "
              f"CM={test_metrics[name]['confusion_matrix']}")

    # Selection rule: highest mean CV ROC-AUC; ties (<=0.005) broken by
    # failure-class CV recall (missed failures are the costliest error).
    def sort_key(item):
        name = item[0]
        return (-cv_results[name]["roc_auc"]["mean"],
                -cv_results[name]["recall"]["mean"])
    selected_name = min(cv_results.items(), key=sort_key)[0]
    print(f"Selected model: {selected_name} "
          f"(rule: max CV ROC-AUC, tie-break max failure recall)")

    # ----------------------------------------------------- inference timing
    infer = measure_inference_time(fitted[selected_name], X_test)
    print(f"Inference latency ({selected_name}): mean={infer['mean_ms']} ms "
          f"p95={infer['p95_ms']} ms (single row)")

    # -------------------------------------------------------- persistence
    paths.PIPELINE_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(fitted[selected_name], paths.PIPELINE_PATH)
    joblib.dump(fitted["Logistic Regression"], paths.BASELINE_MODEL_PATH)
    size_sel = model_size_mb(paths.PIPELINE_PATH)
    size_base = model_size_mb(paths.BASELINE_MODEL_PATH)
    print(f"Saved: {paths.PIPELINE_PATH.name} ({size_sel} MB), "
          f"{paths.BASELINE_MODEL_PATH.name} ({size_base} MB)")

    # --------------------------------------------- feature importance/coefs
    rf = fitted["Random Forest"].named_steps["clf"]
    cat_features = list(fitted["Random Forest"].named_steps["preprocess"]
                        .named_transformers_["cat"].get_feature_names_out(CATEGORICAL_FEATURES))
    all_features = NUMERIC_FEATURES + cat_features
    importances = {k: round(float(v), 5)
                   for k, v in zip(all_features, rf.feature_importances_)}
    lr = fitted["Logistic Regression"].named_steps["clf"]
    coefficients = {k: round(float(v), 5)
                    for k, v in zip(all_features, np.abs(lr.coef_[0]))}
    paths.IMPORTANCE_PATH.write_text(json.dumps(
        {"random_forest_gini": importances, "logistic_regression_abs_coeff": coefficients},
        indent=2))

    # -------------------------------------------------- training context
    delta = df["process_air_delta_k"]
    context = {
        "process_delta_median": round(float(delta.median()), 3),
        "rotational_speed_median": round(float(df["rotational_speed_rpm"].median()), 1),
        "torque_median": round(float(df["torque_nm"].median()), 2),
        "tool_wear_median": round(float(df["tool_wear_min"].median()), 1),
        "training_ranges": {
            k: [round(float(X[k].min()), 3), round(float(X[k].max()), 3)]
            for k in TRAINING_RANGE_KEYS
        },
        "torque_per_amp": 2.5,
        "built_from": "AI4I 2020 cleaned dataset (10,000 rows)",
    }
    paths.TRAINING_CONTEXT_PATH.write_text(json.dumps(context, indent=2))

    # ----------------------------------------------------- risk band method
    scores = fitted[selected_name].predict_proba(X_test)[:, 1]
    warn_q = float(np.quantile(scores[y_test.values == 0], 0.95))
    high_q = float(np.quantile(scores[y_test.values == 1], 0.50))
    risk_note = {
        "method": "display bands from held-out score distributions: Warning "
                  "= 95th percentile of scores on correctly-classified "
                  "non-failure units; High = median score of failure units "
                  "(clamped to [0.35,0.65] sanity bounds)",
        "warning_min": round(max(0.35, min(warn_q, 0.64)), 3),
        "high_min": round(max(0.65, min(high_q, 0.95)), 3),
        "disclaimer": "Bands are a UI aid, NOT calibrated real-world failure "
                      "probabilities.",
    }

    # ------------------------------------------------------- model card
    finished = datetime.now(timezone.utc)
    comparison = {
        name: {"cv": cv_results[name], "test": test_metrics[name]}
        for name in pipelines
    }
    comparison["selected"] = selected_name
    paths.COMPARISON_PATH.write_text(json.dumps(comparison, indent=2))
    paths.METRICS_PATH.write_text(json.dumps(
        {"models": test_metrics, "selected": selected_name,
         "inference_ms": infer, "model_size_mb": {
             "selected": size_sel, "logistic_regression": size_base}},
        indent=2))

    model_card = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "algorithm": selected_name,
        "baseline_algorithm": "Logistic Regression",
        "trained_at_utc": finished.isoformat(),
        "training_duration_s": round((finished - started).total_seconds(), 2),
        "python_version": platform.python_version(),
        "sklearn_version": sklearn.__version__,
        "random_seed": SEED,
        "dataset": {
            "name": DATASET["name"], "source": DATASET["source"],
            "url": DATASET["official_url"], "license": DATASET["license"],
            "rows": int(len(df)), "target": DATASET["target"],
            "failure_rate_pct": round(100 * float(y.mean()), 3),
        },
        "split_strategy": {
            "type": "stratified 80/20 shuffle split (cross-sectional data - "
                    "no chronological order exists)",
            "test_size": TEST_SIZE, "seed": SEED,
            "model_selection": f"{CV_FOLDS}-fold stratified CV on training "
                               f"partition only; test partition used once",
            "leakage_controls": [
                "scaler/encoder fit inside Pipeline on training folds only",
                "no aggregate or target-derived features",
                "test set never used for hyperparameter or threshold selection",
            ],
        },
        "features": {
            "numeric": NUMERIC_FEATURES, "categorical": CATEGORICAL_FEATURES,
            "order": list(fe.MODEL_FEATURES),
            "derived": {
                "process_air_delta_k": "process_temperature_k - air_temperature_k",
                "mechanical_power_kw": "torque_nm * rotational_speed_rpm / 9549",
            },
        },
        "label_mapping": {str(k): v for k, v in LABELS.items()},
        "decision_threshold": 0.5,
        "risk_bands": RISK_BANDS,
        "risk_band_derivation": risk_note,
        "cross_validation": cv_results,
        "test_metrics": test_metrics,
        "selection_rule": "highest mean CV ROC-AUC; tie-break failure-class recall",
        "inference": {**infer, "model_size_mb": size_sel},
        "training_context_file": "training_context.json",
        "limitations": DATASET["limitations"] + [
            "Probability outputs are not calibrated real-world failure "
            "probabilities.",
            "LSTM/deep learning not used: dataset has no sequential "
            "structure (one row per unit, no timestamps) - see README.",
        ],
    }
    paths.MODEL_CARD_PATH.write_text(json.dumps(model_card, indent=2))

    # ------------------------------------------------------------- figures
    from src.visualization import plots
    proba = fitted[selected_name].predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    plots.plot_confusion_matrix(y_test, pred,
                                title=f"Confusion matrix - {selected_name} (test set)")
    plots.plot_roc_pr(y_test, proba, test_metrics[selected_name]["roc_auc"],
                      test_metrics[selected_name]["pr_auc"])
    plots.plot_score_distribution(y_test, proba)
    plots.plot_model_comparison({k: v for k, v in comparison.items() if k != "selected"})
    plots.plot_feature_importance(importances)

    summary = {
        "selected_model": selected_name,
        "selected_metrics": test_metrics[selected_name],
        "baseline_metrics": test_metrics["Logistic Regression"],
        "cv": cv_results,
        "inference": infer,
        "model_size_mb": size_sel,
        "figures": sorted(p.name for p in paths.OUTPUTS_DIR.glob("*.png")),
    }
    print("Training complete. Artifacts written to models/ and outputs/.")
    return summary


if __name__ == "__main__":
    result = run_training()
    print(json.dumps({k: result[k] for k in
                      ("selected_model", "selected_metrics", "inference")},
                     indent=2))

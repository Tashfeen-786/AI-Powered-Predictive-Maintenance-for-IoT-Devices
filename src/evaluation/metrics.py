"""Evaluation metrics for failure-prediction models."""
from __future__ import annotations

import time
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def compute_metrics(y_true, y_pred, y_score) -> dict[str, Any]:
    """Full metric set for a binary failure classifier.

    Failure class (1) metrics are reported explicitly because missing a real
    failure (false negative) is the costliest error in predictive maintenance.
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    y_score = np.asarray(y_score)

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(v) for v in cm.ravel())

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_failure": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall_failure": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_failure": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "precision_normal": round(float(precision_score(y_true, y_pred, pos_label=0, zero_division=0)), 4),
        "recall_normal": round(float(recall_score(y_true, y_pred, pos_label=0, zero_division=0)), 4),
        "f1_normal": round(float(f1_score(y_true, y_pred, pos_label=0, zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro")), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_score)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_score)), 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "false_negative_rate": round(fn / max(fn + tp, 1), 4),
        "n_samples": int(len(y_true)),
        "n_failures": int(y_true.sum()),
    }


def measure_inference_time(pipeline, X, repeats: int = 200) -> dict[str, float]:
    """Mean single-row inference latency (model must be fitted)."""
    X = np.asarray(X) if not hasattr(X, "iloc") else X
    n = len(X)
    if n == 0:
        return {"mean_ms": 0.0, "p95_ms": 0.0}
    # warm-up
    pipeline.predict(X[:1])
    samples = []
    for i in range(repeats):
        row = X[i % n: i % n + 1]
        t0 = time.perf_counter()
        pipeline.predict(row)
        samples.append((time.perf_counter() - t0) * 1000)
    arr = np.array(samples)
    return {
        "mean_ms": round(float(arr.mean()), 4),
        "p95_ms": round(float(np.percentile(arr, 95)), 4),
    }


def model_size_mb(path) -> float:
    import os
    return round(os.path.getsize(path) / (1024 * 1024), 3)

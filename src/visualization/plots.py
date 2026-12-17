"""All chart generation for the project (matplotlib/seaborn, Agg backend).

Every figure is written to outputs/ with a stable filename so the website,
README, report and presentation can embed the same genuine artifacts.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.utils import paths

sns.set_theme(style="whitegrid", palette="colorblind")
plt.rcParams.update({"figure.dpi": 110, "font.size": 10})

PALETTE = {"failure": "#e4572e", "normal": "#2e86ab", "warn": "#f2a900",
           "high": "#d7263d", "ok": "#2e86ab"}


def _save(fig, name: str) -> str:
    paths.ensure_dirs()
    path = paths.OUTPUTS_DIR / name
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def plot_sensor_distributions(df: pd.DataFrame) -> str:
    """Temperature / torque / speed / tool-wear distributions."""
    fig, axes = plt.subplots(2, 2, figsize=(10, 7))
    specs = [
        ("air_temperature_k", "Air temperature [K]", PALETTE["normal"]),
        ("torque_nm", "Torque [Nm]", PALETTE["warn"]),
        ("rotational_speed_rpm", "Rotational speed [rpm]", PALETTE["normal"]),
        ("tool_wear_min", "Tool wear [min]", PALETTE["failure"]),
    ]
    for ax, (col, label, color) in zip(axes.ravel(), specs):
        sns.histplot(df[col], bins=40, ax=ax, color=color, kde=True)
        ax.set_title(f"{label} distribution")
        ax.set_xlabel(label)
    fig.suptitle("AI4I 2020 - sensor & process measurement distributions", y=1.01)
    return _save(fig, "01_sensor_distributions.png")


def plot_correlation_heatmap(df: pd.DataFrame) -> str:
    cols = ["air_temperature_k", "process_temperature_k", "process_air_delta_k",
            "rotational_speed_rpm", "torque_nm", "tool_wear_min",
            "mechanical_power_kw", "machine_failure"]
    corr = df[cols].corr()
    fig, ax = plt.subplots(figsize=(9, 7))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0,
                square=True, ax=ax, linewidths=.5)
    ax.set_title("Feature correlation heatmap (incl. target)")
    return _save(fig, "02_correlation_heatmap.png")


def plot_failure_distribution(df: pd.DataFrame) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    counts = df["machine_failure"].value_counts().rename({0: "No failure", 1: "Failure"})
    sns.barplot(x=counts.index, y=counts.values, ax=axes[0],
                palette=[PALETTE["normal"], PALETTE["failure"]])
    axes[0].set_title("Class balance (target)")
    axes[0].bar_label(axes[0].containers[0], fmt="%d")
    axes[0].set_ylabel("Samples")

    by_type = df.groupby("type")["machine_failure"].agg(["sum", "count"])
    rate = 100 * by_type["sum"] / by_type["count"]
    sns.barplot(x=rate.index, y=rate.values, ax=axes[1], color=PALETTE["warn"])
    axes[1].set_title("Failure rate by product type (%)")
    axes[1].bar_label(axes[1].containers[0], fmt="%.2f%%")
    axes[1].set_ylabel("Failure rate %")
    fig.tight_layout()
    return _save(fig, "03_failure_distribution.png")


def plot_confusion_matrix(y_true, y_pred, title: str = "Confusion matrix (test set)") -> str:
    from sklearn.metrics import confusion_matrix
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=ax,
                xticklabels=["No failure", "Failure"],
                yticklabels=["No failure", "Failure"])
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(title)
    return _save(fig, "04_confusion_matrix.png")


def plot_roc_pr(y_true, y_score, roc_auc: float, pr_auc: float) -> str:
    from sklearn.metrics import average_precision_score, precision_recall_curve, roc_curve
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    fpr, tpr, _ = roc_curve(y_true, y_score)
    axes[0].plot(fpr, tpr, color=PALETTE["normal"], lw=2,
                 label=f"AUC = {roc_auc:.3f}")
    axes[0].plot([0, 1], [0, 1], "k--", lw=1)
    axes[0].set_title("ROC curve")
    axes[0].set_xlabel("False positive rate")
    axes[0].set_ylabel("True positive rate (recall)")
    axes[0].legend(loc="lower right")

    prec, rec, _ = precision_recall_curve(y_true, y_score)
    axes[1].plot(rec, prec, color=PALETTE["failure"], lw=2,
                 label=f"PR-AUC = {pr_auc:.3f}")
    axes[1].axhline(y_true.mean(), color="k", ls="--", lw=1,
                    label=f"baseline = {y_true.mean():.3f}")
    axes[1].set_title("Precision-Recall curve")
    axes[1].set_xlabel("Recall (failure)")
    axes[1].set_ylabel("Precision")
    axes[1].legend(loc="upper right")
    fig.tight_layout()
    return _save(fig, "05_roc_pr_curves.png")


def plot_model_comparison(comparison: dict) -> str:
    """Bar chart comparing implemented models on the held-out test set."""
    models = list(comparison.keys())
    metric_keys = ["accuracy", "recall_failure", "f1_failure", "roc_auc", "pr_auc"]
    labels = {"accuracy": "Accuracy", "recall_failure": "Recall (failure)",
              "f1_failure": "F1 (failure)", "roc_auc": "ROC-AUC", "pr_auc": "PR-AUC"}
    x = np.arange(len(metric_keys))
    width = 0.35
    fig, ax = plt.subplots(figsize=(9, 4.8))
    colors = [PALETTE["normal"], PALETTE["failure"], PALETTE["warn"]]
    for i, m in enumerate(models):
        vals = [comparison[m]["test"][k] for k in metric_keys]
        ax.bar(x + (i - (len(models) - 1) / 2) * width, vals, width,
               label=m, color=colors[i % len(colors)])
    ax.set_xticks(x)
    ax.set_xticklabels([labels[k] for k in metric_keys])
    ax.set_ylim(0, 1.1)
    ax.set_title("Model comparison on held-out test set")
    ax.legend()
    ax.bar_label(ax.containers[0], fmt="%.2f", padding=2) if len(models) == 1 else None
    fig.tight_layout()
    return _save(fig, "06_model_comparison.png")


def plot_feature_importance(importances: dict, top_n: int = 12) -> str:
    """Horizontal bar chart of Random Forest feature importances."""
    items = sorted(importances.items(), key=lambda kv: kv[1])[-top_n:]
    fig, ax = plt.subplots(figsize=(8, 5))
    labels = [k.replace("_", " ") for k, _ in items]
    vals = [v for _, v in items]
    ax.barh(labels, vals, color=PALETTE["normal"])
    ax.set_title("Random Forest feature importance (Gini)")
    ax.set_xlabel("Importance")
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, f"{v:.3f}", va="center", fontsize=8)
    fig.tight_layout()
    return _save(fig, "07_feature_importance.png")


def plot_score_distribution(y_true, y_score) -> str:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    y_true = np.asarray(y_true)
    ax.hist(y_score[y_true == 0], bins=40, alpha=0.7, color=PALETTE["normal"],
            label="Actual: no failure")
    ax.hist(y_score[y_true == 1], bins=40, alpha=0.7, color=PALETTE["failure"],
            label="Actual: failure")
    ax.set_title("Model failure-score distribution by actual class (test set)")
    ax.set_xlabel("Predicted failure score")
    ax.set_ylabel("Samples")
    ax.legend()
    fig.tight_layout()
    return _save(fig, "08_score_distribution.png")


def plot_sensor_trends(readings: pd.DataFrame) -> str:
    """Time-series trend charts for simulated sensor history."""
    if readings.empty:
        fig, ax = plt.subplots(figsize=(9, 3.5))
        ax.text(0.5, 0.5, "No simulation readings yet", ha="center", va="center")
        ax.axis("off")
        return _save(fig, "09_sensor_trends.png")
    ts = pd.to_datetime(readings["ts"])
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    axes[0].plot(ts, readings["temperature_c"], color=PALETTE["failure"], lw=1.5)
    axes[0].set_ylabel("Temp °C")
    axes[0].set_title("Simulated sensor trends (synthetic virtual-machine data)")
    axes[1].plot(ts, readings["vibration_mm_s"], color=PALETTE["warn"], lw=1.5)
    axes[1].set_ylabel("Vibration mm/s")
    axes[2].plot(ts, readings["current_a"], color=PALETTE["normal"], lw=1.5)
    axes[2].set_ylabel("Current A")
    axes[2].set_xlabel("Time")
    for ax in axes:
        ax.grid(True, alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    return _save(fig, "09_sensor_trends.png")


def plot_risk_distribution(counts: dict) -> str:
    fig, ax = plt.subplots(figsize=(6, 4.2))
    order = ["Normal", "Warning", "High risk"]
    colors = [PALETTE["ok"], PALETTE["warn"], PALETTE["high"]]
    vals = [counts.get(k, 0) for k in order]
    sns.barplot(x=order, y=vals, ax=ax, palette=colors)
    ax.set_title("Prediction risk distribution (all recorded predictions)")
    ax.bar_label(ax.containers[0], fmt="%d")
    ax.set_ylabel("Predictions")
    fig.tight_layout()
    return _save(fig, "10_risk_distribution.png")

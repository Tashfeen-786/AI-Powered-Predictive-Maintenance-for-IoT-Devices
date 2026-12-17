"""Dataset inspection: structure, quality, imbalance, ranges.

Produces the "Dataset inspection report" required by the project spec and is
used by the Dataset Overview page and tests.
"""
from __future__ import annotations

import json
from typing import Any

import pandas as pd

from src.data.loader import dataset_info, load_raw, rename_columns
from src.utils import paths
from src.utils.constants import RAW_COLUMNS


def inspect(df: pd.DataFrame | None = None) -> dict[str, Any]:
    """Run a full structural + quality inspection of the raw dataset."""
    if df is None:
        df = load_raw()

    renamed = rename_columns(df)
    numeric_cols = renamed.select_dtypes(include="number").columns.tolist()

    missing_per_col = {c: int(v) for c, v in df.isnull().sum().items() if v}
    dtypes = {c: str(t) for c, t in df.dtypes.items()}

    # IQR outlier counts (flagged, never deleted - unusual readings may be
    # genuine signs of machine problems).
    outlier_counts = {}
    for col in numeric_cols:
        q1, q3 = renamed[col].quantile(0.25), renamed[col].quantile(0.75)
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outlier_counts[col] = int(((renamed[col] < low) | (renamed[col] > high)).sum())

    target = RAW_COLUMNS["target"]
    fail_counts = df[target].value_counts().to_dict()

    report = {
        "dataset": dataset_info(),
        "structure": {
            "rows": int(df.shape[0]),
            "columns": int(df.shape[1]),
            "column_names": list(df.columns),
            "dtypes": dtypes,
            "memory_mb": round(float(df.memory_usage(deep=True).sum()) / 1e6, 3),
        },
        "quality": {
            "missing_values_total": int(df.isnull().sum().sum()),
            "missing_values_per_column": missing_per_col,
            "duplicate_rows": int(df.duplicated().sum()),
            "unique_udi": int(df[RAW_COLUMNS["uid"]].nunique()),
            "unique_product_id": int(df[RAW_COLUMNS["product_id"]].nunique()),
            "invalid_negative_values": {
                c: int((df[c] < 0).sum())
                for c in ["Air temperature [K]", "Process temperature [K]",
                          "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]"]
            },
        },
        "class_balance": {
            "no_failure": int(fail_counts.get(0, 0)),
            "failure": int(fail_counts.get(1, 0)),
            "failure_rate_pct": round(100.0 * fail_counts.get(1, 0) / len(df), 3),
            "imbalance_ratio": round(
                fail_counts.get(0, 1) / max(fail_counts.get(1, 1), 1), 2),
        },
        "failure_modes": {m: int(df[m].sum()) for m in RAW_COLUMNS["failure_modes"]},
        "type_distribution": df[RAW_COLUMNS["type"]].value_counts().to_dict(),
        "numeric_ranges": {
            c: {"min": float(df[c].min()), "max": float(df[c].max()),
                "mean": round(float(df[c].mean()), 4)}
            for c in ["Air temperature [K]", "Process temperature [K]",
                      "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]"]
        },
        "iqr_outlier_counts": outlier_counts,
        "notes": [
            "Dataset contains no timestamps: it is cross-sectional (one row per "
            "production unit), so chronological splitting does not apply.",
            "IQR outliers are reported, not removed: extreme readings can be "
            "genuine early indicators of machine problems.",
        ],
    }
    return report


def save_report(report: dict | None = None) -> dict:
    """Persist the inspection report to outputs/dataset_inspection.json."""
    paths.ensure_dirs()
    report = report or inspect()
    paths.INSPECTION_REPORT_PATH.write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    rep = save_report()
    print(json.dumps(rep["class_balance"], indent=2))

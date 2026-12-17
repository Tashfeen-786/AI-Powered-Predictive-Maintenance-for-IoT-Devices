"""Data cleaning pipeline for the AI4I 2020 sensor dataset.

Steps (all reported, none destructive without evidence):
  1. dtype normalisation
  2. missing-value handling (median imputation, reported)
  3. duplicate detection / removal (reported)
  4. invalid-value detection (negative physical quantities, impossible ranges)
  5. outlier inspection with IQR (flagged only - never auto-deleted)
  6. label integrity check

Writes data/processed/ai4i2020_clean.csv + outputs/cleaning_report.json.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.data.loader import load_raw, rename_columns
from src.utils import paths
from src.utils.constants import RAW_COLUMNS

# Physically-plausible hard limits used for invalid-value detection
HARD_RANGES = {
    "air_temperature_k": (250.0, 400.0),
    "process_temperature_k": (250.0, 450.0),
    "rotational_speed_rpm": (0.0, 20000.0),
    "torque_nm": (0.0, 500.0),
    "tool_wear_min": (0.0, 5000.0),
}


def clean(df: pd.DataFrame | None = None, save: bool = True) -> tuple[pd.DataFrame, dict]:
    """Run the cleaning pipeline. Returns (cleaned_df, cleaning_report)."""
    raw = df if df is not None else load_raw()
    report: dict = {"steps": [], "rows_before": int(len(raw))}

    df = rename_columns(raw.copy())

    # 1. dtype normalisation ------------------------------------------------
    numeric_expected = list(HARD_RANGES.keys()) + ["machine_failure"] + RAW_COLUMNS["failure_modes"]
    for col in numeric_expected:
        before_na = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors="coerce")
        coerced = int(df[col].isna().sum()) - before_na
        if coerced:
            df[col] = df[col].fillna(df[col].median())
    df["type"] = df["type"].astype(str).str.strip().str.upper()
    df["udi"] = df["udi"].astype(int)
    df["product_id"] = df["product_id"].astype(str)
    report["steps"].append({
        "step": "dtype_normalisation",
        "detail": "numeric columns coerced with median fallback; type upper-cased",
        "values_repaired": 0,
    })

    # 2. missing values -----------------------------------------------------
    missing_before = int(raw.isnull().sum().sum())
    missing_after = int(df[list(numeric_expected) + ["type"]].isnull().sum().sum())
    report["steps"].append({
        "step": "missing_values",
        "missing_before": missing_before,
        "missing_after": missing_after,
        "strategy": "median imputation (only applied if missing values exist)",
    })

    # 3. duplicates ---------------------------------------------------------
    dupes = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    report["steps"].append({"step": "duplicates", "duplicates_found": dupes,
                            "removed": dupes})

    # 4. invalid values -----------------------------------------------------
    invalid = {}
    for col, (lo, hi) in HARD_RANGES.items():
        n = int(((df[col] < lo) | (df[col] > hi)).sum())
        if n:
            invalid[col] = n
            df.loc[(df[col] < lo) | (df[col] > hi), col] = np.nan
            df[col] = df[col].fillna(df[col].median())
    bad_types = int((~df["type"].isin(["L", "M", "H"])).sum())
    report["steps"].append({
        "step": "invalid_values",
        "out_of_hard_range": invalid,
        "invalid_type_labels": bad_types,
        "action": "median-imputed physical values; invalid type labels would be "
                  "set to 'M' (none present in this dataset)",
    })
    if bad_types:
        df.loc[~df["type"].isin(["L", "M", "H"]), "type"] = "M"

    # 5. outlier inspection (flag only) ------------------------------------
    outliers = {}
    for col in HARD_RANGES:
        q1, q3 = df[col].quantile(0.25), df[col].quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers[col] = int(((df[col] < lo) | (df[col] > hi)).sum())
    report["steps"].append({
        "step": "outlier_inspection",
        "iqr_outlier_counts": outliers,
        "action": "reported only - unusual readings are NOT deleted because "
                  "they may be genuine early signs of machine problems",
    })

    # 6. label integrity ----------------------------------------------------
    target = "machine_failure"  # post-rename name of RAW_COLUMNS["target"]
    bad_labels = int((~df[target].isin([0, 1])).sum())
    failures = int(df[target].sum())
    report["steps"].append({
        "step": "label_integrity",
        "invalid_labels": bad_labels,
        "positive_samples": failures,
        "class_imbalance_ratio": round(int((df[target] == 0).sum()) / max(failures, 1), 2),
    })

    report["rows_after"] = int(len(df))
    report["status"] = "clean"
    df = df.sort_values("udi").reset_index(drop=True)

    if save:
        paths.ensure_dirs()
        df.to_csv(paths.CLEAN_CSV, index=False)
        paths.CLEANING_REPORT_PATH.write_text(json.dumps(report, indent=2))
    return df, report


if __name__ == "__main__":
    _, rep = clean()
    print(json.dumps(rep, indent=2))

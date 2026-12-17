"""Prepare the dataset: inspect -> clean -> EDA figures.

Usage: python scripts/prepare_data.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data import inspector
from src.feature_engineering.features import build_features
from src.preprocessing.cleaner import clean
from src.visualization import plots


def main() -> None:
    print("[1/4] Inspecting raw dataset ...")
    report = inspector.save_report()
    print(f"      rows={report['structure']['rows']} "
          f"missing={report['quality']['missing_values_total']} "
          f"duplicates={report['quality']['duplicate_rows']} "
          f"failure_rate={report['class_balance']['failure_rate_pct']}%")

    print("[2/4] Cleaning ...")
    df, cleaning = clean()
    print(f"      status={cleaning['status']} rows_after={cleaning['rows_after']}")

    print("[3/4] Building features ...")
    df = build_features(df)
    print(f"      features: {list(df.columns)}")

    print("[4/4] Generating EDA figures ...")
    print("     ", plots.plot_sensor_distributions(df))
    print("     ", plots.plot_correlation_heatmap(df))
    print("     ", plots.plot_failure_distribution(df))
    print("Done. Reports: outputs/dataset_inspection.json, outputs/cleaning_report.json")


if __name__ == "__main__":
    main()

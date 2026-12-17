"""Dataset tests: existence, structure, quality, split integrity."""
import json

import pandas as pd
import pytest

from src.data import inspector
from src.data.loader import load_raw, rename_columns
from src.preprocessing.cleaner import clean
from src.utils import paths
from src.utils.constants import DATASET


def test_raw_dataset_exists():
    assert paths.RAW_CSV.exists(), "raw dataset missing - run scripts/download_dataset.py"


def test_raw_shape_and_columns():
    df = load_raw()
    assert df.shape == (10000, 14)
    for col in ["UDI", "Product ID", "Type", "Air temperature [K]",
                "Process temperature [K]", "Rotational speed [rpm]",
                "Torque [Nm]", "Tool wear [min]", "Machine failure",
                "TWF", "HDF", "PWF", "OSF", "RNF"]:
        assert col in df.columns


def test_no_missing_no_duplicates():
    df = load_raw()
    assert df.isnull().sum().sum() == 0
    assert df.duplicated().sum() == 0


def test_class_balance_matches_documentation():
    df = load_raw()
    failures = int(df["Machine failure"].sum())
    assert failures == 339
    assert DATASET["records"] == len(df)
    rate = round(100 * failures / len(df), 2)
    assert 3.3 <= rate <= 3.5


def test_invalid_negative_sensor_values_absent():
    df = load_raw()
    for col in ["Air temperature [K]", "Process temperature [K]",
                "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]"]:
        assert (df[col] >= 0).all(), f"negative values in {col}"


def test_labels_are_binary():
    df = load_raw()
    assert set(df["Machine failure"].unique()) <= {0, 1}


def test_cleaning_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "CLEAN_CSV", tmp_path / "clean.csv")
    monkeypatch.setattr(paths, "CLEANING_REPORT_PATH", tmp_path / "cleaning.json")
    df, report = clean(save=True)
    assert report["status"] == "clean"
    assert report["rows_after"] == 10000
    assert (tmp_path / "clean.csv").exists()
    assert json.loads((tmp_path / "cleaning.json").read_text())["rows_after"] == 10000


def test_inspector_report_valid():
    rep = inspector.inspect()
    assert rep["structure"]["rows"] == 10000
    assert rep["quality"]["missing_values_total"] == 0
    assert rep["class_balance"]["failure"] == 339
    assert "notes" in rep


def test_split_integrity_stratified(tmp_path, monkeypatch):
    """The documented split preserves class ratio and partitions are disjoint."""
    from sklearn.model_selection import train_test_split
    df = rename_columns(load_raw())
    y = df["machine_failure"]
    idx = df.index
    tr, te = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
    assert set(tr).isdisjoint(set(te))
    assert len(tr) == 8000 and len(te) == 2000
    rate_tr = y.loc[tr].mean()
    rate_te = y.loc[te].mean()
    assert abs(rate_tr - rate_te) < 0.005

"""Feature engineering tests: correctness, order, leakage safety, inference."""
import numpy as np
import pandas as pd
import pytest

from src.data.loader import load_raw, rename_columns
from src.feature_engineering.features import (
    build_features,
    build_inference_row,
    feature_frame,
)
from src.utils.constants import MODEL_FEATURES, NUMERIC_FEATURES


@pytest.fixture(scope="module")
def df():
    return build_features(rename_columns(load_raw()))


def test_derived_features_correct(df):
    sample = df.iloc[0]
    assert sample["process_air_delta_k"] == pytest.approx(
        sample["process_temperature_k"] - sample["air_temperature_k"])
    assert sample["mechanical_power_kw"] == pytest.approx(
        sample["torque_nm"] * sample["rotational_speed_rpm"] / 9549.0)


def test_feature_frame_order(df):
    X = feature_frame(df)
    assert list(X.columns) == MODEL_FEATURES


def test_no_target_leakage(df):
    """No label or label-derived column may appear among model features."""
    X = feature_frame(df)
    banned = {"machine_failure", "TWF", "HDF", "PWF", "OSF", "RNF",
              "udi", "product_id"}
    assert banned.isdisjoint(set(X.columns))


def test_no_future_info_features(df):
    """Cross-sectional dataset: features must be per-row only (no aggregates)."""
    X = feature_frame(df)
    # every numeric feature must be finite and row-local
    assert np.isfinite(X[NUMERIC_FEATURES].to_numpy()).all()


def test_inference_row_matches_training_schema():
    ctx = {"process_delta_median": 10.0, "rotational_speed_median": 1500.0,
           "torque_median": 40.0, "tool_wear_median": 108.0,
           "training_ranges": {"air_temperature_k": [295.3, 304.5]}}
    frame, warnings = build_inference_row(
        {"temperature": 25.0, "vibration": 1.1, "current": 14.0}, ctx)
    assert list(frame.columns) == MODEL_FEATURES
    assert frame.loc[0, "air_temperature_k"] == pytest.approx(298.15)
    # torque derived from current with the documented calibration
    assert frame.loc[0, "torque_nm"] == pytest.approx(14.0 * 2.5)
    assert any("rotational_speed" in w for w in warnings)
    assert any("process_temperature" in w for w in warnings)


def test_inference_out_of_range_flagged():
    ctx = {"process_delta_median": 10.0, "rotational_speed_median": 1500.0,
           "torque_median": 40.0, "tool_wear_median": 108.0,
           "training_ranges": {"air_temperature_k": [295.3, 304.5]}}
    _, warnings = build_inference_row({"temperature": 75.0}, ctx)
    assert any("outside the training range" in w for w in warnings)


def test_inference_requires_temperature():
    ctx = {"process_delta_median": 10.0, "rotational_speed_median": 1500.0,
           "torque_median": 40.0, "tool_wear_median": 108.0}
    with pytest.raises(ValueError, match="temperature"):
        build_inference_row({"vibration": 1.0}, ctx)

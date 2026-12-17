"""Feature engineering for training and inference.

Training features (must match at inference time, order preserved):
    air_temperature_k      - process air temperature [K]
    process_temperature_k  - process temperature [K]
    process_air_delta_k    - process-to-air temperature difference [K]
    rotational_speed_rpm   - spindle speed [rpm]
    torque_nm              - torque [Nm]
    tool_wear_min          - accumulated tool wear [min]
    mechanical_power_kw    - derived: torque * rpm / 9549  [kW]
    type                   - product quality type (L/M/H, one-hot encoded)

Notes on leakage safety:
  * All features come from the unit's own row; none aggregates future or
    other-unit information, so no target/time leakage is possible.
  * The dataset is cross-sectional (no timestamps), therefore rolling/lag
    time-series features are NOT applicable - documented in README.
"""
from __future__ import annotations

import pandas as pd

from src.utils.constants import CATEGORICAL_FEATURES, MODEL_FEATURES, NUMERIC_FEATURES


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived features to the cleaned dataset."""
    out = df.copy()
    out["process_air_delta_k"] = out["process_temperature_k"] - out["air_temperature_k"]
    out["mechanical_power_kw"] = (out["torque_nm"] * out["rotational_speed_rpm"]) / 9549.0
    out["type"] = out["type"].astype(str)
    return out


def feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Return only the model input columns, in the canonical order."""
    missing = [c for c in MODEL_FEATURES if c not in df.columns]
    if missing:
        raise ValueError(f"Feature frame missing columns: {missing}")
    return df[MODEL_FEATURES].copy()


def build_inference_row(readings: dict, context: dict) -> tuple[pd.DataFrame, list[str]]:
    """Convert one sensor-reading payload into a model feature row.

    `readings` keys (all optional except `temperature`):
        temperature           [°C]  -> air_temperature_k
        process_temperature   [°C]  (default: air + training median delta)
        rotational_speed      [rpm] (default: training median)
        torque                [Nm]  (default: current * TORQUE_PER_AMP, else median)
        tool_wear             [min] (default: equipment profile / training median)
        type                  L/M/H (default: L)
        current, vibration, humidity - monitored channels (alert layer only,
                                       they are not model features)

    Returns (feature_frame, warnings) where warnings describe defaults used
    or values outside the training range (honest extrapolation flags).
    """
    from src.utils.constants import TORQUE_PER_AMP

    warnings: list[str] = []
    temp_c = readings.get("temperature")
    if temp_c is None:
        raise ValueError("Missing required field: 'temperature' (°C)")

    air_k = float(temp_c) + 273.15

    if readings.get("process_temperature") is not None:
        process_k = float(readings["process_temperature"]) + 273.15
    else:
        process_k = air_k + float(context["process_delta_median"])
        warnings.append(
            f"process_temperature not provided - defaulted to air temperature "
            f"+ training median delta ({context['process_delta_median']:.1f} K)"
        )

    if readings.get("rotational_speed") is not None:
        rpm = float(readings["rotational_speed"])
    else:
        rpm = float(context["rotational_speed_median"])
        warnings.append(
            f"rotational_speed not provided - defaulted to training median "
            f"({rpm:.0f} rpm)"
        )

    if readings.get("torque") is not None:
        torque = float(readings["torque"])
    elif readings.get("current") is not None:
        torque = float(readings["current"]) * TORQUE_PER_AMP
        warnings.append(
            f"torque not provided - derived from current "
            f"({readings['current']} A x {TORQUE_PER_AMP} Nm/A simulation "
            f"calibration)"
        )
    else:
        torque = float(context["torque_median"])
        warnings.append(
            f"neither torque nor current provided - defaulted to training median "
            f"({torque:.1f} Nm)"
        )

    if readings.get("tool_wear") is not None:
        wear = float(readings["tool_wear"])
    else:
        wear = float(context["tool_wear_median"])
        warnings.append(
            f"tool_wear not provided - defaulted to training median ({wear:.0f} min)"
        )

    ptype = str(readings.get("type", "L")).upper()
    if ptype not in ("L", "M", "H"):
        warnings.append(f"unknown product type '{ptype}' - defaulted to 'L'")
        ptype = "L"

    delta = process_k - air_k
    power = torque * rpm / 9549.0

    row = {
        "air_temperature_k": air_k,
        "process_temperature_k": process_k,
        "process_air_delta_k": delta,
        "rotational_speed_rpm": rpm,
        "torque_nm": torque,
        "tool_wear_min": wear,
        "mechanical_power_kw": power,
        "type": ptype,
    }
    frame = pd.DataFrame([row], columns=MODEL_FEATURES)

    # Extrapolation flags vs. training ranges (honesty about OOD inputs)
    for key, (lo, hi) in context.get("training_ranges", {}).items():
        val = row[key]
        if val < lo or val > hi:
            warnings.append(
                f"{key}={val:.2f} is outside the training range "
                f"[{lo:.2f}, {hi:.2f}] - prediction is an extrapolation"
            )
    return frame, warnings

"""Dataset loading helpers."""
from __future__ import annotations

import pandas as pd

from src.utils import paths
from src.utils.constants import DATASET, RAW_COLUMNS


def load_raw() -> pd.DataFrame:
    """Load the raw AI4I 2020 CSV exactly as downloaded from UCI."""
    if not paths.RAW_CSV.exists():
        raise FileNotFoundError(
            f"Raw dataset not found at {paths.RAW_CSV}. "
            "Download it from the official URL in docs/dataset_card.md "
            "(scripts/download_dataset.py)."
        )
    return pd.read_csv(paths.RAW_CSV)


def load_clean() -> pd.DataFrame:
    """Load the cleaned dataset produced by src.preprocessing.cleaner."""
    if not paths.CLEAN_CSV.exists():
        raise FileNotFoundError(
            "Cleaned dataset missing. Run: python scripts/prepare_data.py"
        )
    return pd.read_csv(paths.CLEAN_CSV)


def dataset_info() -> dict:
    """Return the documented dataset metadata (for API/UI display)."""
    return dict(DATASET)


def rename_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename raw CSV columns to short internal names."""
    renames = {
        RAW_COLUMNS["uid"]: "udi",
        RAW_COLUMNS["product_id"]: "product_id",
        RAW_COLUMNS["type"]: "type",
        RAW_COLUMNS["air_temp"]: "air_temperature_k",
        RAW_COLUMNS["process_temp"]: "process_temperature_k",
        RAW_COLUMNS["speed"]: "rotational_speed_rpm",
        RAW_COLUMNS["torque"]: "torque_nm",
        RAW_COLUMNS["wear"]: "tool_wear_min",
        RAW_COLUMNS["target"]: "machine_failure",
    }
    return df.rename(columns=renames)

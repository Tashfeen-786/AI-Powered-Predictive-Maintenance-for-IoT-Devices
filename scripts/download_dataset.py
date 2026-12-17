"""Download the AI4I 2020 Predictive Maintenance dataset from UCI.

Usage: python scripts/download_dataset.py
Source : https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset
License : CC BY 4.0 (redistribution with attribution permitted)
"""
from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.utils import paths
from src.utils.constants import DATASET

URL = DATASET["download_url"]


def main() -> None:
    paths.ensure_dirs()
    dest_zip = paths.RAW_DIR / "ai4i_2020.zip"
    csv_target = paths.RAW_CSV

    if csv_target.exists():
        print(f"Dataset already present: {csv_target} ({csv_target.stat().st_size} bytes)")
        return

    print(f"Downloading from {URL} ...")
    urllib.request.urlretrieve(URL, dest_zip)
    print(f"Saved {dest_zip} ({dest_zip.stat().st_size} bytes)")

    with zipfile.ZipFile(dest_zip) as zf:
        print("Contents:", zf.namelist())
        zf.extractall(paths.RAW_DIR)

    # normalise the CSV name expected by the pipeline
    extracted = paths.RAW_DIR / "ai4i2020.csv"
    if extracted.exists() and not csv_target.exists():
        extracted.rename(csv_target)
    if not csv_target.exists():
        raise SystemExit("Unexpected archive layout - CSV not found. "
                         f"Manual download: {URL}")

    print(f"Ready: {csv_target}")
    print(f"License: {DATASET['license']} - attribution kept in docs/dataset_card.md")


if __name__ == "__main__":
    main()

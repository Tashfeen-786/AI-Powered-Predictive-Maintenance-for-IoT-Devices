#!/usr/bin/env python3
"""Reset only the runtime demo data (readings, predictions, alerts, events).

Never touches: data/raw, data/processed, users, equipment, or models/.
Usage: python scripts/reset_demo.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils import paths
from src.utils import database as db

RUNTIME_TABLES = ["alerts", "predictions", "sensor_readings", "simulation_runs"]


def main() -> int:
    if not paths.DB_PATH.exists():
        print(f"No database at {paths.DB_PATH} — run scripts/init_db.py first.")
        return 1
    conn = db.get_conn()
    conn.execute("PRAGMA foreign_keys = OFF")
    for table in RUNTIME_TABLES:
        try:
            cur = conn.execute(f"DELETE FROM {table}")
            print(f"  cleared {table}: {cur.rowcount} rows")
        except Exception as exc:  # table missing on a partial schema
            print(f"  skipped {table}: {exc}")
    conn.commit()
    conn.close()
    print(f"Runtime demo data reset ({paths.DB_PATH}).")
    print("Users, equipment, dataset files and trained models were NOT modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

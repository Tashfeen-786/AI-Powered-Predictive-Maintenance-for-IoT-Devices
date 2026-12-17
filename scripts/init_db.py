"""Initialise the application database and seed demonstration equipment.

Usage: python scripts/init_db.py   (safe to run repeatedly)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.utils import database as db
from src.sensors.virtual_sensors import EQUIPMENT_PROFILES


def main() -> None:
    db.init_db()
    if db.query_one("SELECT id FROM equipment LIMIT 1"):
        print(f"Database ready: {db.get_db_path()} (equipment already seeded)")
        return
    for p in EQUIPMENT_PROFILES:
        db.execute(
            "INSERT INTO equipment (id, name, kind, location, profile_json, "
            "created_at) VALUES (?,?,?,?,?,?)",
            (p.equipment_id, p.name, p.kind, p.location,
             db.dumps(p.to_dict()), db.now_iso()))
    print(f"Database initialised: {db.get_db_path()} "
          f"({len(EQUIPMENT_PROFILES)} equipment units seeded)")


if __name__ == "__main__":
    main()

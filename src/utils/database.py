"""SQLite helpers shared by backend and src modules.

Tables:
    users            - account data (email, salted password hash, prefs)
    equipment        - demonstration equipment registry
    sensor_readings  - every recorded sensor reading (sim/manual/external)
    predictions      - every model prediction
    alerts           - alert lifecycle (new -> acknowledged -> resolved)
    simulation_runs  - simulation session log
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils import paths

_local = threading.local()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    is_verified INTEGER NOT NULL DEFAULT 0,
    verify_token TEXT,
    created_at TEXT NOT NULL,
    prefs_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS equipment (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    location TEXT NOT NULL,
    profile_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sensor_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    temperature_c REAL, humidity_pct REAL, vibration_mm_s REAL,
    current_a REAL, process_temperature_c REAL,
    rotational_speed_rpm REAL, torque_nm REAL, tool_wear_min REAL,
    scenario TEXT, source TEXT NOT NULL, payload_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_readings_equip_ts ON sensor_readings(equipment_id, ts);
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    prediction TEXT NOT NULL,
    prediction_class INTEGER NOT NULL,
    score REAL NOT NULL,
    risk_level TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    source TEXT NOT NULL,
    input_json TEXT NOT NULL,
    warnings_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_pred_equip_ts ON predictions(equipment_id, ts);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT UNIQUE NOT NULL,
    equipment_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    sensor TEXT,
    message TEXT NOT NULL,
    readings_json TEXT,
    prediction TEXT,
    risk_level TEXT,
    recommendation TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS simulation_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    stopped_at TEXT,
    scenario TEXT,
    machine_id TEXT,
    ticks INTEGER DEFAULT 0,
    status TEXT
);
"""


def get_db_path() -> Path:
    return paths.DB_PATH


def get_conn() -> sqlite3.Connection:
    conn = getattr(_local, "conn", None)
    if conn is None or getattr(_local, "db_path", None) != str(paths.DB_PATH):
        paths.ensure_dirs()
        conn = sqlite3.connect(str(paths.DB_PATH), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        _local.conn = conn
        _local.db_path = str(paths.DB_PATH)
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()


def query(sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    rows = get_conn().execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def query_one(sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
    row = get_conn().execute(sql, params).fetchone()
    return dict(row) if row else None


def execute(sql: str, params: tuple | list = ()) -> int:
    conn = get_conn()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.lastrowid or cur.rowcount


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def dumps(obj: Any) -> str:
    return json.dumps(obj, default=str)

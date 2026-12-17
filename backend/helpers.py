"""Shared helpers for rendering pages with genuine application data."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.utils import paths
from src.utils import database as db

_cache: dict[str, Any] = {}


def load_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text())
    except Exception:
        pass
    return default


def artifacts() -> dict:
    """Model/evaluation artifacts (read fresh if missing)."""
    return {
        "model_card": load_json(paths.MODEL_CARD_PATH, {}),
        "metrics": load_json(paths.METRICS_PATH, {}),
        "comparison": load_json(paths.COMPARISON_PATH, {}),
        "importance": load_json(paths.IMPORTANCE_PATH, {}),
        "inspection": load_json(paths.INSPECTION_REPORT_PATH, {}),
        "cleaning": load_json(paths.CLEANING_REPORT_PATH, {}),
        "training_log": (paths.TRAINING_LOG_PATH.read_text()
                         if paths.TRAINING_LOG_PATH.exists() else ""),
    }


def _latest(table: str, equipment_id: str) -> dict | None:
    return db.query_one(
        f"SELECT * FROM {table} WHERE equipment_id=? ORDER BY ts DESC LIMIT 1",
        (equipment_id,))


def equipment_overview() -> list[dict]:
    """Equipment registry joined with latest reading/prediction/alerts."""
    rows = db.query("SELECT * FROM equipment ORDER BY id")
    out = []
    for row in rows:
        eid = row["id"]
        reading = _latest("sensor_readings", eid)
        pred = _latest("predictions", eid)
        active = db.query_one(
            "SELECT COUNT(*) AS n FROM alerts WHERE equipment_id=? AND "
            "status='new'", (eid,))
        try:
            profile = json.loads(row.get("profile_json") or "{}")
        except Exception:
            profile = {}
        out.append({
            "id": eid,
            "name": row["name"],
            "kind": row["kind"],
            "location": row["location"],
            "profile": profile,
            "latest_reading": reading,
            "latest_prediction": pred,
            "active_alerts": active["n"] if active else 0,
            "risk_level": pred["risk_level"] if pred else "Unknown",
            "prediction": pred["prediction"] if pred else "No prediction yet",
            "score": pred["score"] if pred else None,
            "last_update": (reading or pred or {}).get("ts"),
        })
    return out


def risk_distribution(equipment: list[dict] | None = None) -> dict:
    equipment = equipment if equipment is not None else equipment_overview()
    counts = {"Normal": 0, "Warning": 0, "High risk": 0, "Unknown": 0}
    for e in equipment:
        counts[e["risk_level"]] = counts.get(e["risk_level"], 0) + 1
    return counts


def prediction_stats() -> dict:
    total = db.query_one("SELECT COUNT(*) AS n FROM predictions") or {"n": 0}
    failures = db.query_one(
        "SELECT COUNT(*) AS n FROM predictions WHERE prediction_class=1") or {"n": 0}
    by_risk = db.query("SELECT risk_level, COUNT(*) AS n FROM predictions "
                       "GROUP BY risk_level")
    recent = db.query("SELECT * FROM predictions ORDER BY ts DESC LIMIT 12")
    return {
        "total": total["n"],
        "failure_predictions": failures["n"],
        "by_risk": {r["risk_level"]: r["n"] for r in by_risk},
        "recent": recent,
    }


def recent_readings(limit: int = 12) -> list[dict]:
    return db.query("SELECT * FROM sensor_readings ORDER BY ts DESC LIMIT ?",
                    (limit,))


def sim_status(history_points: int = 60) -> dict | None:
    try:
        from src.simulation.engine import get_simulation_engine
        return get_simulation_engine().status_snapshot(history_points)
    except Exception:
        return None


def figure_names() -> list[str]:
    if not paths.OUTPUTS_DIR.exists():
        return []
    return sorted(p.name for p in paths.OUTPUTS_DIR.glob("*.png"))


def sample_dataset_rows(n: int = 25) -> list[dict]:
    import pandas as pd
    if not paths.CLEAN_CSV.exists():
        return []
    df = pd.read_csv(paths.CLEAN_CSV)
    failures = df[df["machine_failure"] == 1].head(max(1, n // 3))
    normals = df[df["machine_failure"] == 0].head(n - len(failures))
    sample = pd.concat([normals, failures]).sample(frac=1, random_state=42)
    return sample.to_dict(orient="records")


def alert_stats() -> dict:
    from src.alerts.manager import alert_stats as _stats
    return _stats()


def sample_readings() -> dict:
    """Genuine sample payloads built from actual AI4I 2020 rows."""
    import pandas as pd
    samples: dict[str, Any] = {}
    if paths.CLEAN_CSV.exists():
        df = pd.read_csv(paths.CLEAN_CSV)

        def row_to_payload(row) -> dict:
            return {
                "temperature": round(float(row["air_temperature_k"]) - 273.15, 2),
                "process_temperature": round(float(row["process_temperature_k"]) - 273.15, 2),
                "rotational_speed": int(row["rotational_speed_rpm"]),
                "torque": float(row["torque_nm"]),
                "tool_wear": int(row["tool_wear_min"]),
                "type": row["type"],
                "source_note": f"AI4I 2020 row UDI={int(row['udi'])} "
                               f"(machine_failure={int(row['machine_failure'])})",
            }

        fail = df[df["machine_failure"] == 1]
        normal = df[df["machine_failure"] == 0]
        if len(normal):
            samples["dataset_normal"] = row_to_payload(normal.iloc[0])
        if len(fail):
            samples["dataset_failure"] = row_to_payload(fail.iloc[0])
    # Payload used in the project brief's API example (not dataset values)
    samples["brief_example"] = {
        "temperature": 75, "humidity": 45, "vibration": 4.5, "current": 12.3,
        "source_note": "Example payload from the project brief (outside the "
                       "training range - flagged as extrapolation)",
    }
    return samples

"""Alert generation, lifecycle and maintenance recommendations.

Two clearly-separated alert layers:
  1. model-based   - raised when the trained model predicts failure / high risk
  2. threshold     - raised when a sensor crosses a documented static threshold
                     (works even if the model says "normal")

Recommendations are software-generated suggestions for inspection/planning -
never guaranteed repair instructions (see docs/alerts_and_risk.md).
"""
from __future__ import annotations

import uuid
from typing import Any

from src.utils import database as db
from src.utils.constants import SENSOR_THRESHOLDS

DISCLAIMER = ("Software-generated suggestion based on sensor readings and model "
              "output. Not a guaranteed repair instruction. No machine was "
              "physically controlled by this software.")

# Condition -> recommendation rules (first match per condition, all can apply)
RECOMMENDATION_RULES = [
    {"key": "temp_high", "condition": lambda r: (r.get("temperature_c") or 0) >= 28.5,
     "action": "Review cooling and ventilation; check for blocked airflow around the machine."},
    {"key": "vibration_high", "condition": lambda r: (r.get("vibration_mm_s") or 0) >= 4.5,
     "action": "Inspect bearings, mounting and shaft alignment for unusual vibration."},
    {"key": "current_high", "condition": lambda r: bool(r.get("_current_dev_pct")
                                                        and r["_current_dev_pct"] >= 30),
     "action": "Check electrical supply, wiring and load conditions for current variation."},
    {"key": "wear_high", "condition": lambda r: (r.get("tool_wear_min") or 0) >= 200,
     "action": "Plan tool replacement at the next scheduled stop (wear near end of life)."},
    {"key": "model_failure", "condition": lambda r: bool(r.get("_model_failure")),
     "action": "Schedule an inspection of this equipment based on the model prediction."},
]


def recommendations_for(readings: dict) -> list[str]:
    out = []
    for rule in RECOMMENDATION_RULES:
        try:
            if rule["condition"](readings):
                out.append(rule["action"])
        except Exception:
            continue
    if not out:
        out.append("Continue normal monitoring; no inspection suggested right now.")
    return out


def _new_alert_id() -> str:
    return "ALT-" + uuid.uuid4().hex[:8].upper()


def create_alert(equipment_id: str, alert_type: str, severity: str, message: str,
                 readings: dict | None = None, prediction: str | None = None,
                 risk_level: str | None = None, sensor: str | None = None,
                 recommendation: str | None = None) -> dict:
    """Create an alert. Deduplicates: an active alert of the same
    equipment+type+severity refreshes its timestamp instead of duplicating."""
    now = db.now_iso()
    existing = db.query_one(
        "SELECT * FROM alerts WHERE equipment_id=? AND alert_type=? AND "
        "severity=? AND COALESCE(sensor,'')=COALESCE(?, '') AND status='new'",
        (equipment_id, alert_type, severity, sensor))
    if existing:
        db.execute("UPDATE alerts SET updated_at=?, message=?, readings_json=?, "
                   "prediction=?, risk_level=? WHERE id=?",
                   (now, message, db.dumps(readings or {}), prediction,
                    risk_level, existing["id"]))
        existing.update({"message": message, "updated_at": now})
        return existing

    alert_id = _new_alert_id()
    if recommendation is None:
        recommendation = recommendations_for({**(readings or {}), "_model_failure":
                                             alert_type == "model_prediction"})[0]
    rec_id = db.execute(
        "INSERT INTO alerts (alert_id, equipment_id, alert_type, severity, sensor, "
        "message, readings_json, prediction, risk_level, recommendation, status, "
        "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,'new',?,?)",
        (alert_id, equipment_id, alert_type, severity, sensor, message,
         db.dumps(readings or {}), prediction, risk_level, recommendation, now, now))
    return db.query_one("SELECT * FROM alerts WHERE id=?", (rec_id,))


def evaluate_thresholds(readings: dict, profile_baseline: dict | None = None) -> list[dict]:
    """Static threshold layer - independent from the ML model."""
    alerts: list[dict] = []
    t = SENSOR_THRESHOLDS

    temp = readings.get("temperature_c")
    if temp is not None:
        if temp >= t["temperature_c"]["alert"]:
            alerts.append(("critical", "temperature",
                           f"Temperature {temp:.1f} °C is at/above the critical "
                           f"threshold ({t['temperature_c']['alert']} °C)."))
        elif temp >= t["temperature_c"]["warn"]:
            alerts.append(("warning", "temperature",
                           f"Temperature {temp:.1f} °C exceeds the warning "
                           f"threshold ({t['temperature_c']['warn']} °C)."))

    vib = readings.get("vibration_mm_s")
    if vib is not None:
        if vib >= t["vibration_mm_s"]["alert"]:
            alerts.append(("critical", "vibration",
                           f"Vibration {vib:.2f} mm/s is at/above the critical "
                           f"threshold ({t['vibration_mm_s']['alert']} mm/s)."))
        elif vib >= t["vibration_mm_s"]["warn"]:
            alerts.append(("warning", "vibration",
                           f"Vibration {vib:.2f} mm/s exceeds the warning "
                           f"threshold ({t['vibration_mm_s']['warn']} mm/s)."))

    hum = readings.get("humidity_pct")
    if hum is not None:
        if hum < t["humidity_pct"]["warn_low"] or hum > t["humidity_pct"]["warn_high"]:
            alerts.append(("warning", "humidity",
                           f"Humidity {hum:.0f} % outside the comfortable band "
                           f"({t['humidity_pct']['warn_low']}-"
                           f"{t['humidity_pct']['warn_high']} %)."))

    cur = readings.get("current_a")
    baseline = (profile_baseline or {}).get("current_a")
    dev_alert = None
    if cur is not None and baseline:
        dev = abs(cur - baseline) / baseline * 100.0
        readings["_current_dev_pct"] = round(dev, 1)
        if dev >= t["current_deviation_pct"]["alert"]:
            alerts.append(("critical", "current",
                           f"Current {cur:.1f} A deviates {dev:.0f} % from the "
                           f"equipment baseline ({baseline:.1f} A)."))
            dev_alert = True
        elif dev >= t["current_deviation_pct"]["warn"]:
            alerts.append(("warning", "current",
                           f"Current {cur:.1f} A deviates {dev:.0f} % from the "
                           f"equipment baseline ({baseline:.1f} A)."))

    sensor_actions = {
        "temperature": "Review cooling and ventilation; check for blocked "
                        "airflow around the machine.",
        "vibration": "Inspect bearings, mounting and shaft alignment for "
                     "unusual vibration.",
        "current": "Check electrical supply, wiring and load conditions for "
                   "current variation.",
        "humidity": "Check the environmental conditions of the operating area.",
    }
    out = []
    for severity, sensor, message in alerts:
        out.append({
            "alert_type": "threshold", "severity": severity, "sensor": sensor,
            "message": message + " [threshold alert]",
            "recommendation": sensor_actions.get(
                sensor, "Inspect the equipment operating conditions."),
        })
    return out


def evaluate_prediction(result: dict) -> dict | None:
    """Model-based alert layer."""
    if not result.get("failure") and result.get("risk_key") != "high":
        return None
    severity = "critical" if result.get("failure") else "warning"
    message = (f"Model predicts: {result['prediction']} "
               f"(score {result['score']:.3f}, risk: {result['risk_level']})")
    return {
        "alert_type": "model_prediction", "severity": severity, "sensor": "model",
        "message": message + " [model alert]",
        "recommendation": None,
    }


def record_prediction_and_alerts(result: dict, readings: dict,
                                 baseline: dict | None = None) -> dict:
    """Persist a prediction, evaluate both alert layers, persist alerts."""
    now = db.now_iso()
    db.execute(
        "INSERT INTO predictions (equipment_id, ts, prediction, prediction_class, "
        "score, risk_level, model_name, model_version, source, input_json, "
        "warnings_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (result["equipment_id"], now, result["prediction"],
         result["prediction_class"], result["score"], result["risk_level"],
         result["model"]["name"], result["model"]["version"], result["source"],
         db.dumps(result.get("input", {})), db.dumps(result.get("warnings", []))))

    created = []
    for spec in evaluate_thresholds(readings, baseline):
        created.append(create_alert(
            equipment_id=result["equipment_id"], readings={**readings, **{
                k: v for k, v in result.items() if k.startswith("_")}},
            prediction=result["prediction"], risk_level=result["risk_level"],
            **spec))
    model_spec = evaluate_prediction(result)
    if model_spec:
        created.append(create_alert(
            equipment_id=result["equipment_id"],
            readings={**readings, "_model_failure": result.get("failure", False)},
            prediction=result["prediction"], risk_level=result["risk_level"],
            **model_spec))
    return {"prediction_saved": True, "alerts_created": len(created)}


def list_alerts(status: str | None = None, severity: str | None = None,
                equipment_id: str | None = None, limit: int = 200) -> list[dict]:
    sql = "SELECT * FROM alerts WHERE 1=1"
    params: list[Any] = []
    if status:
        sql += " AND status=?"; params.append(status)
    if severity:
        sql += " AND severity=?"; params.append(severity)
    if equipment_id:
        sql += " AND equipment_id=?"; params.append(equipment_id)
    sql += " ORDER BY created_at DESC LIMIT ?"; params.append(limit)
    rows = db.query(sql, tuple(params))
    for r in rows:
        try:
            r["readings"] = __import__("json").loads(r.pop("readings_json") or "{}")
        except Exception:
            r["readings"] = {}
    return rows


def set_status(alert_pk: int, status: str) -> dict | None:
    if status not in ("new", "acknowledged", "resolved"):
        raise ValueError(f"invalid alert status: {status}")
    db.execute("UPDATE alerts SET status=?, updated_at=? WHERE id=?",
               (status, db.now_iso(), alert_pk))
    return db.query_one("SELECT * FROM alerts WHERE id=?", (alert_pk,))


def alert_stats() -> dict:
    rows = db.query("SELECT status, severity, COUNT(*) AS n FROM alerts "
                    "GROUP BY status, severity")
    stats = {"new": 0, "acknowledged": 0, "resolved": 0,
             "new_critical": 0, "new_warning": 0, "total": 0}
    for r in rows:
        stats[r["status"]] = stats.get(r["status"], 0) + r["n"]
        stats["total"] += r["n"]
        if r["status"] == "new":
            stats[f"new_{r['severity']}"] = r["n"]
    return stats

"""REST API: health, model info, equipment, predictions, alerts, simulation.

All prediction responses come from the trained model. Errors are structured:
    {"status": "error", "error": "...", "code": "..."}
"""
from __future__ import annotations

import io
import json

from flask import Blueprint, Response, jsonify, request

from backend import helpers
from backend.config import Config
from src.alerts.manager import list_alerts, record_prediction_and_alerts, set_status
from src.prediction.engine import PredictionInputError, get_engine
from src.simulation.engine import get_simulation_engine
from src.mqtt.bus import get_bus
from src.utils import database as db
from src.utils import paths as project_paths
from src.utils.constants import DATASET

api_bp = Blueprint("api", __name__, url_prefix="/api")

# latest simulation prediction per equipment (for sim tick summaries)
_last_result: dict[str, dict] = {}


def _err(message: str, code: str, http: int = 400, **extra) -> tuple:
    body = {"status": "error", "error": message, "code": code}
    body.update(extra)
    return jsonify(body), http


# ------------------------------------------------------------ shared ingest
def payload_to_display(payload: dict) -> dict:
    """Map API payload keys to sensor_readings/threshold keys."""
    return {
        "temperature_c": payload.get("temperature"),
        "process_temperature_c": payload.get("process_temperature"),
        "vibration_mm_s": payload.get("vibration"),
        "current_a": payload.get("current"),
        "humidity_pct": payload.get("humidity"),
        "rotational_speed_rpm": payload.get("rotational_speed"),
        "torque_nm": payload.get("torque"),
        "tool_wear_min": payload.get("tool_wear"),
    }


def store_reading(equipment_id: str, display: dict, source: str,
                  scenario: str | None = None) -> None:
    db.execute(
        "INSERT INTO sensor_readings (equipment_id, ts, temperature_c, "
        "humidity_pct, vibration_mm_s, current_a, process_temperature_c, "
        "rotational_speed_rpm, torque_nm, tool_wear_min, scenario, source, "
        "payload_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (equipment_id, db.now_iso(), display.get("temperature_c"),
         display.get("humidity_pct"), display.get("vibration_mm_s"),
         display.get("current_a"), display.get("process_temperature_c"),
         display.get("rotational_speed_rpm"), display.get("torque_nm"),
         display.get("tool_wear_min"), scenario, source, json.dumps(payload_to_display(
             {k: v for k, v in display.items() if v is not None}))))


def baseline_for(equipment_id: str) -> dict:
    row = db.query_one("SELECT profile_json FROM equipment WHERE id=?",
                       (equipment_id,))
    if not row:
        return {}
    try:
        profile = json.loads(row["profile_json"])
        return {"current_a": profile.get("base_current_a")}
    except Exception:
        return {}


def ingest_reading(equipment_id: str, payload: dict, source: str,
                   scenario: str | None = None,
                   save_reading: bool = True) -> dict:
    """Sensor reading -> model prediction -> DB + alerts. Used by the API,
    the MQTT-style subscriber and the simulator alike."""
    result = get_engine().predict(payload, equipment_id=equipment_id, source=source)
    display = payload_to_display(result["input"])
    record_prediction_and_alerts(result, display, baseline_for(equipment_id))
    if save_reading:
        store_reading(equipment_id, display, source, scenario)
    _last_result[equipment_id] = {
        "score": result["score"], "risk_level": result["risk_level"],
        "prediction": result["prediction"],
        "prediction_class": result["prediction_class"],
        "timestamp": result["timestamp"],
    }
    return result


# ------------------------------------------------------------ bus subscriber
def bus_subscriber(topic: str, payload: dict) -> None:
    """MQTT-style subscriber: validate JSON telemetry, then run the pipeline."""
    try:
        parts = topic.split("/")
        equipment_id = parts[1] if len(parts) > 1 else payload.get("equipment_id")
        reading = payload.get("reading")
        if not equipment_id or not isinstance(reading, dict):
            raise ValueError("telemetry payload must contain equipment id and reading")
        if not db.query_one("SELECT id FROM equipment WHERE id=?", (equipment_id,)):
            raise ValueError(f"unknown equipment id '{equipment_id}'")
        ingest_reading(equipment_id, reading, source="mqtt-simulated",
                       scenario=payload.get("scenario"))
    except (PredictionInputError, ValueError) as exc:
        # rejected messages are logged, never crash the transport loop
        current_app_logger().warning("bus message rejected: %s", exc)


def current_app_logger():
    import logging
    return logging.getLogger("pd-iot.bus")


# ================================================================= endpoints
@api_bp.get("/health")
def health():
    try:
        get_engine().load()
        model_ok, model_msg = True, "loaded"
    except Exception as exc:
        model_ok, model_msg = False, str(exc)
    bus = get_bus().status()
    return jsonify({
        "status": "ok",
        "service": "AI-Powered Predictive Maintenance System for IoT Devices",
        "model": {"loaded": model_ok, "detail": model_msg},
        "database": "ok" if db.query_one("SELECT 1 AS x") else "error",
        "mqtt": bus,
        "auth": Config.auth_status(),
        "simulated_environment": True,
        "hardware": "none - virtual simulation only",
    })


@api_bp.get("/model-info")
def model_info():
    try:
        return jsonify(get_engine().model_info())
    except FileNotFoundError as exc:
        return _err(str(exc), "model_missing", 503)


@api_bp.get("/metrics")
def metrics():
    return jsonify(helpers.load_json(project_paths.METRICS_PATH, {}) or {})


@api_bp.get("/equipment")
def equipment():
    sim = helpers.sim_status(history_points=0) or {"machines": []}
    sim_state = {m["equipment_id"]: m for m in sim.get("machines", [])}
    rows = helpers.equipment_overview()
    for r in rows:
        m = sim_state.get(r["id"])
        if m:
            r["sim_status"] = m["status"]
            r["scenario"] = m["scenario"]
            r["simulated"] = True
    return jsonify({"equipment": rows, "count": len(rows)})


@api_bp.post("/predict")
def predict():
    """Manual / integration prediction. Body: sensor readings JSON."""
    if not request.is_json:
        return _err("Content-Type must be application/json", "invalid_content_type")
    payload = request.get_json(silent=True)
    if payload is None:
        return _err("Invalid JSON body", "invalid_json", 400)
    equipment_id = payload.get("equipment_id") or "MANUAL-INPUT"
    try:
        result = get_engine().predict(payload, equipment_id=str(equipment_id),
                                      source="manual")
        # record for the Prediction Results page (no sensor row: it is not a
        # sensor stream, it is a what-if query)
        display = payload_to_display(result["input"])
        record_prediction_and_alerts(result, display, baseline_for(equipment_id)
                                     if db.query_one(
                                         "SELECT id FROM equipment WHERE id=?",
                                         (equipment_id,)) else None)
        return jsonify(result)
    except PredictionInputError as exc:
        return _err(str(exc), "invalid_input", 422)
    except FileNotFoundError as exc:
        return _err(str(exc), "model_missing", 503)
    except Exception as exc:  # unexpected - reported without a stack trace
        return _err(f"Prediction failed: {exc}", "internal_error", 500)


@api_bp.post("/sensor-data")
def sensor_data():
    """External sensor ingestion (e.g. a hardware bridge posting readings)."""
    if not request.is_json:
        return _err("Content-Type must be application/json", "invalid_content_type")
    payload = request.get_json(silent=True)
    if payload is None:
        return _err("Invalid JSON body", "invalid_json")
    equipment_id = str(payload.get("equipment_id") or "")
    if not equipment_id:
        return _err("Field 'equipment_id' is required", "missing_field")
    if not db.query_one("SELECT id FROM equipment WHERE id=?", (equipment_id,)):
        return _err(f"Unknown equipment_id '{equipment_id}' "
                    f"(registered ids: see GET /api/equipment)", "unknown_equipment", 404)
    reading = {k: v for k, v in payload.items() if k != "equipment_id"}
    try:
        result = ingest_reading(equipment_id, reading, source="api-ingest",
                                save_reading=True)
        return jsonify({"status": "accepted", "prediction": result})
    except PredictionInputError as exc:
        return _err(str(exc), "invalid_input", 422)
    except FileNotFoundError as exc:
        return _err(str(exc), "model_missing", 503)


@api_bp.get("/alerts")
def alerts():
    return jsonify({"alerts": list_alerts(
        status=request.args.get("status"),
        severity=request.args.get("severity"),
        equipment_id=request.args.get("equipment_id"),
        limit=int(request.args.get("limit", 200)))})


@api_bp.post("/alerts/<int:pk>/ack")
def alert_ack(pk: int):
    row = db.query_one("SELECT * FROM alerts WHERE id=?", (pk,))
    if not row:
        return _err("Alert not found", "not_found", 404)
    try:
        updated = set_status(pk, "acknowledged")
        return jsonify({"status": "updated", "alert": updated})
    except ValueError as exc:
        return _err(str(exc), "invalid_status")


@api_bp.post("/alerts/<int:pk>/resolve")
def alert_resolve(pk: int):
    row = db.query_one("SELECT * FROM alerts WHERE id=?", (pk,))
    if not row:
        return _err("Alert not found", "not_found", 404)
    updated = set_status(pk, "resolved")
    return jsonify({"status": "updated", "alert": updated})


@api_bp.get("/history")
def history():
    limit = min(int(request.args.get("limit", 100)), 500)
    rows = db.query(
        "SELECT * FROM predictions WHERE (? IS NULL OR equipment_id=?) "
        "ORDER BY ts DESC LIMIT ?",
        (request.args.get("equipment_id"), request.args.get("equipment_id"), limit))
    return jsonify({"predictions": rows, "count": len(rows)})


@api_bp.get("/readings")
def readings():
    limit = min(int(request.args.get("limit", 100)), 500)
    eid = request.args.get("equipment_id")
    if eid:
        rows = db.query("SELECT * FROM sensor_readings WHERE equipment_id=? "
                        "ORDER BY ts DESC LIMIT ?", (eid, limit))
    else:
        rows = db.query("SELECT * FROM sensor_readings ORDER BY ts DESC LIMIT ?",
                        (limit,))
    return jsonify({"readings": rows, "count": len(rows)})


@api_bp.get("/dataset/inspection")
def dataset_inspection():
    return jsonify(helpers.artifacts()["inspection"])


@api_bp.get("/reports/summary")
def report_summary():
    eq = helpers.equipment_overview()
    return jsonify({
        "equipment_total": len(eq),
        "risk_distribution": helpers.risk_distribution(eq),
        "predictions": helpers.prediction_stats(),
        "alerts": helpers.alert_stats(),
        "model": helpers.artifacts()["metrics"],
        "dataset": DATASET,
        "simulated_data_label": "All readings in this report originate from "
                                "the virtual simulator or user input - no "
                                "physical sensors are connected.",
    })


@api_bp.get("/export/<kind>.csv")
def export_csv(kind: str):
    tables = {
        "predictions": "predictions",
        "alerts": "alerts",
        "readings": "sensor_readings",
    }
    if kind not in tables:
        return _err(f"Unknown export '{kind}'. Options: {sorted(tables)}",
                    "not_found", 404)
    rows = db.query(f"SELECT * FROM {tables[kind]} ORDER BY id DESC LIMIT 5000")
    if not rows:
        csv_out = ""
    else:
        import csv as _csv
        buf = io.StringIO()
        writer = _csv.DictWriter(buf, fieldnames=list(rows[0].keys()),
                                 extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        csv_out = buf.getvalue()
    return Response(csv_out, mimetype="text/csv", headers={
        "Content-Disposition": f"attachment; filename={kind}_export.csv"})


# ------------------------------------------------------------- simulation
@api_bp.get("/simulation/status")
def sim_status():
    try:
        points = int(request.args.get("points", 120))
    except (TypeError, ValueError):
        points = 120

    points = max(0, min(points, 300))

    return jsonify(
        get_simulation_engine().status_snapshot(
            history_points=points
        )
    )

@api_bp.post("/simulation/<action>")
def sim_control(action: str):
    if action not in ("start", "pause", "resume", "stop", "reset", "scenario",
                      "speed", "interval"):
        return _err(f"Unknown simulation action '{action}'", "not_found", 404)
    body = request.get_json(silent=True) or {}
    engine = get_simulation_engine()
    try:
        if action == "speed":
            engine.set_speed(float(body.get("speed", 1.0)))
            return jsonify({"status": "ok", "speed": engine.speed})
        if action == "interval":
            engine.set_interval(float(body.get("interval_s", 1.0)))
            return jsonify({"status": "ok", "interval_s": engine.interval_s})
        machine_id = body.get("equipment_id")
        if not machine_id:
            return _err("Field 'equipment_id' is required", "missing_field")
        state = engine.control(machine_id, action, scenario=body.get("scenario"))
        return jsonify({"status": "ok", "machine": state})
    except KeyError as exc:
        return _err(str(exc).strip("'"), "unknown_equipment", 404)
    except (ValueError, TypeError) as exc:
        return _err(str(exc), "invalid_argument")

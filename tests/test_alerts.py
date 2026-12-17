"""Alert engine tests: threshold layer, model layer, lifecycle, advice."""
import pytest

from src.alerts.manager import (
    alert_stats,
    create_alert,
    evaluate_prediction,
    evaluate_thresholds,
    list_alerts,
    recommendations_for,
    record_prediction_and_alerts,
    set_status,
)
from src.utils import database as db


def test_threshold_temperature_warn_and_critical():
    out = evaluate_thresholds({"temperature_c": 29.0})
    assert len(out) == 1 and out[0]["severity"] == "warning"
    out = evaluate_thresholds({"temperature_c": 31.0})
    assert out[0]["severity"] == "critical"
    assert "threshold alert" in out[0]["message"]


def test_threshold_vibration():
    assert evaluate_thresholds({"vibration_mm_s": 5.0})[0]["severity"] == "warning"
    assert evaluate_thresholds({"vibration_mm_s": 9.0})[0]["severity"] == "critical"
    assert evaluate_thresholds({"vibration_mm_s": 1.0}) == []


def test_threshold_humidity_band():
    assert evaluate_thresholds({"humidity_pct": 20})[0]["sensor"] == "humidity"
    assert evaluate_thresholds({"humidity_pct": 85})[0]["sensor"] == "humidity"
    assert evaluate_thresholds({"humidity_pct": 50}) == []


def test_threshold_current_deviation():
    base = {"current_a": 14.0}
    assert evaluate_thresholds({"current_a": 20.0}, base)[0]["severity"] in (
        "warning", "critical")
    assert evaluate_thresholds({"current_a": 14.2}, base) == []


def test_model_alert_only_on_failure_or_high_risk():
    assert evaluate_prediction({"failure": False, "risk_key": "normal"}) is None
    spec = evaluate_prediction({"failure": True, "risk_key": "high",
                                "prediction": "Failure predicted",
                                "score": 0.9, "risk_level": "High risk"})
    assert spec is not None and spec["alert_type"] == "model_prediction"
    spec = evaluate_prediction({"failure": False, "risk_key": "high",
                                "prediction": "No failure predicted",
                                "score": 0.8, "risk_level": "High risk"})
    assert spec is not None


def test_create_ack_resolve_cycle(client):
    a = create_alert("MOTOR-001", "threshold", "warning",
                     "Temperature 29.0 °C exceeds warning threshold",
                     readings={"temperature_c": 29.0}, sensor="temperature")
    assert a["status"] == "new"
    # dedupe: active alert of same type/severity refreshes, not duplicates
    a2 = create_alert("MOTOR-001", "threshold", "warning",
                      "Temperature 29.4 °C exceeds warning threshold",
                      readings={"temperature_c": 29.4}, sensor="temperature")
    assert a2["id"] == a["id"]
    upd = set_status(a["id"], "acknowledged")
    assert upd["status"] == "acknowledged"
    upd = set_status(a["id"], "resolved")
    assert upd["status"] == "resolved"
    with pytest.raises(ValueError):
        set_status(a["id"], "cancelled")


def test_list_filters(client):
    create_alert("PUMP-001", "threshold", "critical", "Vibration 9 mm/s",
                 readings={}, sensor="vibration")
    criticals = list_alerts(severity="critical")
    assert all(x["severity"] == "critical" for x in criticals)
    only_pump = list_alerts(equipment_id="PUMP-001")
    assert all(x["equipment_id"] == "PUMP-001" for x in only_pump)
    assert isinstance(list_alerts()[0]["readings"], dict)


def test_recommendations_rules():
    recs = recommendations_for({"vibration_mm_s": 8.0})
    assert any("bearing" in r.lower() for r in recs)
    recs = recommendations_for({"temperature_c": 31.0})
    assert any("cooling" in r.lower() for r in recs)
    recs = recommendations_for({"tool_wear_min": 240})
    assert any("replacement" in r.lower() for r in recs)
    recs = recommendations_for({})
    assert recs and "normal monitoring" in recs[0].lower()


def test_record_prediction_and_alerts(client):
    """Full path: prediction result -> DB + both alert layers."""
    from src.prediction.engine import PredictionEngine
    result = PredictionEngine.instance().predict(
        {"temperature": 31.0, "process_temperature": 41.0,
         "rotational_speed": 1250, "torque": 65, "tool_wear": 240},
        equipment_id="MOTOR-002", source="manual")
    display = {"temperature_c": 31.0, "vibration_mm_s": 8.0, "current_a": 30.0,
               "humidity_pct": 45.0, "tool_wear_min": 240}
    out = record_prediction_and_alerts(result, display, {"current_a": 14.0})
    assert out["prediction_saved"] and out["alerts_created"] >= 2
    preds = db.query("SELECT * FROM predictions WHERE equipment_id='MOTOR-002'")
    assert preds and preds[-1]["model_version"] == "1.0.0"
    stats = alert_stats()
    assert stats["total"] >= 2


def test_alert_stats_shape(client):
    s = alert_stats()
    for key in ("new", "acknowledged", "resolved", "total"):
        assert key in s

"""API tests: endpoints, validation, error handling, CSV export."""
import json
import re


def login_as_guest(client):
    client.get("/guest")
    return client


def get_csrf(client, path="/settings"):
    html = client.get(path).data.decode()
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "ok"
    assert data["model"]["loaded"] is True
    assert data["mqtt"]["mode"] in ("local-fallback", "broker")
    assert data["hardware"].startswith("none")


def test_model_info(client):
    r = client.get("/api/model-info")
    assert r.status_code == 200
    data = r.get_json()
    assert data["algorithm"] == "Random Forest"
    assert data["features"]
    assert data["test_metrics"]["roc_auc"] > 0.9


def test_metrics_endpoint(client):
    r = client.get("/api/metrics")
    assert r.status_code == 200
    assert r.get_json()["selected"] == "Random Forest"


def test_equipment_list(client):
    r = client.get("/api/equipment")
    data = r.get_json()
    assert r.status_code == 200
    assert data["count"] == 6
    ids = {e["id"] for e in data["equipment"]}
    assert "MOTOR-001" in ids and "FAN-001" in ids


def test_predict_valid(client):
    r = client.post("/api/predict", json={
        "temperature": 25.5, "process_temperature": 35.5,
        "rotational_speed": 1500, "torque": 35, "tool_wear": 60,
        "type": "L", "vibration": 1.2, "current": 14, "humidity": 45,
        "equipment_id": "MOTOR-001"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["prediction"] in ("No failure predicted", "Failure predicted")
    assert data["risk_level"]
    assert data["model"]["version"] == "1.0.0"
    assert "timestamp" in data


def test_predict_missing_temperature(client):
    r = client.post("/api/predict", json={"vibration": 2.0})
    assert r.status_code == 422
    assert "temperature" in r.get_json()["error"]


def test_predict_wrong_type(client):
    r = client.post("/api/predict", json={"temperature": "hot"})
    assert r.status_code == 422
    assert r.get_json()["code"] == "invalid_input"


def test_predict_extreme_value(client):
    r = client.post("/api/predict", json={"temperature": 100000})
    assert r.status_code == 422


def test_predict_invalid_json(client):
    r = client.post("/api/predict", data="{not json", content_type="application/json")
    assert r.status_code in (400, 422)
    assert r.get_json()["status"] == "error"


def test_predict_non_json_content_type(client):
    r = client.post("/api/predict", data="temperature=1", content_type="text/html")
    assert r.status_code == 400
    assert r.get_json()["code"] == "invalid_content_type"


def test_sensor_data_requires_equipment(client):
    r = client.post("/api/sensor-data", json={"temperature": 25})
    assert r.status_code == 400
    assert r.get_json()["code"] == "missing_field"


def test_sensor_data_unknown_equipment(client):
    r = client.post("/api/sensor-data", json={
        "equipment_id": "NOPE-999", "temperature": 25})
    assert r.status_code == 404
    assert r.get_json()["code"] == "unknown_equipment"


def test_sensor_data_valid_ingest(client):
    r = client.post("/api/sensor-data", json={
        "equipment_id": "MOTOR-001", "temperature": 26.0,
        "process_temperature": 36.0, "rotational_speed": 1500,
        "torque": 36, "tool_wear": 70, "type": "L",
        "vibration": 1.4, "current": 14.5, "humidity": 48})
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "accepted"
    assert data["prediction"]["status"] == "success"


def test_alerts_list_and_actions(client):
    client.post("/api/sensor-data", json={
        "equipment_id": "MOTOR-001", "temperature": 31.5,
        "process_temperature": 41.0, "vibration": 8.2, "current": 30})
    r = client.get("/api/alerts")
    alerts = r.get_json()["alerts"]
    assert r.status_code == 200
    assert len(alerts) >= 1
    aid = alerts[0]["id"]
    r1 = client.post(f"/api/alerts/{aid}/ack")
    assert r1.status_code == 200
    assert r1.get_json()["alert"]["status"] == "acknowledged"
    r2 = client.post(f"/api/alerts/{aid}/resolve")
    assert r2.get_json()["alert"]["status"] == "resolved"
    r3 = client.post("/api/alerts/999999/ack")
    assert r3.status_code == 404


def test_alerts_filters(client):
    r = client.get("/api/alerts?severity=critical")
    for a in r.get_json()["alerts"]:
        assert a["severity"] == "critical"


def test_history_and_readings(client):
    client.post("/api/predict", json={"temperature": 25.5, "torque": 35,
                                      "rotational_speed": 1500,
                                      "tool_wear": 60, "type": "L"})
    assert client.get("/api/history").status_code == 200
    assert client.get("/api/readings?limit=5").status_code == 200
    h = client.get("/api/history").get_json()
    assert h["count"] >= 1


def test_unknown_api_endpoint_json_404(client):
    r = client.get("/api/definitely-not-here")
    assert r.status_code == 404
    assert r.get_json()["code"] == "not_found"


def test_export_csv(client):
    client.post("/api/predict", json={"temperature": 25.5, "torque": 35,
                                      "rotational_speed": 1500,
                                      "tool_wear": 60, "type": "L"})
    r = client.get("/api/export/predictions.csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["Content-Type"]
    assert "prediction" in r.data.decode().splitlines()[0]
    assert client.get("/api/export/bogus.csv").status_code == 404


def test_report_summary(client):
    r = client.get("/api/reports/summary")
    data = r.get_json()
    assert data["equipment_total"] == 6
    assert "risk_distribution" in data
    assert "simulated_data_label" in data


def test_protected_page_redirects_anonymous(client):
    r = client.get("/dashboard")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_simulation_endpoints(client):
    r = client.get("/api/simulation/status")
    assert r.status_code == 200
    data = r.get_json()
    assert len(data["machines"]) == 6
    assert len(data["scenarios"]) == 6
    assert data["data_label"].startswith("SIMULATED")

    r = client.post("/api/simulation/start",
                    json={"equipment_id": "MOTOR-001", "scenario": "normal"})
    assert r.status_code == 200
    assert r.get_json()["machine"]["status"] == "running"
    for action in ("pause", "resume", "stop", "reset"):
        r = client.post(f"/api/simulation/{action}",
                        json={"equipment_id": "MOTOR-001"})
        assert r.status_code == 200, action
    assert client.post("/api/simulation/start",
                       json={"equipment_id": "BAD-ID"}).status_code == 404
    assert client.post("/api/simulation/start",
                       json={"equipment_id": "MOTOR-001",
                             "scenario": "explode"}).status_code == 400
    assert client.post("/api/simulation/nope",
                       json={"equipment_id": "MOTOR-001"}).status_code == 404
    r = client.post("/api/simulation/speed", json={"speed": 4})
    assert r.get_json()["speed"] == 4.0

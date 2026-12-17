"""Capture genuine screenshots of the RUNNING application with Playwright.

Prerequisite: the app must be running (python -m backend.app) at APP_BASE_URL.

Usage:
    python scripts/capture_screenshots.py            # default http://127.0.0.1:5000
    APP_BASE_URL=http://host:port python scripts/capture_screenshots.py

Produces the 27 screenshots listed in the project brief under screenshots/.
Nothing is mocked: every capture loads the real page of the real server.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

BASE = os.environ.get("APP_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
SHOTS = PROJECT_ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)

from playwright.sync_api import sync_playwright  # noqa: E402


# --------------------------------------------------------------- HTTP helper
def api(path: str, payload: dict | None = None, method: str | None = None) -> dict:
    url = BASE + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method or ("POST" if data else "GET"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def wait_until(fn, timeout_s: float = 60, interval_s: float = 1.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(interval_s)
    return False


def ensure_demo_data() -> None:
    """Generate genuine predictions/alerts/simulation data before capturing."""
    print("[demo] recording manual predictions ...")
    try:
        api("/api/predict", {"temperature": 25.6, "process_temperature": 35.6,
                             "rotational_speed": 1500, "torque": 35,
                             "tool_wear": 55, "type": "L", "vibration": 1.1,
                             "current": 14, "humidity": 45,
                             "equipment_id": "MOTOR-001"})
        api("/api/predict", {"temperature": 29.2, "process_temperature": 40.4,
                             "rotational_speed": 1245, "torque": 66,
                             "tool_wear": 242, "type": "L", "vibration": 8.4,
                             "current": 26.5, "humidity": 52,
                             "equipment_id": "MOTOR-001"})
    except Exception as exc:
        print("  ! manual predictions:", exc)

    print("[demo] ingesting external-style sensor rows (threshold alerts) ...")
    try:
        api("/api/sensor-data", {"equipment_id": "PUMP-001", "temperature": 30.8,
                                 "process_temperature": 40.9, "vibration": 7.6,
                                 "current": 31.0, "humidity": 26,
                                 "rotational_speed": 1540, "torque": 62,
                                 "tool_wear": 210, "type": "M"})
    except Exception as exc:
        print("  ! sensor-data:", exc)

    print("[demo] running failure-risk simulation on MOTOR-001 (speed 4x) ...")
    try:
        api("/api/simulation/start", {"equipment_id": "MOTOR-001",
                                      "scenario": "failure_risk"})
        api("/api/simulation/start", {"equipment_id": "FAN-001",
                                      "scenario": "normal"})
        api("/api/simulation/speed", {"speed": 4.0})
    except Exception as exc:
        print("  ! sim start:", exc)

    def has_failure_pred() -> bool:
        st = api("/api/simulation/status?points=200")
        for m in st["machines"]:
            if m["equipment_id"] == "MOTOR-001":
                return any((p.get("prediction") or "").startswith("Failure")
                           for p in m["prediction_history"])
        return False

    ok = wait_until(has_failure_pred, timeout_s=90, interval_s=2)
    print(f"[demo] failure prediction observed: {ok}")

    def has_alerts() -> bool:
        return len(api("/api/alerts")["alerts"]) >= 3

    wait_until(has_alerts, timeout_s=30, interval_s=2)
    n = len(api("/api/alerts")["alerts"])
    print(f"[demo] alerts available: {n}")


# ------------------------------------------------------------- capture logic
def main() -> None:
    # wait for server
    if not wait_until(lambda: api("/api/health")["status"] == "ok",
                      timeout_s=40, interval_s=1):
        raise SystemExit(f"Server not reachable at {BASE}. "
                         "Start it first: python -m backend.app")

    ensure_demo_data()

    results: list[tuple[str, str]] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900},
                                  device_scale_factor=1)
        page = ctx.new_page()

        def shot(name: str, path: str, *, scroll: str | None = None,
                 wait_ms: int = 900, guest: bool = False) -> None:
            if guest:
                page.goto(BASE + "/guest", wait_until="load")
            else:
                page.goto(BASE + path, wait_until="load")
            page.wait_for_timeout(wait_ms)
            if scroll:
                try:
                    loc = page.locator(scroll).first
                    loc.scroll_into_view_if_needed(timeout=5000)
                    page.wait_for_timeout(450)
                except Exception as exc:
                    print(f"  ! scroll {scroll} failed: {exc}")
            out = SHOTS / name
            page.screenshot(path=str(out))
            results.append((name, str(out)))
            print(f"  captured {name}")

        print("[capture] public pages ...")
        shot("01_Homepage.png", "/", wait_ms=1400)
        shot("02_Login.png", "/login")
        shot("03_Signup.png", "/signup")

        print("[capture] guest session ...")
        page.goto(BASE + "/guest", wait_until="load")
        page.wait_for_timeout(1200)
        page.screenshot(path=str(SHOTS / "04_Guest_Access.png"))
        results.append(("04_Guest_Access.png", str(SHOTS / "04_Guest_Access.png")))
        print("  captured 04_Guest_Access.png")

        shot("05_Dashboard.png", "/dashboard", wait_ms=2200)
        shot("06_Equipment_Monitoring.png", "/equipment?id=MOTOR-001", wait_ms=1200)
        shot("07_Sensor_Monitoring.png", "/sensors?id=MOTOR-001", wait_ms=2600)
        shot("08_Dataset_Overview.png", "/dataset", wait_ms=1100)
        shot("09_Data_Preprocessing.png", "/preprocessing", wait_ms=1300)

        print("[capture] model pages ...")
        shot("10_Model_Training.png", "/evaluation",
             scroll="text=Model training output", wait_ms=1200)
        shot("11_Model_Comparison.png", "/evaluation",
             scroll="text=Model comparison", wait_ms=900)
        shot("12_Model_Evaluation.png", "/evaluation", wait_ms=1400)

        print("[capture] simulation scenarios ...")
        shot("13_Virtual_Simulation.png", "/simulation", wait_ms=1600)

        def run_scenario(key: str, wait_ms: int, name: str) -> None:
            page.goto(BASE + "/simulation", wait_until="load")
            page.wait_for_timeout(700)
            page.select_option("#simMachine", "MOTOR-001")
            page.select_option("#simScenario", key)
            page.click(f'[data-action="start"]')
            page.wait_for_timeout(wait_ms)
            page.screenshot(path=str(SHOTS / name))
            results.append((name, str(SHOTS / name)))
            print(f"  captured {name} (scenario={key})")

        run_scenario("normal", 5200, "14_Normal_Scenario.png")
        run_scenario("overheating", 6500, "15_Overheating_Scenario.png")
        run_scenario("vibration", 8000, "16_Vibration_Scenario.png")
        run_scenario("current_fluctuation", 6500, "17_Current_Fluctuation.png")

        print("[capture] failure prediction ...")
        page.goto(BASE + "/prediction", wait_until="load")
        page.wait_for_timeout(800)
        page.click("#sampleFailure")
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "18_Failure_Prediction.png"))
        results.append(("18_Failure_Prediction.png", str(SHOTS / "18_Failure_Prediction.png")))
        page.click("#predictBtn")
        page.wait_for_selector("#resultBody", state="visible", timeout=15000)
        page.wait_for_timeout(700)
        page.screenshot(path=str(SHOTS / "19_Prediction_Result.png"))
        results.append(("19_Prediction_Result.png", str(SHOTS / "19_Prediction_Result.png")))
        print("  captured 18 + 19")

        print("[capture] alerts ...")
        # make sure a fresh failure-risk run produced alerts
        def has_failure_alert() -> bool:
            alerts = api("/api/alerts")["alerts"]
            return any(a["alert_type"] == "model_prediction" for a in alerts)
        if not wait_until(has_failure_alert, timeout_s=20, interval_s=2):
            api("/api/sensor-data", {"equipment_id": "MOTOR-001", "temperature": 31.2,
                                     "process_temperature": 41.5, "vibration": 9.1,
                                     "current": 33, "rotational_speed": 1240,
                                     "torque": 70, "tool_wear": 245, "type": "L"})
        shot("20_Alert_Management.png", "/alerts", wait_ms=1200)
        shot("21_Maintenance_Recommendation.png", "/maintenance", wait_ms=1100)

        print("[capture] trends + figures ...")
        shot("22_Sensor_Trends.png", "/sensors?id=MOTOR-001", wait_ms=3000)
        shot("23_Confusion_Matrix.png", "/evaluation",
             scroll="img[alt='Confusion matrix']", wait_ms=1100)
        shot("24_Feature_Importance.png", "/model",
             scroll="img[alt='Feature importance']", wait_ms=1100)

        print("[capture] reports + account ...")
        shot("25_Reports.png", "/reports", wait_ms=1500)
        shot("26_Profile.png", "/profile", wait_ms=900)
        shot("27_Settings.png", "/settings", wait_ms=900)

        browser.close()

    print("\n=== capture summary ===")
    expected = [f"{i:02d}_{n}.png" for i, n in enumerate([
        "Homepage", "Login", "Signup", "Guest_Access", "Dashboard",
        "Equipment_Monitoring", "Sensor_Monitoring", "Dataset_Overview",
        "Data_Preprocessing", "Model_Training", "Model_Comparison",
        "Model_Evaluation", "Virtual_Simulation", "Normal_Scenario",
        "Overheating_Scenario", "Vibration_Scenario", "Current_Fluctuation",
        "Failure_Prediction", "Prediction_Result", "Alert_Management",
        "Maintenance_Recommendation", "Sensor_Trends", "Confusion_Matrix",
        "Feature_Importance", "Reports", "Profile", "Settings"], start=1)]
    got = {r[0] for r in results}
    missing = [e for e in expected if e not in got]
    print(f"captured {len(results)}/27")
    if missing:
        print("MISSING:", missing)
    else:
        print("All 27 screenshots captured successfully.")


if __name__ == "__main__":
    main()

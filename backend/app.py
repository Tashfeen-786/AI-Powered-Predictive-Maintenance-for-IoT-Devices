"""Flask application factory for the AI-Powered Predictive Maintenance system.

Wires: templates/static, auth, pages, REST API, SQLite, the trained model,
the virtual IoT simulator and the MQTT-style transport bus.

Run:  python -m backend.app        (default http://localhost:5000)
"""
from __future__ import annotations

import atexit
import logging
import sys
from pathlib import Path

# Allow `python backend/app.py` style invocation as well
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "backend"  # type: ignore[assignment]

from flask import Flask, jsonify, request

from backend.config import Config
from backend.api import api_bp, bus_subscriber, ingest_reading, _last_result
from backend.auth import auth_bp, validate_csrf
from backend.pages import pages_bp
from src.mqtt.bus import get_bus
from src.simulation.engine import get_simulation_engine
from src.sensors.virtual_sensors import EQUIPMENT_PROFILES
from src.utils import database as db
from src.utils import paths

log = logging.getLogger("pd-iot.app")


def seed_equipment() -> None:
    """Register the six demonstration equipment units (idempotent)."""
    if db.query_one("SELECT id FROM equipment LIMIT 1"):
        return
    for p in EQUIPMENT_PROFILES:
        db.execute(
            "INSERT INTO equipment (id, name, kind, location, profile_json, "
            "created_at) VALUES (?,?,?,?,?,?)",
            (p.equipment_id, p.name, p.kind, p.location,
             db.dumps(p.to_dict()), db.now_iso()))
    log.info("Seeded %d demonstration equipment units", len(EQUIPMENT_PROFILES))


def make_sim_tick():
    """Wire simulator -> MQTT-style bus -> subscriber -> model -> DB/alerts."""

    def tick(equipment_id: str, reading: dict, payload: dict) -> dict | None:
        get_bus().publish(
            f"iot/{equipment_id}/telemetry",
            {"equipment_id": equipment_id, "reading": payload,
             "simulated": True, "ts": db.now_iso()})
        # local fallback bus is synchronous -> result is already computed;
        # with a real broker the summary may lag one tick (documented)
        return _last_result.get(equipment_id)

    return tick


def create_app(config_object: type[Config] = Config) -> Flask:
    paths.ensure_dirs()
    app = Flask(
        __name__,
        template_folder=str(paths.TEMPLATES_DIR),
        static_folder=str(paths.STATIC_DIR),
    )
    app.config.from_object(config_object)
    app.config["JSON_SORT_KEYS"] = False

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")

    # ------------------------------------------------------------- database
    db.init_db()
    seed_equipment()

    # ------------------------------------------------------------- blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)

    # ---------------------------------------------------- global template ctx
    @app.context_processor
    def inject_globals():
        from backend.auth import current_user, generate_csrf
        from backend import helpers
        return {
            "user": current_user(),
            "csrf_token": generate_csrf(),
            "alert_stats": helpers.alert_stats(),
            "is_guest": bool(__import__("flask").session.get("guest")),
        }

    # -------------------------------------------------- request safeguards
    @app.before_request
    def _guard():
        if request.method == "POST" and not request.path.startswith("/api/"):
            if not validate_csrf():
                return jsonify({"status": "error",
                                "error": "CSRF token missing/invalid",
                                "code": "csrf"}), 400

    # -------------------------------------------------------------- errors
    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return jsonify({"status": "error", "error": "Endpoint not found",
                            "code": "not_found"}), 404
        from flask import render_template
        from backend.auth import current_user, generate_csrf
        return render_template("404.html", user=current_user(),
                               csrf_token=generate_csrf(),
                               alert_stats={"new": 0, "total": 0},
                               is_guest=bool(
                                   __import__("flask").session.get("guest")),
                               page="404"), 404

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({"status": "error",
                        "error": "Request body too large (max 64 KB)",
                        "code": "payload_too_large"}), 413

    @app.errorhandler(500)
    def server_error(e):
        log.exception("Unhandled server error")
        if request.path.startswith("/api/"):
            return jsonify({"status": "error",
                            "error": "Internal server error", "code": "internal"}), 500
        from flask import render_template
        from backend.auth import current_user, generate_csrf
        return render_template("500.html", user=current_user(),
                               csrf_token=generate_csrf(),
                               alert_stats={"new": 0, "total": 0},
                               page="500"), 500

    # ------------------------------------------- model + sim + bus startup
    try:
        from src.prediction.engine import get_engine
        get_engine().load()
        log.info("Trained model loaded successfully")
    except Exception as exc:
        log.warning("Model not loaded at startup: %s", exc)

    bus = get_bus()
    bus.subscribe("iot/", bus_subscriber)
    log.info("Message bus mode: %s", bus.status().get("mode"))

    sim = get_simulation_engine(on_tick=make_sim_tick())
    sim.set_interval(config_object.SIM_INTERVAL_S)
    sim.start_thread()
    log.info("Virtual IoT simulator thread started (interval=%.2fs)",
             sim.interval_s)

    atexit.register(sim.shutdown)

    return app


def main() -> None:
    app = create_app()
    host, port = Config.HOST, Config.PORT
    print("=" * 64)
    print(" AI-Powered Predictive Maintenance System for IoT Devices")
    print(f" Local website : http://localhost:{port}/")
    print(f" API health    : http://localhost:{port}/api/health")
    print(" Guest access  : click 'Continue as Guest' on the login page")
    print(" Mode          : virtual simulation (no physical hardware)")
    print("=" * 64)
    # NOTE: Flask's development server is for local demonstration only.
    # For production use a WSGI server (gunicorn/uwsgi) - see docs/deployment.md
    app.run(host=host, port=port, debug=Config.DEBUG, threaded=True)


if __name__ == "__main__":
    main()

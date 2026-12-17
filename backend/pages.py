"""HTML page routes for the complete website (22 pages)."""
from __future__ import annotations

import json
from pathlib import Path

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, send_from_directory, url_for)

from backend import helpers
from backend.auth import current_user, generate_csrf, is_guest, require_login
from backend.config import Config
from src.utils import database as db
from src.utils import paths
from src.utils.constants import DATASET, RISK_BANDS, SENSOR_THRESHOLDS

pages_bp = Blueprint("pages", __name__)


def _base_ctx(**extra) -> dict:
    risk_info = (helpers.artifacts()["model_card"]
                 .get("risk_band_derivation", {}))
    ctx = {
        "user": current_user(),
        "csrf_token": generate_csrf(),
        "alert_stats": helpers.alert_stats(),
        "dataset": DATASET,
        "risk_bands": RISK_BANDS,
        "risk_info": risk_info,
        "thresholds": SENSOR_THRESHOLDS,
        "is_guest": is_guest(),
    }
    ctx.update(extra)
    return ctx


# =============================================================== public site
@pages_bp.route("/")
def index():
    art = helpers.artifacts()
    metrics = art["metrics"].get("models", {}).get(
        art["metrics"].get("selected", ""), {})
    return render_template("index.html", **_base_ctx(
        metrics=metrics, selected=art["metrics"].get("selected", "-"),
        inspection=art["inspection"], figures=helpers.figure_names(),
    ))


# ============================================================ auth-required
@pages_bp.route("/dashboard")
@require_login
def dashboard():
    eq = helpers.equipment_overview()
    art = helpers.artifacts()
    sim = helpers.sim_status(history_points=40)
    metrics = art["metrics"].get("models", {}).get(
        art["metrics"].get("selected", ""), {})
    return render_template("dashboard.html", **_base_ctx(
        page="dashboard", equipment=eq, risk_dist=helpers.risk_distribution(eq),
        pred_stats=helpers.prediction_stats(), alerts=helpers.alert_stats(),
        recent_alerts=db.query(
            "SELECT * FROM alerts ORDER BY created_at DESC LIMIT 5"),
        recent_readings=helpers.recent_readings(8), metrics=metrics,
        selected_model=art["metrics"].get("selected", "-"), sim=sim,
        inspection=art["inspection"], figures=helpers.figure_names(),
    ))


@pages_bp.route("/equipment")
@require_login
def equipment():
    eq = helpers.equipment_overview()
    selected_id = request.args.get("id") or (eq[0]["id"] if eq else None)
    selected = next((e for e in eq if e["id"] == selected_id), None)
    history = db.query(
        "SELECT * FROM predictions WHERE equipment_id=? ORDER BY ts DESC LIMIT 20",
        (selected_id,)) if selected_id else []
    alerts = db.query(
        "SELECT * FROM alerts WHERE equipment_id=? ORDER BY created_at DESC LIMIT 10",
        (selected_id,)) if selected_id else []
    return render_template("equipment.html", **_base_ctx(
        page="equipment", equipment=eq, selected=selected,
        pred_history=history, equip_alerts=alerts,
    ))


@pages_bp.route("/sensors")
@require_login
def sensors():
    eq = helpers.equipment_overview()
    selected_id = request.args.get("id") or (eq[0]["id"] if eq else None)
    return render_template("sensors.html", **_base_ctx(
        page="sensors", equipment=eq, selected_id=selected_id,
    ))


@pages_bp.route("/simulation")
@require_login
def simulation():
    eq = helpers.equipment_overview()
    return render_template("simulation.html", **_base_ctx(
        page="simulation", equipment=eq,
    ))


@pages_bp.route("/historical")
@require_login
def historical():
    readings = db.query(
        "SELECT * FROM sensor_readings ORDER BY ts DESC LIMIT 60")
    preds = db.query("SELECT * FROM predictions ORDER BY ts DESC LIMIT 40")
    return render_template("historical.html", **_base_ctx(
        page="historical", readings=readings, predictions=preds,
        sample_rows=helpers.sample_dataset_rows(18),
    ))


@pages_bp.route("/dataset")
@require_login
def dataset():
    art = helpers.artifacts()
    return render_template("dataset.html", **_base_ctx(
        page="dataset", inspection=art["inspection"],
    ))


@pages_bp.route("/preprocessing")
@require_login
def preprocessing():
    art = helpers.artifacts()
    return render_template("preprocessing.html", **_base_ctx(
        page="preprocessing", cleaning=art["cleaning"],
        figures=[f for f in helpers.figure_names()
                 if f.startswith(("01_", "02_", "03_"))],
        feature_order=art["model_card"].get("features", {}).get("order", []),
        derived=art["model_card"].get("features", {}).get("derived", {}),
    ))


@pages_bp.route("/model")
@require_login
def model_info():
    art = helpers.artifacts()
    return render_template("model.html", **_base_ctx(
        page="model", card=art["model_card"], importance=art["importance"],
        figures=[f for f in helpers.figure_names() if f.startswith("07_")],
    ))


@pages_bp.route("/evaluation")
@require_login
def evaluation():
    art = helpers.artifacts()
    return render_template("evaluation.html", **_base_ctx(
        page="evaluation", metrics=art["metrics"], comparison=art["comparison"],
        card=art["model_card"], training_log=art["training_log"],
        figures=[f for f in helpers.figure_names()
                 if f[:2] in ("04", "05", "06", "08")],
    ))


@pages_bp.route("/prediction")
@require_login
def prediction():
    art = helpers.artifacts()
    eq = helpers.equipment_overview()
    return render_template("prediction.html", **_base_ctx(
        page="prediction", equipment=eq, card=art["model_card"],
        selected_id=request.args.get("id"),
        samples=helpers.sample_readings(),
        metrics=art["metrics"].get("models", {}).get(
            art["metrics"].get("selected", ""), {}),
    ))


@pages_bp.route("/results")
@require_login
def results():
    preds = db.query("SELECT * FROM predictions ORDER BY ts DESC LIMIT 100")
    stats = helpers.prediction_stats()
    return render_template("results.html", **_base_ctx(
        page="results", predictions=preds, stats=stats,
    ))


@pages_bp.route("/alerts")
@require_login
def alerts():
    status = request.args.get("status") or None
    severity = request.args.get("severity") or None
    from src.alerts.manager import list_alerts
    rows = list_alerts(status=status, severity=severity, limit=150)
    return render_template("alerts.html", **_base_ctx(
        page="alerts", alerts=rows, filter_status=status or "all",
        filter_severity=severity or "all",
    ))


@pages_bp.route("/maintenance")
@require_login
def maintenance():
    from src.alerts.manager import list_alerts
    active = [a for a in list_alerts(status="new", limit=100)]
    rules = [
        ("Temperature ≥ 28.5 °C", "Review cooling / ventilation"),
        ("Temperature ≥ 30.0 °C", "Critical: inspect thermal condition"),
        ("Vibration ≥ 4.5 mm/s", "Inspect bearings and alignment"),
        ("Vibration ≥ 7.0 mm/s", "Critical: mechanical inspection"),
        ("Current deviation ≥ 30 %", "Check electrical supply and load"),
        ("Tool wear ≥ 200 min", "Plan tool replacement"),
        ("Model predicts failure", "Schedule equipment inspection"),
    ]
    return render_template("maintenance.html", **_base_ctx(
        page="maintenance", active=active, rules=rules,
    ))


@pages_bp.route("/equipment-history")
@require_login
def equipment_history():
    eq = helpers.equipment_overview()
    selected_id = request.args.get("id") or (eq[0]["id"] if eq else None)
    readings = db.query(
        "SELECT * FROM sensor_readings WHERE equipment_id=? ORDER BY ts DESC "
        "LIMIT 60", (selected_id,)) if selected_id else []
    preds = db.query(
        "SELECT * FROM predictions WHERE equipment_id=? ORDER BY ts DESC LIMIT 60",
        (selected_id,)) if selected_id else []
    alerts = db.query(
        "SELECT * FROM alerts WHERE equipment_id=? ORDER BY created_at DESC LIMIT 40",
        (selected_id,)) if selected_id else []
    return render_template("equipment_history.html", **_base_ctx(
        page="equipment-history", equipment=eq, selected_id=selected_id,
        readings=readings, predictions=preds, equip_alerts=alerts,
    ))


@pages_bp.route("/reports")
@require_login
def reports():
    eq = helpers.equipment_overview()
    art = helpers.artifacts()
    pred_stats = helpers.prediction_stats()
    alert_s = helpers.alert_stats()
    figs = helpers.figure_names()
    return render_template("reports.html", **_base_ctx(
        page="reports", equipment=eq, pred_stats=pred_stats,
        alert_stats=alert_s, metrics=art["metrics"],
        risk_dist=helpers.risk_distribution(eq),
        selected=art["metrics"].get("selected", "-"),
        figures=[f for f in figs if f.startswith(("09_", "10_"))],
        all_figures=figs,
    ))


# ================================================================== account
@pages_bp.route("/profile")
@require_login
def profile():
    user = current_user()
    preds = helpers.prediction_stats()
    return render_template("profile.html", **_base_ctx(
        page="profile", account=user, pred_stats=preds,
    ))


@pages_bp.route("/settings", methods=["GET", "POST"])
@require_login
def settings():
    user = current_user()
    if request.method == "POST":
        if is_guest():
            flash("Guest sessions cannot modify account settings. Create a free "
                  "account to change your name, password or preferences.", "warning")
            return redirect(url_for("pages.settings"))
        if not validate_form_csrf():
            flash("Invalid or missing CSRF token - please retry.", "error")
            return redirect(url_for("pages.settings"))
        action = request.form.get("action")
        if action == "profile":
            name = (request.form.get("display_name") or "").strip()
            if not name:
                flash("Display name cannot be empty.", "error")
            else:
                db.execute("UPDATE users SET display_name=? WHERE id=?",
                           (name, user["id"]))
                flash("Display name updated.", "success")
        elif action == "password":
            from backend.auth import hash_password, verify_password
            current = request.form.get("current_password") or ""
            new = request.form.get("new_password") or ""
            row = db.query_one("SELECT password_hash FROM users WHERE id=?",
                               (user["id"],))
            if not verify_password(current, row["password_hash"]):
                flash("Current password is incorrect.", "error")
            elif len(new) < 6:
                flash("New password must be at least 6 characters.", "error")
            else:
                db.execute("UPDATE users SET password_hash=? WHERE id=?",
                           (hash_password(new), user["id"]))
                flash("Password changed successfully.", "success")
        elif action == "prefs":
            prefs = json.loads(user.get("prefs_json") or "{}")
            prefs["alert_email"] = request.form.get("alert_email") == "on"
            prefs["show_sim_on_dashboard"] = request.form.get("show_sim") == "on"
            prefs["theme"] = request.form.get("theme") or "industrial-dark"
            db.execute("UPDATE users SET prefs_json=? WHERE id=?",
                       (json.dumps(prefs), user["id"]))
            flash("Preferences saved.", "success")
        return redirect(url_for("pages.settings"))

    prefs = json.loads((user or {}).get("prefs_json") or "{}") if not is_guest() else {}
    return render_template("settings.html", **_base_ctx(
        page="settings", account=user, prefs=prefs,
        auth_status=Config.auth_status(),
    ))


def validate_form_csrf() -> bool:
    from backend.auth import validate_csrf
    return validate_csrf()


# ===================================================================== misc
@pages_bp.route("/help")
def help_page():
    return render_template("help.html", **_base_ctx(page="help"))


@pages_bp.route("/figures/<path:name>")
def figure(name: str):
    """Serve generated analysis figures from outputs/."""
    safe = Path(name).name
    return send_from_directory(paths.OUTPUTS_DIR, safe)

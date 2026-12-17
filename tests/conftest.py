"""Shared pytest fixtures: isolated database + seeded equipment + fresh engine."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture()
def app(tmp_path, monkeypatch):
    """Flask app bound to a temporary database file."""
    from src.utils import paths
    monkeypatch.setattr(paths, "DB_PATH", tmp_path / "test_app.db")
    monkeypatch.setattr(paths, "PIPELINE_PATH", paths.MODELS_DIR / "failure_prediction_pipeline.joblib")

    from src.utils import database as db
    db.init_db()

    from backend.app import seed_equipment
    seed_equipment()

    from backend.app import create_app
    application = create_app()
    application.config["TESTING"] = True
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def _reset_singletons():
    from src.prediction.engine import PredictionEngine
    from src.simulation.engine import reset_simulation_engine
    from src.mqtt.bus import reset_bus
    PredictionEngine.reset_instance()
    yield
    PredictionEngine.reset_instance()
    reset_simulation_engine()
    reset_bus()

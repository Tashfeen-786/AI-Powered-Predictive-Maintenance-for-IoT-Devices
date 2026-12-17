"""Machine-learning tests: persistence, model card, prediction outputs."""
import json

import joblib
import numpy as np
import pytest

from src.evaluation.metrics import compute_metrics
from src.prediction.engine import PredictionEngine, PredictionInputError, validate_readings
from src.utils import paths
from src.utils.constants import MODEL_FEATURES, NUMERIC_FEATURES


@pytest.fixture(scope="module")
def engine():
    assert paths.PIPELINE_PATH.exists(), "model missing - run python -m src.training.train"
    e = PredictionEngine.instance()
    e.load()
    return e


def test_artifacts_exist():
    for p in [paths.PIPELINE_PATH, paths.BASELINE_MODEL_PATH, paths.MODEL_CARD_PATH,
              paths.METRICS_PATH, paths.COMPARISON_PATH, paths.IMPORTANCE_PATH,
              paths.TRAINING_CONTEXT_PATH]:
        assert p.exists(), f"missing artifact: {p.name}"


def test_pipeline_roundtrip(engine):
    pipe = joblib.load(paths.PIPELINE_PATH)
    import pandas as pd
    df = pd.DataFrame([{
        "air_temperature_k": 300.0, "process_temperature_k": 310.0,
        "process_air_delta_k": 10.0, "rotational_speed_rpm": 1500.0,
        "torque_nm": 40.0, "tool_wear_min": 100.0,
        "mechanical_power_kw": 6.3, "type": "L"}], columns=MODEL_FEATURES)
    proba = pipe.predict_proba(df)
    assert proba.shape == (1, 2)
    assert 0.0 <= proba[0, 1] <= 1.0


def test_model_card_fields(engine):
    card = engine.model_card
    assert card["model_version"] == "1.0.0"
    assert card["features"]["order"] == MODEL_FEATURES
    assert card["label_mapping"] == {"0": "No failure predicted",
                                     "1": "Failure predicted"}
    assert card["decision_threshold"] == 0.5
    assert "split_strategy" in card and "leakage_controls" in card["split_strategy"]
    assert card["dataset"]["license"].startswith("CC BY")


def test_prediction_normal_path(engine):
    res = engine.predict({"temperature": 25.5, "process_temperature": 35.5,
                          "rotational_speed": 1500, "torque": 35,
                          "tool_wear": 60, "type": "L",
                          "vibration": 1.2, "current": 14.0, "humidity": 45},
                         equipment_id="TEST-001", source="manual")
    assert res["status"] == "success"
    assert res["prediction"] in ("No failure predicted", "Failure predicted")
    assert 0.0 <= res["score"] <= 1.0
    assert res["risk_level"] in ("Normal", "Warning", "High risk")
    assert res["model"]["algorithm"] == "Random Forest"
    assert res["disclaimer"]


def test_prediction_failure_path(engine):
    res = engine.predict({"temperature": 29.5, "process_temperature": 40.5,
                          "rotational_speed": 1230, "torque": 68,
                          "tool_wear": 245, "type": "L"},
                         equipment_id="TEST-002", source="manual")
    assert res["prediction_class"] == 1
    assert res["score"] >= 0.5
    assert res["risk_key"] in ("warning", "high")


def test_prediction_is_model_driven_not_constant(engine):
    normal = engine.predict({"temperature": 24.0, "process_temperature": 34.0,
                             "rotational_speed": 1500, "torque": 30,
                             "tool_wear": 10, "type": "L"})
    failure = engine.predict({"temperature": 29.5, "process_temperature": 41.0,
                              "rotational_speed": 1220, "torque": 70,
                              "tool_wear": 250, "type": "L"})
    assert normal["score"] != failure["score"]
    assert normal["score"] < failure["score"]


def test_validation_errors():
    with pytest.raises(PredictionInputError):
        validate_readings("not a dict")
    with pytest.raises(PredictionInputError):
        validate_readings({})
    with pytest.raises(PredictionInputError, match="temperature"):
        validate_readings({"vibration": 1.0})
    with pytest.raises(PredictionInputError, match="must be a number"):
        validate_readings({"temperature": "hot"})
    with pytest.raises(PredictionInputError, match="plausible sensor range"):
        validate_readings({"temperature": 9999})
    with pytest.raises(PredictionInputError, match="Too many fields"):
        validate_readings({f"f{i}": i for i in range(70)})


def test_compute_metrics_known_values():
    y_true = [0, 0, 1, 1, 0, 1]
    y_pred = [0, 1, 1, 1, 0, 0]
    y_score = [0.1, 0.6, 0.9, 0.7, 0.2, 0.3]
    m = compute_metrics(y_true, y_pred, y_score)
    assert m["confusion_matrix"] == {"tn": 2, "fp": 1, "fn": 1, "tp": 2}
    assert m["recall_failure"] == pytest.approx(0.6667, abs=1e-3)
    assert m["precision_failure"] == pytest.approx(0.6667, abs=1e-3)
    assert 0 < m["roc_auc"] <= 1


def test_metrics_json_consistency():
    metrics = json.loads(paths.METRICS_PATH.read_text())
    assert metrics["selected"] == "Random Forest"
    for name, m in metrics["models"].items():
        assert set(["accuracy", "recall_failure", "f1_failure",
                    "roc_auc", "pr_auc"]).issubset(m)
        cm = m["confusion_matrix"]
        assert cm["tn"] + cm["fp"] + cm["fn"] + cm["tp"] == m["n_samples"] == 2000

"""Real inference pipeline: sensor readings -> trained model -> risk band.

The engine loads the exact sklearn Pipeline saved at training time
(preprocessing + classifier), validates input, builds features with the
training context, and returns a structured result. Predictions are always
produced by the trained model - nothing is hardcoded.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Any

import joblib

from src.feature_engineering.features import build_inference_row
from src.utils import paths
from src.utils.constants import (
    INPUT_RANGES,
    LABELS,
    MODEL_VERSION,
    RISK_BANDS,
)


class PredictionInputError(ValueError):
    """Raised for invalid / unusable prediction input (safe to show to users)."""


def _risk_from_score(score: float, bands: list[dict]) -> tuple[str, str]:
    for band in bands:
        if band["min"] <= score < band["max"] or (band["max"] == 1.0 and score >= band["min"]):
            return band["level"], band["key"]
    return "Normal", "normal"


def validate_readings(readings: Any) -> dict:
    """Validate a raw payload. Raises PredictionInputError with a clear message."""
    if not isinstance(readings, dict):
        raise PredictionInputError("Request body must be a JSON object of sensor readings")
    if len(readings) == 0:
        raise PredictionInputError("No sensor readings supplied")
    if len(readings) > 60:
        raise PredictionInputError("Too many fields in payload (max 60)")

    unknown = set(readings) - set(INPUT_RANGES) - {"type", "equipment_id", "scenario", "notes"}
    # unknown keys are ignored with a warning rather than an error (lenient API)
    normalized: dict[str, Any] = {}
    for key, value in readings.items():
        if key in ("equipment_id", "scenario", "notes"):
            continue
        if key == "type":
            normalized["type"] = str(value).upper()
            continue
        if key not in INPUT_RANGES:
            continue
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise PredictionInputError(
                f"Field '{key}' must be a number, got {type(value).__name__}"
            )
        lo, hi = INPUT_RANGES[key]
        if value < lo or value > hi:
            raise PredictionInputError(
                f"Field '{key}'={value} outside plausible sensor range "
                f"[{lo}, {hi}]"
            )
        normalized[key] = float(value)

    if "temperature" not in normalized:
        raise PredictionInputError(
            "Missing required field 'temperature' (°C). Example payload: "
            '{"temperature": 25.5, "vibration": 1.2, "current": 14.0}'
        )
    return normalized


class PredictionEngine:
    """Thread-safe singleton wrapper around the trained pipeline."""

    _instance: "PredictionEngine | None" = None
    _lock = threading.Lock()

    def __init__(self, pipeline_path=None, model_card_path=None, context_path=None):
        self.pipeline_path = pipeline_path or paths.PIPELINE_PATH
        self.model_card_path = model_card_path or paths.MODEL_CARD_PATH
        self.context_path = context_path or paths.TRAINING_CONTEXT_PATH
        self._pipeline = None
        self._model_card: dict | None = None
        self._context: dict | None = None

    @classmethod
    def instance(cls) -> "PredictionEngine":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        with cls._lock:
            cls._instance = None

    # ------------------------------------------------------------------ load
    def load(self, force: bool = False) -> None:
        if self._pipeline is not None and not force:
            return
        if not self.pipeline_path.exists():
            raise FileNotFoundError(
                "Trained model not found. Run: python -m src.training.train"
            )
        self._pipeline = joblib.load(self.pipeline_path)
        self._model_card = json.loads(self.model_card_path.read_text())
        self._context = json.loads(self.context_path.read_text())

    @property
    def loaded(self) -> bool:
        return self._pipeline is not None

    @property
    def model_card(self) -> dict:
        self.load()
        return self._model_card

    def model_info(self) -> dict:
        card = self.model_card
        return {
            "model_name": card["model_name"],
            "model_version": card["model_version"],
            "algorithm": card["algorithm"],
            "baseline_algorithm": card.get("baseline_algorithm"),
            "trained_at_utc": card["trained_at_utc"],
            "dataset": card["dataset"],
            "features": card["features"]["order"],
            "label_mapping": card["label_mapping"],
            "decision_threshold": card["decision_threshold"],
            "risk_bands": card["risk_bands"],
            "risk_band_derivation": card["risk_band_derivation"],
            "test_metrics": card["test_metrics"].get(card["algorithm"]),
            "inference": card["inference"],
            "limitations": card["limitations"],
        }

    # --------------------------------------------------------------- predict
    def predict(self, readings: dict, equipment_id: str | None = None,
                source: str = "manual") -> dict:
        """Run a genuine model prediction on validated sensor readings."""
        self.load()
        normalized = validate_readings(readings)
        frame, warnings = build_inference_row(normalized, self._context)

        proba = float(self._pipeline.predict_proba(frame)[0, 1])
        cls = int(proba >= self._model_card["decision_threshold"])
        bands = self._model_card.get("risk_bands", RISK_BANDS)
        # prefer data-driven band edges derived at training time
        derivation = self._model_card.get("risk_band_derivation", {})
        if "warning_min" in derivation and "high_min" in derivation:
            bands = [
                {"level": "High risk", "key": "high",
                 "min": derivation["high_min"], "max": 1.0},
                {"level": "Warning", "key": "warning",
                 "min": derivation["warning_min"], "max": derivation["high_min"]},
                {"level": "Normal", "key": "normal",
                 "min": 0.0, "max": derivation["warning_min"]},
            ]
        risk_level, risk_key = _risk_from_score(proba, bands)

        result = {
            "status": "success",
            "equipment_id": equipment_id or normalized.get("equipment_id") or "UNASSIGNED",
            "prediction": LABELS[cls],
            "prediction_class": cls,
            "failure": bool(cls),
            "score": round(proba, 4),
            "risk_level": risk_level,
            "risk_key": risk_key,
            "model": {
                "name": self._model_card["model_name"],
                "version": self._model_card["model_version"],
                "algorithm": self._model_card["algorithm"],
                "threshold": self._model_card["decision_threshold"],
            },
            "features_used": frame.iloc[0].to_dict(),
            "input": normalized,
            "warnings": warnings,
            "source": source,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "simulated_input": source in ("simulation", "manual", "sample"),
            "disclaimer": (
                "Model output based on the AI4I 2020 dataset. The score is a "
                "model score, not a calibrated real-world failure probability. "
                "Simulated inputs are synthetic virtual-machine readings."
            ),
        }
        return result


def get_engine() -> PredictionEngine:
    return PredictionEngine.instance()

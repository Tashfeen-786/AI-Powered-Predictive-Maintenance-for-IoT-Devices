"""Central path resolution for the project.

All modules resolve directories from this file so the project runs
identically from any working directory (repo root, tests, scripts).
"""
from pathlib import Path

# .../AI-Predictive-Maintenance-IoT/src/utils/paths.py -> parents[2] == project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SAMPLE_DIR = DATA_DIR / "sample"

MODELS_DIR = PROJECT_ROOT / "models"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"
DOCS_DIR = PROJECT_ROOT / "docs"
REPORTS_DIR = PROJECT_ROOT / "reports"
CONFIG_DIR = PROJECT_ROOT / "config"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
TEMPLATES_DIR = FRONTEND_DIR / "templates"
STATIC_DIR = FRONTEND_DIR / "static"
BACKEND_DIR = PROJECT_ROOT / "backend"

RAW_CSV = RAW_DIR / "ai4i2020.csv"
CLEAN_CSV = PROCESSED_DIR / "ai4i2020_clean.csv"

PIPELINE_PATH = MODELS_DIR / "failure_prediction_pipeline.joblib"
BASELINE_MODEL_PATH = MODELS_DIR / "logistic_regression_baseline.joblib"
MODEL_CARD_PATH = MODELS_DIR / "model_card.json"
METRICS_PATH = MODELS_DIR / "metrics.json"
COMPARISON_PATH = MODELS_DIR / "model_comparison.json"
IMPORTANCE_PATH = MODELS_DIR / "feature_importance.json"
TRAINING_CONTEXT_PATH = MODELS_DIR / "training_context.json"
TRAINING_LOG_PATH = OUTPUTS_DIR / "training_log.txt"
INSPECTION_REPORT_PATH = OUTPUTS_DIR / "dataset_inspection.json"
CLEANING_REPORT_PATH = OUTPUTS_DIR / "cleaning_report.json"

DB_PATH = DATA_DIR / "app_database.db"


def ensure_dirs() -> None:
    """Create every project directory that artifacts are written to."""
    for d in (
        RAW_DIR, PROCESSED_DIR, SAMPLE_DIR, MODELS_DIR, OUTPUTS_DIR,
        SCREENSHOTS_DIR, DOCS_DIR, REPORTS_DIR, CONFIG_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)

"""Backend configuration: .env loading + typed settings.

Secrets are NEVER hardcoded: values come from environment variables or the
local .env file (see .env.example). A random secret key is generated and
stored in data/.secret_key when none is provided (development fallback).
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"


def load_dotenv(path: Path = ENV_FILE) -> None:
    """Minimal .env loader (KEY=VALUE lines, # comments). Does not override
    variables already present in the environment."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv()


def _secret_key() -> str:
    key = os.environ.get("SECRET_KEY", "").strip()
    if key:
        return key
    # Development fallback: persist a generated key so sessions survive restarts
    key_file = PROJECT_ROOT / "data" / ".secret_key"
    key_file.parent.mkdir(exist_ok=True)
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_hex(32)
    key_file.write_text(key)
    return key


class Config:
    SECRET_KEY = _secret_key()
    HOST = os.environ.get("HOST", "0.0.0.0")
    PORT = int(os.environ.get("PORT", "5000"))
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
    MAX_CONTENT_LENGTH = 64 * 1024  # 64 KB request cap (DoS/basic safety)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

    # Simulation
    SIM_INTERVAL_S = float(os.environ.get("SIM_INTERVAL_S", "1.0"))

    # Guest mode
    GUEST_DISPLAY_NAME = os.environ.get("GUEST_DISPLAY_NAME", "Mohammad Tashfeen")

    # Google OAuth - NOT configured unless the user supplies credentials.
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")

    # Email verification - development fallback unless SMTP is configured.
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    MAIL_FROM = os.environ.get("MAIL_FROM", "")

    # MQTT (optional - local fallback bus used when empty)
    MQTT_BROKER_HOST = os.environ.get("MQTT_BROKER_HOST", "")
    MQTT_BROKER_PORT = int(os.environ.get("MQTT_BROKER_PORT", "1883"))

    @classmethod
    def auth_status(cls) -> dict:
        return {
            "google_oauth_configured": bool(cls.GOOGLE_CLIENT_ID and
                                            cls.GOOGLE_CLIENT_SECRET),
            "smtp_configured": bool(cls.SMTP_HOST and cls.SMTP_USER),
        }

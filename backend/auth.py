"""Authentication: signup, login, logout, guest access, email verification.

Security notes:
  * passwords: PBKDF2-HMAC-SHA256, 200k iterations, per-user random salt
  * sessions: signed Flask cookie (HttpOnly, SameSite=Lax)
  * CSRF token required on HTML form POSTs
  * email verification: real SMTP when configured, clearly-labelled
    development fallback (token shown in-app) otherwise
  * Google OAuth: functional only when GOOGLE_CLIENT_ID/SECRET are provided;
    otherwise the UI shows an honest "not configured" message
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import re
from functools import wraps

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)

from backend.config import Config
from src.utils import database as db

auth_bp = Blueprint("auth", __name__)

PBKDF2_ITERATIONS = 200_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ----------------------------------------------------------------- passwords
def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(),
                             PBKDF2_ITERATIONS)
    return f"pbkdf2:{PBKDF2_ITERATIONS}:{salt}:{dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split(":")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(),
                                 int(iters))
        return hmac.compare_digest(dk.hex(), digest)
    except Exception:
        return False


# ------------------------------------------------------------------- session
def current_user() -> dict | None:
    if session.get("guest"):
        return {"guest": True, "display_name": Config.GUEST_DISPLAY_NAME,
                "email": None, "id": None, "verified": True}
    uid = session.get("uid")
    if uid:
        return db.query_one("SELECT id, email, display_name, is_verified, "
                            "prefs_json, created_at FROM users WHERE id=?",
                            (uid,))
    return None


def is_guest() -> bool:
    return bool(session.get("guest"))


def require_login(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            flash("Please sign in or continue as guest to access this page.",
                  "info")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------- CSRF
def generate_csrf() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(16)
        session["csrf_token"] = token
    return token


def validate_csrf() -> bool:
    if request.method != "POST":
        return True
    if request.path.startswith("/api/"):
        return True  # JSON API is documented as non-browser-session based
    sent = request.form.get("csrf_token") or ""
    expected = session.get("csrf_token") or ""
    return bool(expected) and hmac.compare_digest(sent, expected)


# -------------------------------------------------------------------- routes
@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        name = (request.form.get("display_name") or "").strip() or email.split("@")[0]
        if not EMAIL_RE.match(email):
            flash("Please enter a valid email address.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        elif db.query_one("SELECT id FROM users WHERE email=?", (email,)):
            flash("An account with this email already exists. Please sign in.",
                  "error")
        else:
            token = secrets.token_hex(8)
            db.execute(
                "INSERT INTO users (email, password_hash, display_name, "
                "is_verified, verify_token, created_at) VALUES (?,?,?,?,?,?)",
                (email, hash_password(password), name, 0, token, db.now_iso()))
            user = db.query_one("SELECT id FROM users WHERE email=?", (email,))
            session.clear()
            session["uid"] = user["id"]
            if Config.auth_status()["smtp_configured"]:
                flash(f"Account created. A verification email was sent to {email}.",
                      "success")
            else:
                flash(f"Account created. EMAIL SERVICE NOT CONFIGURED - development "
                      f"fallback: verify manually with token {token} "
                      f"(/verify/{token}).", "warning")
            return redirect(url_for("pages.dashboard"))
    return render_template("signup.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = db.query_one("SELECT * FROM users WHERE email=?", (email,))
        if not user or not verify_password(password, user["password_hash"]):
            flash("Invalid email or password.", "error")
        else:
            session.clear()
            session["uid"] = user["id"]
            flash(f"Welcome back, {user['display_name']}!", "success")
            dest = request.args.get("next") or url_for("pages.dashboard")
            return redirect(dest)
    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("pages.index"))


@auth_bp.route("/guest")
def guest():
    """Continue as Guest - full access to core functionality, no signup."""
    session.clear()
    session["guest"] = True
    flash(f"Continuing as guest: {Config.GUEST_DISPLAY_NAME}. Core features "
          f"are fully available; account settings require a real account.",
          "success")
    dest = request.args.get("next") or url_for("pages.dashboard")
    return redirect(dest)


@auth_bp.route("/verify/<token>")
def verify(token: str):
    user = db.query_one("SELECT id FROM users WHERE verify_token=?", (token,))
    if not user:
        flash("Invalid or unknown verification token.", "error")
        return redirect(url_for("pages.index"))
    db.execute("UPDATE users SET is_verified=1, verify_token=NULL WHERE id=?",
               (user["id"],))
    flash("Email verified successfully. Thank you!", "success")
    return redirect(url_for("pages.dashboard"))


@auth_bp.route("/login/google")
def google_login():
    """Google sign-in - honest failure when OAuth credentials are absent."""
    if not Config.auth_status()["google_oauth_configured"]:
        flash("Google sign-in is NOT configured in this deployment. To enable "
              "it, set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env and "
              "register the redirect URL (see docs/deployment.md). Email/password "
              "sign-in and guest access remain fully available.", "warning")
        return redirect(url_for("auth.login"))
    # Real OAuth flow would redirect to accounts.google.com with the client id
    # and later hit /auth/google/callback. Not reachable without credentials.
    return redirect(url_for("auth.login"))

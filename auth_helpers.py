"""
auth_helpers.py – Password hashing & session helpers
Marriage Bureau Management Software | Serenia Tech
"""

import hashlib
import hmac
import os
import secrets
from datetime import datetime
from functools import wraps
from flask import session, redirect, url_for, abort, g, current_app
from database import query, execute


# ── Password helpers ──────────────────────────────────────────────

def hash_password(password: str) -> str:
    """PBKDF2-HMAC-SHA256 password hash with random salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 260_000)
    return f"pbkdf2:sha256:{salt}:{dk.hex()}"


def check_password(stored: str, provided: str) -> bool:
    try:
        _, _, salt, dk_hex = stored.split(":")
        dk = hashlib.pbkdf2_hmac("sha256", provided.encode(), salt.encode(), 260_000)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


# ── Current user ──────────────────────────────────────────────────

def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    if hasattr(g, "_current_user"):
        return g._current_user
    user = query("SELECT * FROM users WHERE id=? AND is_active=1", (user_id,), one=True)
    g._current_user = user
    return user


def is_authenticated():
    return get_current_user() is not None


def is_admin(user=None):
    u = user or get_current_user()
    return u and u["role"] in ("super_admin", "admin")


def is_super_admin(user=None):
    u = user or get_current_user()
    return u and u["role"] == "super_admin"


# ── Decorators ────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not is_authenticated():
            return redirect(url_for("auth_login") + f"?next={url_for(f.__name__, **kwargs)}")
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        u = get_current_user()
        if not u:
            return redirect(url_for("auth_login"))
        if not is_admin(u):
            abort(403)
        return f(*args, **kwargs)
    return decorated


def super_admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        u = get_current_user()
        if not u:
            return redirect(url_for("auth_login"))
        if not is_super_admin(u):
            abort(403)
        return f(*args, **kwargs)
    return decorated

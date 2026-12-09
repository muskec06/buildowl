"""Runtime configuration from environment variables (no secrets in the repository)."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

DEFAULT_DATABASE_URL = "postgresql+asyncpg://buildowl:buildowl@localhost:5432/buildowl"


def database_url() -> str:
    return os.environ.get("BUILDOWL_DATABASE_URL", DEFAULT_DATABASE_URL)


def alembic_ini() -> Path:
    return Path(__file__).resolve().parents[2] / "alembic.ini"


_EPHEMERAL_KEY = secrets.token_urlsafe(48)


def environment() -> str:
    return os.environ.get("BUILDOWL_ENV", "development")


def secret_key() -> str:
    """Signing key for session tokens. Required in production; development falls back to a
    per-process random key (sessions do not survive a restart)."""
    key = os.environ.get("BUILDOWL_SECRET_KEY")
    if key:
        if len(key) < 32:
            raise RuntimeError("BUILDOWL_SECRET_KEY must be at least 32 characters")
        return key
    if environment() == "production":
        raise RuntimeError("BUILDOWL_SECRET_KEY is required in production")
    return _EPHEMERAL_KEY


def cookie_secure() -> bool:
    return os.environ.get("BUILDOWL_COOKIE_SECURE", "1") != "0"

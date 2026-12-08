"""Runtime configuration from environment variables (no secrets in the repository)."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_DATABASE_URL = "postgresql+asyncpg://buildowl:buildowl@localhost:5432/buildowl"


def database_url() -> str:
    return os.environ.get("BUILDOWL_DATABASE_URL", DEFAULT_DATABASE_URL)


def alembic_ini() -> Path:
    return Path(__file__).resolve().parents[2] / "alembic.ini"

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


def version() -> str:
    """Release version: set in the image (BUILDOWL_VERSION), else the package version."""
    from buildowl import __version__

    return os.environ.get("BUILDOWL_VERSION") or __version__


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


def storage_backend() -> str:
    """local (default) | s3 | memory. Provider is chosen in Faz 4 (D-021)."""
    return os.environ.get("BUILDOWL_STORAGE", "local")


def storage_path() -> Path:
    default = Path(__file__).resolve().parents[2] / "data" / "files"
    return Path(os.environ.get("BUILDOWL_STORAGE_PATH", str(default)))


def s3_settings() -> dict[str, str | None]:
    """Credentials come from the standard AWS_* variables or instance roles, never the repo."""
    return {
        "bucket": os.environ.get("BUILDOWL_S3_BUCKET"),
        "endpoint_url": os.environ.get("BUILDOWL_S3_ENDPOINT"),
        "region": os.environ.get("BUILDOWL_S3_REGION"),
    }


def backup_path() -> Path:
    """Where `buildowl backup` writes (compose mounts it at /backups); read by ops checks."""
    default = Path(__file__).resolve().parents[2] / "data" / "backups"
    return Path(os.environ.get("BUILDOWL_BACKUP_PATH", str(default)))


def log_json() -> bool:
    """One JSON object per request on stdout (BUILDOWL_LOG_FORMAT=json; compose sets it)."""
    return os.environ.get("BUILDOWL_LOG_FORMAT", "") == "json"


def max_upload_bytes() -> int:
    return int(os.environ.get("BUILDOWL_MAX_UPLOAD_MB", "25")) * 1024 * 1024


def clamav_address() -> tuple[str, int] | None:
    """Virus scan of uploads (D-168): `BUILDOWL_CLAMAV=host:port` of clamd; empty = off."""
    value = os.environ.get("BUILDOWL_CLAMAV", "").strip()
    if not value:
        return None
    host, _, port = value.rpartition(":")
    if not host or not port.isdigit():
        raise RuntimeError("BUILDOWL_CLAMAV must be host:port")
    return host, int(port)


def public_url() -> str | None:
    """Address users reach the app at (e.g. https://buildowl.example.com); used for links
    that leave the app, such as the OIDC redirect. Unset: taken from the request, which is
    wrong behind a proxy that rewrites Host (e.g. the Vite dev proxy): set it there."""
    url = os.environ.get("BUILDOWL_PUBLIC_URL", "").strip().rstrip("/")
    return url or None


def oidc_settings() -> dict[str, str] | None:
    """OpenID Connect sign-in (D-128): on when issuer and client id are set. The client secret
    comes only from the environment (deploy/.env), never the repository."""
    issuer = os.environ.get("BUILDOWL_OIDC_ISSUER", "").strip().rstrip("/")
    client_id = os.environ.get("BUILDOWL_OIDC_CLIENT_ID", "").strip()
    if not issuer or not client_id:
        return None
    return {
        "issuer": issuer,
        "client_id": client_id,
        "client_secret": os.environ.get("BUILDOWL_OIDC_CLIENT_SECRET", ""),
        "label": os.environ.get("BUILDOWL_OIDC_LABEL", "").strip() or "SSO",
        "allowed_domains": os.environ.get("BUILDOWL_OIDC_ALLOWED_DOMAINS", ""),
        "auto_create": os.environ.get("BUILDOWL_OIDC_AUTO_CREATE", "0"),
        "org_id": os.environ.get("BUILDOWL_OIDC_ORG_ID", "").strip(),
    }


def push_provider() -> str:
    """Push notifications (D-140): `BUILDOWL_PUSH_PROVIDER` ("fake" for tests and e2e; empty:
    off). Real FCM / APNs senders come with the accounts."""
    return os.environ.get("BUILDOWL_PUSH_PROVIDER", "").strip().lower()


def smtp_settings() -> dict[str, str] | None:
    """E-mail notifications (D-130): on when host and sender are set. The password comes only
    from the environment (deploy/.env). `BUILDOWL_SMTP_TLS`: starttls (default), ssl, none."""
    host = os.environ.get("BUILDOWL_SMTP_HOST", "").strip()
    sender = os.environ.get("BUILDOWL_SMTP_FROM", "").strip()
    if not host or not sender:
        return None
    tls = os.environ.get("BUILDOWL_SMTP_TLS", "starttls").strip().lower() or "starttls"
    default_port = {"ssl": "465", "none": "25"}.get(tls, "587")
    return {
        "host": host,
        "port": os.environ.get("BUILDOWL_SMTP_PORT", "").strip() or default_port,
        "user": os.environ.get("BUILDOWL_SMTP_USER", "").strip(),
        "password": os.environ.get("BUILDOWL_SMTP_PASSWORD", ""),
        "from": sender,
        "tls": tls,
    }

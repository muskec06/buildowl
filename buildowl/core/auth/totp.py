"""Time-based one-time passwords (RFC 6238), 30 s steps, ±1 step tolerance.

Users' secrets are stored sealed (core/auth/secretbox.py)."""

from __future__ import annotations

import logging
from datetime import datetime

import pyotp
from pyotp.totp import TOTP

from buildowl.core.auth import secretbox

log = logging.getLogger("buildowl.auth")
ISSUER = "BuildOwl"
PURPOSE = "totp"


def new_secret() -> str:
    return pyotp.random_base32()


def seal(secret: str) -> str:
    return secretbox.seal(secret, PURPOSE)


def unseal(stored: str) -> str:
    return secretbox.unseal(stored, PURPOSE)


def provisioning_uri(secret: str, email: str) -> str:
    return TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER)


def verify(secret: str | None, code: str | None, at: datetime | None = None) -> bool:
    if not secret or not code:
        return False
    code = code.strip().replace(" ", "")
    if not code.isdigit():
        return False
    return TOTP(secret).verify(code, for_time=at, valid_window=1)


def verify_stored(stored: str | None, code: str | None) -> bool:
    """`verify` for a user's sealed secret; an unreadable one accepts no code."""
    if not stored:
        return False
    try:
        return verify(unseal(stored), code)
    except secretbox.Unreadable as exc:
        log.error("one-time password secret cannot be read: %s", exc)
        return False


def current_code(secret: str, at: datetime | None = None) -> str:
    """For tests and the setup screen check."""
    totp = TOTP(secret)
    return totp.at(at) if at is not None else totp.now()

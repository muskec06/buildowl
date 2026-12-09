"""Time-based one-time passwords (RFC 6238), 30 s steps, ±1 step tolerance."""

from __future__ import annotations

from datetime import datetime

import pyotp
from pyotp.totp import TOTP

ISSUER = "BuildOwl"


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    return TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER)


def verify(secret: str | None, code: str | None, at: datetime | None = None) -> bool:
    if not secret or not code:
        return False
    code = code.strip().replace(" ", "")
    if not code.isdigit():
        return False
    return TOTP(secret).verify(code, for_time=at, valid_window=1)


def current_code(secret: str, at: datetime | None = None) -> str:
    """For tests and the setup screen check."""
    totp = TOTP(secret)
    return totp.at(at) if at is not None else totp.now()

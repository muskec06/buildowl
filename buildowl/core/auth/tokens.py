"""Signed session tokens (JWT, HS256) carried in an HttpOnly cookie."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt

from buildowl.core.config import secret_key
from buildowl.core.db import utcnow

COOKIE_NAME = "buildowl_session"
SESSION_TTL = timedelta(hours=12)
RESET_TTL = timedelta(hours=1)
ALGORITHM = "HS256"


class InvalidToken(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class SessionClaims:
    user_id: uuid.UUID
    org_id: uuid.UUID
    version: int
    expires_at: datetime


def issue(
    user_id: uuid.UUID, org_id: uuid.UUID, version: int, now: datetime | None = None,
    *, kind: str = "session", ttl: timedelta = SESSION_TTL,
) -> str:  # fmt: skip
    """`kind` "reset": the link of a password mail. It works once: using it raises the user's
    token version, which the token carries."""
    issued = now or utcnow()
    payload = {
        "sub": str(user_id),
        "org": str(org_id),
        "ver": version,
        "iat": int(issued.timestamp()),
        "exp": int((issued + ttl).timestamp()),
        "typ": kind,
    }
    return jwt.encode(payload, secret_key(), algorithm=ALGORITHM)  # pyright: ignore[reportUnknownMemberType]


def decode(token: str, kind: str = "session") -> SessionClaims:
    try:
        data = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
            token, secret_key(), algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
        if data.get("typ") != kind:
            raise InvalidToken("wrong token type")
        return SessionClaims(
            user_id=uuid.UUID(str(data["sub"])),
            org_id=uuid.UUID(str(data["org"])),
            version=int(data["ver"]),
            expires_at=datetime.fromtimestamp(int(data["exp"]), tz=utcnow().tzinfo),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise InvalidToken(str(exc)) from exc

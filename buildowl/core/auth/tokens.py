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
ALGORITHM = "HS256"


class InvalidToken(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class SessionClaims:
    user_id: uuid.UUID
    org_id: uuid.UUID
    version: int
    expires_at: datetime


def issue(user_id: uuid.UUID, org_id: uuid.UUID, version: int, now: datetime | None = None) -> str:
    issued = now or utcnow()
    payload = {
        "sub": str(user_id),
        "org": str(org_id),
        "ver": version,
        "iat": int(issued.timestamp()),
        "exp": int((issued + SESSION_TTL).timestamp()),
        "typ": "session",
    }
    return jwt.encode(payload, secret_key(), algorithm=ALGORITHM)  # pyright: ignore[reportUnknownMemberType]


def decode(token: str) -> SessionClaims:
    try:
        data = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
            token, secret_key(), algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
        if data.get("typ") != "session":
            raise InvalidToken("wrong token type")
        return SessionClaims(
            user_id=uuid.UUID(str(data["sub"])),
            org_id=uuid.UUID(str(data["org"])),
            version=int(data["ver"]),
            expires_at=datetime.fromtimestamp(int(data["exp"]), tz=utcnow().tzinfo),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise InvalidToken(str(exc)) from exc

"""AuthProvider interface and the local provider (password + optional TOTP).

OIDC (Faz 10) implements the same interface. Every attempt is written to the audit log.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import acting_as, record_event
from buildowl.core.auth import passwords, second_factor
from buildowl.core.db import utcnow
from buildowl.core.models import User

MAX_FAILED_LOGINS = 5
LOCK_DURATION = timedelta(minutes=15)


class AuthFailure(StrEnum):
    INVALID_CREDENTIALS = "invalid_credentials"
    TOTP_REQUIRED = "totp_required"
    INVALID_TOTP = "invalid_totp"
    LOCKED = "locked"


class AuthError(Exception):
    def __init__(self, reason: AuthFailure) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Credentials:
    email: str
    password: str
    otp: str | None = None


class AuthProvider(Protocol):
    async def authenticate(self, session: AsyncSession, credentials: Credentials) -> User: ...


class LocalAuthProvider:
    async def authenticate(self, session: AsyncSession, credentials: Credentials) -> User:
        email = credentials.email.strip().lower()
        user = await session.scalar(select(User).where(func.lower(User.email) == email))
        now = utcnow()
        if user is None or not user.is_active:
            passwords.verify_password(passwords.DUMMY_HASH, credentials.password)
            record_event(
                session, action="login_failed", entity="core_user", entity_id=email,
                org_id=user.org_id if user else None, changes={"reason": "unknown_or_inactive"},
            )  # fmt: skip
            raise AuthError(AuthFailure.INVALID_CREDENTIALS)

        with acting_as(user.id):
            if user.locked_until is not None and user.locked_until > now:
                self._fail(session, user, AuthFailure.LOCKED, count=False)
            if not passwords.verify_password(user.password_hash, credentials.password):
                self._fail(session, user, AuthFailure.INVALID_CREDENTIALS)
            if user.totp_enabled:
                if not credentials.otp:
                    # Correct password: ask for the code without counting a failure.
                    raise AuthError(AuthFailure.TOTP_REQUIRED)
                if not await second_factor.verify(session, user, credentials.otp):
                    self._fail(session, user, AuthFailure.INVALID_TOTP)

            assert user.password_hash is not None
            if passwords.needs_rehash(user.password_hash):
                user.password_hash = passwords.hash_password(credentials.password)
            user.failed_logins = 0
            user.locked_until = None
            user.last_login_at = now
            await session.flush()
            record_event(
                session, action="login", entity="core_user", entity_id=str(user.id),
                org_id=user.org_id, user_id=user.id,
            )  # fmt: skip
        return user

    def _fail(
        self, session: AsyncSession, user: User, reason: AuthFailure, *, count: bool = True
    ) -> None:
        if count:
            user.failed_logins += 1
            if user.failed_logins >= MAX_FAILED_LOGINS:
                user.locked_until = utcnow() + LOCK_DURATION
                user.failed_logins = 0
        record_event(
            session, action="login_failed", entity="core_user", entity_id=str(user.id),
            org_id=user.org_id, user_id=user.id, changes={"reason": reason.value},
        )  # fmt: skip
        raise AuthError(reason)


provider: AuthProvider = LocalAuthProvider()

"""The second step of signing in: a code of the authenticator app, or a recovery code.

Recovery codes are given once when two-step verification is turned on, for the day the phone is
lost. Each works once; only a digest is kept (a code has 80 random bits, so the digest cannot be
turned back into it)."""

from __future__ import annotations

import hashlib
import secrets

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import delete_rows
from buildowl.core.auth import totp
from buildowl.core.db import utcnow
from buildowl.core.models import RecoveryCode, User

COUNT = 10
LENGTH = 16
ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"  # 32 signs, without the look-alikes i, l, o, u
_READ_AS = str.maketrans("ilo", "110")


def _plain(code: str) -> str:
    """As typed from paper: any case, with or without dashes and spaces."""
    return "".join(c for c in code.lower() if c.isalnum()).translate(_READ_AS)


def _digest(plain: str) -> str:
    return hashlib.sha256(f"buildowl-recovery:{plain}".encode()).hexdigest()


async def new_codes(session: AsyncSession, user: User) -> list[str]:
    """Replaces the user's codes; the answer is the only time they can be read."""
    await clear(session, user)
    codes = ["".join(secrets.choice(ALPHABET) for _ in range(LENGTH)) for _ in range(COUNT)]
    session.add_all(
        RecoveryCode(org_id=user.org_id, user_id=user.id, digest=_digest(c)) for c in codes
    )
    await session.flush()
    return ["-".join(c[i : i + 4] for i in range(0, LENGTH, 4)) for c in codes]


async def clear(session: AsyncSession, user: User) -> None:
    await delete_rows(session, select(RecoveryCode).where(RecoveryCode.user_id == user.id))


async def left(session: AsyncSession, user: User) -> int:
    query = select(func.count()).where(
        RecoveryCode.user_id == user.id, RecoveryCode.used_at.is_(None)
    )
    return await session.scalar(query) or 0


async def turn_off(session: AsyncSession, user: User) -> None:
    user.totp_enabled = False
    user.totp_secret = None
    await clear(session, user)


async def verify(session: AsyncSession, user: User, code: str) -> bool:
    """A recovery code is used up by this."""
    if totp.verify_stored(user.totp_secret, code):
        return True
    plain = _plain(code)
    if len(plain) != LENGTH:
        return False
    row = await session.scalar(
        select(RecoveryCode)
        .where(
            RecoveryCode.user_id == user.id, RecoveryCode.digest == _digest(plain),
            RecoveryCode.used_at.is_(None),
        )
        .with_for_update()
    )  # fmt: skip
    if row is None:
        return False
    row.used_at = utcnow()
    await session.flush()
    return True

"""Forgotten password by e-mail (faz-19/02).

On only while mail works and `BUILDOWL_PUBLIC_URL` is set: the link is never built from the
request's Host header. The caller learns nothing about whether an account exists. The token
sits behind `#` in the link, so it reaches neither the web server's log nor a proxy."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import mail
from buildowl.core.audit import acting_as, record_event
from buildowl.core.auth import passwords, tokens
from buildowl.core.config import public_url
from buildowl.core.db import utcnow
from buildowl.core.i18n import translate
from buildowl.core.models import User

RESET = "reset"
MAIL_EVERY = timedelta(minutes=2)  # at most one mail per account in this time


def available() -> bool:
    return mail.active_settings() is not None and public_url() is not None


async def request_reset(session: AsyncSession, email: str) -> bool:
    """Queue the mail; False (for the log and tests only) when nothing was sent. Accounts
    without a password sign in with the company account and get no link."""
    settings, base = mail.active_settings(), public_url()
    if settings is None or base is None:
        return False
    query = select(User).where(func.lower(User.email) == email.strip().lower()).with_for_update()
    user = await session.scalar(query)
    now = utcnow()
    if user is None or not user.is_active or user.password_hash is None:
        return False
    if user.reset_requested_at is not None and now - user.reset_requested_at < MAIL_EVERY:
        return False
    token = tokens.issue(user.id, user.org_id, user.token_version, kind=RESET, ttl=tokens.RESET_TTL)
    lines = [
        translate("mail.reset.body", user.locale), "",
        f"{base}/reset-password#{token}", "",
        translate("mail.reset.ignore", user.locale),
    ]  # fmt: skip
    subject = translate("mail.reset.subject", user.locale)
    with acting_as(user.id):
        user.reset_requested_at = now
        await session.flush()
    mail.enqueue(session, mail.message(settings, user, subject, lines))
    return True


async def reset(session: AsyncSession, token: str, new_password: str) -> None:
    """Set the password of the token's user; ends every session. Two-step verification stays."""
    claims = tokens.decode(token, RESET)
    user = await session.get(User, claims.user_id, with_for_update=True)
    if user is None or not user.is_active or user.token_version != claims.version:
        raise tokens.InvalidToken("used or outdated")
    with acting_as(user.id):
        user.password_hash = passwords.hash_password(new_password)
        user.must_change_password = False
        user.token_version += 1
        user.failed_logins = 0
        user.locked_until = None
        user.reset_requested_at = None
        await session.flush()
        record_event(
            session, action="password_reset", entity="core_user", entity_id=str(user.id),
            org_id=user.org_id, user_id=user.id, changes={"method": "mail"},
        )  # fmt: skip

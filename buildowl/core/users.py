"""User primitives without a permission check (CLI, tests); screens use `core/accounts.py`."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.auth import passwords
from buildowl.core.models import ProjectMember, Role, User, UserRole


class UserExists(ValueError):
    pass


async def _role(session: AsyncSession, org_id: uuid.UUID, code: str) -> Role:
    role = await session.scalar(select(Role).where(Role.org_id == org_id, Role.code == code))
    if role is None:
        raise LookupError(f"role {code!r} not found (run: buildowl seed)")
    return role


async def create_user(
    session: AsyncSession,
    org_id: uuid.UUID,
    *,
    email: str,
    display_name: str,
    password: str,
    org_roles: tuple[str, ...] = (),
    project_roles: tuple[tuple[uuid.UUID, str], ...] = (),
    must_change_password: bool = False,
) -> User:
    email = email.strip()
    taken = await session.scalar(select(User.id).where(func.lower(User.email) == email.lower()))
    if taken is not None:
        raise UserExists(email)
    user = User(
        org_id=org_id,
        email=email,
        display_name=display_name,
        password_hash=passwords.hash_password(password),
        must_change_password=must_change_password,
    )
    session.add(user)
    await session.flush()
    for code in org_roles:
        role = await _role(session, org_id, code)
        session.add(UserRole(org_id=org_id, user_id=user.id, role_id=role.id))
    for project_id, code in project_roles:
        role = await _role(session, org_id, code)
        session.add(
            ProjectMember(org_id=org_id, project_id=project_id, user_id=user.id, role_id=role.id)
        )
    await session.flush()
    return user


async def display_names(
    session: AsyncSession, org_id: uuid.UUID, ids: Iterable[uuid.UUID | None]
) -> dict[uuid.UUID | None, str]:
    """Names of the given users of the organization."""
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    query = select(User.id, User.display_name).where(User.org_id == org_id, User.id.in_(wanted))
    return {user_id: name for user_id, name in await session.execute(query)}

"""User administration: accounts, organization roles and project roles (faz-19/01).

Everything needs `core.users.manage`. An administrator can neither close their own account nor
drop their own administration right, and one active administrator always remains: changes that
could remove one take a lock on the organization, so two administrators cannot remove each
other at the same moment. Closing an account ends its sessions; nothing is deleted, documents
keep the name of the person."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass, field
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import record_event
from buildowl.core.auth import passwords, second_factor
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.db import utcnow
from buildowl.core.models import (
    Org,
    Project,
    ProjectMember,
    Role,
    RolePermission,
    User,
    UserRole,
)
from buildowl.core.permissions import USERS_MANAGE
from buildowl.core.structure import InvalidReference
from buildowl.core.users import UserExists, create_user


class DuplicateEmail(Conflict):
    code = "duplicate_email"


class OwnAccess(Conflict):
    """Administrators cannot lock themselves out."""

    code = "own_access"


class LastAdmin(Conflict):
    code = "last_admin"


Email = Annotated[str, Field(max_length=320, pattern=r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;.]+$")]
Name = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[^\r\n]+$")]
Password = Annotated[str, Field(max_length=512)]
RoleCode = Annotated[str, Field(max_length=64)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectRole(_Input):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project_id: uuid.UUID
    role: RoleCode


class UserIn(_Input):
    email: Email
    display_name: Name
    password: Password
    roles: Annotated[list[RoleCode], Field(max_length=50)] = []
    project_roles: Annotated[list[ProjectRole], Field(max_length=2000)] = []


class UserUpdate(_Input):
    """PATCH: fields sent change; role lists replace the stored ones."""

    email: Email | None = None
    display_name: Name | None = None
    is_active: bool | None = None
    roles: Annotated[list[RoleCode], Field(max_length=50)] | None = None
    project_roles: Annotated[list[ProjectRole], Field(max_length=2000)] | None = None


@dataclass(slots=True)
class Account:
    user: User
    roles: list[str] = field(default_factory=list[str])
    project_roles: list[ProjectRole] = field(default_factory=list[ProjectRole])

    @property
    def locked(self) -> bool:
        return self.user.locked_until is not None and self.user.locked_until > utcnow()


async def list_roles(session: AsyncSession, ctx: ServiceContext) -> list[Role]:
    require(ctx, USERS_MANAGE)
    query = select(Role).where(Role.org_id == ctx.org_id).order_by(Role.name)
    return list(await session.scalars(query))


async def _accounts(session: AsyncSession, users: Collection[User]) -> list[Account]:
    ids = [u.id for u in users]
    org_roles: defaultdict[uuid.UUID, list[str]] = defaultdict(list)
    for user_id, code in await session.execute(
        select(UserRole.user_id, Role.code)
        .join(Role, Role.id == UserRole.role_id)
        .where(UserRole.user_id.in_(ids))
        .order_by(Role.code)
    ):
        org_roles[user_id].append(code)
    project_roles: defaultdict[uuid.UUID, list[ProjectRole]] = defaultdict(list)
    for user_id, project_id, code in await session.execute(
        select(ProjectMember.user_id, ProjectMember.project_id, Role.code)
        .join(Role, Role.id == ProjectMember.role_id)
        .join(Project, Project.id == ProjectMember.project_id)
        .where(ProjectMember.user_id.in_(ids))
        .order_by(Project.code, Role.code)
    ):
        project_roles[user_id].append(ProjectRole(project_id=project_id, role=code))
    return [Account(u, org_roles[u.id], project_roles[u.id]) for u in users]


async def list_accounts(session: AsyncSession, ctx: ServiceContext) -> list[Account]:
    require(ctx, USERS_MANAGE)
    query = select(User).where(User.org_id == ctx.org_id).order_by(User.display_name, User.email)
    return await _accounts(session, (await session.scalars(query)).all())


async def _get(session: AsyncSession, ctx: ServiceContext, user_id: uuid.UUID) -> User:
    require(ctx, USERS_MANAGE)
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound("user not found")
    check_org(ctx, user.org_id)
    return user


async def _role_ids(
    session: AsyncSession, ctx: ServiceContext, codes: Collection[str]
) -> dict[str, uuid.UUID]:
    rows = await session.execute(
        select(Role.code, Role.id).where(Role.org_id == ctx.org_id, Role.code.in_(set(codes)))
    )
    found = {code: role_id for code, role_id in rows}
    if missing := set(codes) - set(found):
        raise InvalidReference(f"core_role {sorted(missing)}")
    return found


async def _check_projects(
    session: AsyncSession, ctx: ServiceContext, project_ids: Collection[uuid.UUID]
) -> None:
    wanted = set(project_ids)
    found = set(
        await session.scalars(
            select(Project.id).where(Project.org_id == ctx.org_id, Project.id.in_(wanted))
        )
    )
    if missing := wanted - found:
        raise InvalidReference(f"core_project {len(missing)}")


async def _check_email(session: AsyncSession, email: str, exclude: uuid.UUID | None = None) -> None:
    query = select(User.id).where(func.lower(User.email) == email.lower())
    if exclude is not None:
        query = query.where(User.id != exclude)
    if await session.scalar(query) is not None:
        raise DuplicateEmail(email)


async def create_account(session: AsyncSession, ctx: ServiceContext, data: UserIn) -> Account:
    require(ctx, USERS_MANAGE)
    await _role_ids(session, ctx, [*data.roles, *(p.role for p in data.project_roles)])
    await _check_projects(session, ctx, [p.project_id for p in data.project_roles])
    with ctx.acting():
        try:
            user = await create_user(
                session, ctx.org_id, email=data.email, display_name=data.display_name.strip(),
                password=data.password, must_change_password=True,
                org_roles=tuple(dict.fromkeys(data.roles)),
                project_roles=tuple(
                    (p.project_id, p.role) for p in dict.fromkeys(data.project_roles)
                ),
            )  # fmt: skip
        except UserExists as exc:
            raise DuplicateEmail(data.email) from exc
    return (await _accounts(session, [user]))[0]


async def _administers(session: AsyncSession, org_id: uuid.UUID, codes: Collection[str]) -> bool:
    """Whether one of these organization roles carries the administration right."""
    query = (
        select(Role.id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            Role.org_id == org_id, Role.code.in_(codes), RolePermission.permission == USERS_MANAGE
        )
        .limit(1)
    )
    return await session.scalar(query) is not None


async def _admin_count(session: AsyncSession, org_id: uuid.UUID) -> int:
    query = (
        select(func.count(User.id.distinct()))
        .join(UserRole, UserRole.user_id == User.id)
        .join(RolePermission, RolePermission.role_id == UserRole.role_id)
        .where(
            User.org_id == org_id, User.is_active.is_(True),
            RolePermission.permission == USERS_MANAGE,
        )
    )  # fmt: skip
    return await session.scalar(query) or 0


async def _set_roles(session: AsyncSession, user: User, wanted: dict[str, uuid.UUID]) -> None:
    rows = await session.scalars(select(UserRole).where(UserRole.user_id == user.id))
    have = {r.role_id: r for r in rows}
    for role_id in have.keys() - set(wanted.values()):
        await session.delete(have[role_id])
    for role_id in set(wanted.values()) - have.keys():
        session.add(UserRole(org_id=user.org_id, user_id=user.id, role_id=role_id))


async def _set_project_roles(
    session: AsyncSession, user: User, wanted: set[tuple[uuid.UUID, uuid.UUID]]
) -> None:
    rows = await session.scalars(select(ProjectMember).where(ProjectMember.user_id == user.id))
    have = {(m.project_id, m.role_id): m for m in rows}
    for key in have.keys() - wanted:
        await session.delete(have[key])
    for project_id, role_id in wanted - have.keys():
        session.add(
            ProjectMember(
                org_id=user.org_id, project_id=project_id, user_id=user.id, role_id=role_id
            )
        )


async def update_account(
    session: AsyncSession, ctx: ServiceContext, user_id: uuid.UUID, data: UserUpdate
) -> Account:
    user = await _get(session, ctx, user_id)
    guarded = data.is_active is False or data.roles is not None
    if guarded:
        await session.execute(select(Org.id).where(Org.id == ctx.org_id).with_for_update())
        await session.refresh(user)
    if user.id == ctx.user_id and (
        data.is_active is False
        or (data.roles is not None and not await _administers(session, ctx.org_id, data.roles))
    ):
        raise OwnAccess(str(user_id))
    if data.email is not None and data.email != user.email:
        await _check_email(session, data.email, exclude=user.id)
    codes = [*(data.roles or ()), *(p.role for p in data.project_roles or ())]
    role_ids = await _role_ids(session, ctx, codes)
    if data.project_roles is not None:
        await _check_projects(session, ctx, [p.project_id for p in data.project_roles])
    with ctx.acting():
        if data.email is not None:
            user.email = data.email
        if data.display_name is not None:
            user.display_name = data.display_name.strip()
        if data.is_active is not None and data.is_active != user.is_active:
            user.is_active = data.is_active
            user.token_version += 1  # sessions of a closed account do not come back with it
        if data.roles is not None:
            await _set_roles(session, user, {c: role_ids[c] for c in data.roles})
        if data.project_roles is not None:
            pairs = {(p.project_id, role_ids[p.role]) for p in data.project_roles}
            await _set_project_roles(session, user, pairs)
        await session.flush()
    if guarded and await _admin_count(session, ctx.org_id) == 0:
        raise LastAdmin(str(user_id))
    return (await _accounts(session, [user]))[0]


async def set_password(
    session: AsyncSession, ctx: ServiceContext, user_id: uuid.UUID, password: str
) -> None:
    """A new password given by the administrator, to be replaced at the next sign-in; every
    session of the user ends."""
    user = await _get(session, ctx, user_id)
    if user.id == ctx.user_id:
        raise OwnAccess(str(user_id))  # own password: with the current one (auth API)
    with ctx.acting():
        user.password_hash = passwords.hash_password(password)
        user.must_change_password = True
        user.token_version += 1
        user.failed_logins = 0
        user.locked_until = None
        await session.flush()
        record_event(
            session, action="password_reset", entity="core_user", entity_id=str(user.id),
            org_id=user.org_id, user_id=ctx.user_id,
        )  # fmt: skip


async def reset_totp(session: AsyncSession, ctx: ServiceContext, user_id: uuid.UUID) -> Account:
    """Lost phone: turn two-step verification off so the user can enrol again."""
    user = await _get(session, ctx, user_id)
    if user.id == ctx.user_id:
        raise OwnAccess(str(user_id))
    with ctx.acting():
        await second_factor.turn_off(session, user)
        user.token_version += 1
        await session.flush()
    return (await _accounts(session, [user]))[0]


async def unlock(session: AsyncSession, ctx: ServiceContext, user_id: uuid.UUID) -> Account:
    """Lift the pause after too many failed sign-ins."""
    user = await _get(session, ctx, user_id)
    with ctx.acting():
        user.failed_logins = 0
        user.locked_until = None
        await session.flush()
    return (await _accounts(session, [user]))[0]

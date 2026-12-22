"""/api/v1/admin: server status (ops, D-129), users with their roles (core/accounts.py) and
projects (core/projects.py)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict

from buildowl.core import accounts, config, ops, projects
from buildowl.core.accounts import Account, Password, ProjectRole, UserIn, UserUpdate
from buildowl.core.api.common import IdempotencyDep
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.context import require
from buildowl.core.models import Project
from buildowl.core.projects import ProjectIn, ProjectUpdate

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


class FindingOut(BaseModel):
    code: str
    severity: str
    subject: str


class SystemStatusOut(BaseModel):
    version: str
    checked_at: datetime
    database_ok: bool
    storage_ok: bool
    revision: str | None
    head: str | None
    backup_at: datetime | None
    backup_bytes: int | None
    backups_watched: bool
    disk_free_percent: dict[str, Decimal]
    errors_24h: int | None
    thresholds: dict[str, Decimal]
    findings: list[FindingOut]


@router.get("/status")
async def system_status(request: Request, session: SessionDep, ctx: ContextDep) -> SystemStatusOut:
    require(ctx, ops.SYSTEM_READ)
    facts = await ops.collect(session, request.app.state.store)
    limits = await ops.thresholds(session)
    findings = ops.evaluate(facts, limits)
    return SystemStatusOut(
        version=config.version(), checked_at=facts.now, database_ok=facts.database_ok,
        storage_ok=facts.storage_ok, revision=facts.revision, head=facts.head,
        backup_at=facts.backup_at, backup_bytes=facts.backup_bytes,
        backups_watched=facts.backups_watched, disk_free_percent=facts.disk_free_percent,
        errors_24h=facts.errors_24h,
        thresholds={k: getattr(limits, k) for k in limits.__dataclass_fields__},
        findings=[
            FindingOut(code=f.code, severity=f.severity, subject=f.subject) for f in findings
        ],
    )  # fmt: skip


# --- users ------------------------------------------------------------------------------


class RoleOut(BaseModel):
    code: str
    name: str


class AccountOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    is_active: bool
    roles: list[str]
    project_roles: list[ProjectRole]
    totp_enabled: bool
    locked: bool  # paused after too many failed sign-ins
    has_password: bool  # false: signs in with the company account only
    last_login_at: datetime | None


class NewPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: Password


def _account(a: Account) -> AccountOut:
    u = a.user
    return AccountOut(
        id=u.id, email=u.email, display_name=u.display_name, is_active=u.is_active,
        roles=a.roles, project_roles=a.project_roles, totp_enabled=u.totp_enabled,
        locked=a.locked, has_password=u.password_hash is not None,
        last_login_at=u.last_login_at,
    )  # fmt: skip


@router.get("/roles")
async def list_roles(session: SessionDep, ctx: ContextDep) -> list[RoleOut]:
    return [RoleOut(code=r.code, name=r.name) for r in await accounts.list_roles(session, ctx)]


@router.get("/users")
async def list_users(session: SessionDep, ctx: ContextDep) -> list[AccountOut]:
    return [_account(a) for a in await accounts.list_accounts(session, ctx)]


@router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> AccountOut:
    return await idem.remember(201, _account(await accounts.create_account(session, ctx, data)))


@router.patch("/users/{user_id}")
async def update_user(
    user_id: uuid.UUID, data: UserUpdate, session: SessionDep, ctx: ContextDep
) -> AccountOut:
    return _account(await accounts.update_account(session, ctx, user_id, data))


@router.post("/users/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def set_user_password(
    user_id: uuid.UUID, data: NewPasswordIn, session: SessionDep, ctx: ContextDep
) -> None:
    await accounts.set_password(session, ctx, user_id, data.password)


@router.post("/users/{user_id}/totp-reset")
async def reset_user_totp(user_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> AccountOut:
    return _account(await accounts.reset_totp(session, ctx, user_id))


@router.post("/users/{user_id}/unlock")
async def unlock_user(user_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> AccountOut:
    return _account(await accounts.unlock(session, ctx, user_id))


# --- projects ---------------------------------------------------------------------------


class ProjectAdminOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    is_active: bool


def _project(p: Project) -> ProjectAdminOut:
    return ProjectAdminOut(id=p.id, code=p.code, name=p.name, is_active=p.is_active)


@router.get("/projects")
async def list_projects(session: SessionDep, ctx: ContextDep) -> list[ProjectAdminOut]:
    return [_project(p) for p in await projects.list_projects(session, ctx)]


@router.post("/projects", status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> ProjectAdminOut:
    return await idem.remember(201, _project(await projects.create_project(session, ctx, data)))


@router.patch("/projects/{project_id}")
async def update_project(
    project_id: uuid.UUID, data: ProjectUpdate, session: SessionDep, ctx: ContextDep
) -> ProjectAdminOut:
    return _project(await projects.update_project(session, ctx, project_id, data))

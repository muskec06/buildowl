"""/api/v1/admin: server status (ops, D-129), users with their roles (core/accounts.py),
projects (core/projects.py), settings, modules and approval rules (core/settings.py)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from buildowl.core import accounts, accounts_export, audit_log, config, ops, projects, settings
from buildowl.core.accounts import Account, Password, ProjectRole, UserIn, UserUpdate
from buildowl.core.api.common import (
    XLSX_ROUTE,
    IdempotencyDep,
    Page,
    XlsxColumns,
    xlsx_response,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.approvals import RuleSpec
from buildowl.core.audit_log import AuditFilter
from buildowl.core.context import require
from buildowl.core.listing import ListView
from buildowl.core.models import Project
from buildowl.core.permissions import AUDIT_READ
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


@router.get("/users.xlsx", **XLSX_ROUTE)
async def export_users(
    session: SessionDep, ctx: ContextDep, view: Annotated[ListView, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await accounts_export.accounts_xlsx(session, ctx, view, columns=columns)
    return xlsx_response("kullanicilar.xlsx", data)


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


# --- settings ---------------------------------------------------------------------------


class SettingOut(BaseModel):
    key: str
    module: str  # "core" for the server's own
    kind: str  # bool, int, decimal, rate (a fraction), codes
    minimum: str
    maximum: str | None
    project: bool  # a project may have its own value
    default: str
    org_value: str | None
    project_value: str | None


class SettingIn(BaseModel):
    """`value` null: back to the inherited value."""

    model_config = ConfigDict(extra="forbid")

    key: Annotated[str, Field(max_length=128)]
    value: Annotated[str, Field(max_length=600)] | None
    project_id: uuid.UUID | None = None


@router.get("/settings")
async def list_settings(
    session: SessionDep, ctx: ContextDep, project_id: uuid.UUID | None = None
) -> list[SettingOut]:
    return [
        SettingOut(
            key=v.setting.key, module=v.module, kind=v.setting.kind, minimum=v.setting.minimum,
            maximum=v.setting.maximum or None, project=v.setting.project,
            default=v.setting.default, org_value=v.org_value, project_value=v.project_value,
        )
        for v in await settings.list_settings(session, ctx, project_id)
    ]  # fmt: skip


@router.put("/settings", status_code=status.HTTP_204_NO_CONTENT)
async def set_setting(data: SettingIn, session: SessionDep, ctx: ContextDep) -> None:
    await settings.set_setting(session, ctx, data.key, data.value, data.project_id)


class ModuleOut(BaseModel):
    name: str
    label_key: str
    enabled: bool


class ModuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(max_length=32)]
    enabled: bool


@router.get("/modules")
async def list_modules(session: SessionDep, ctx: ContextDep) -> list[ModuleOut]:
    return [
        ModuleOut(name=n, label_key=k, enabled=on)
        for n, k, on in await settings.list_modules(session, ctx)
    ]


@router.put("/modules", status_code=status.HTTP_204_NO_CONTENT)
async def switch_module(data: ModuleIn, session: SessionDep, ctx: ContextDep) -> None:
    await settings.switch_module(session, ctx, data.name, data.enabled)


Limit = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)]


class ApprovalRuleIn(BaseModel):
    """Applies when min_amount < amount <= max_amount (null = no limit)."""

    model_config = ConfigDict(extra="forbid")

    sequence: Annotated[int, Field(ge=1, le=20)]
    role: Annotated[str, Field(max_length=64)]
    min_amount: Limit | None = None
    max_amount: Limit | None = None


class ApprovalRulesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_type: Annotated[str, Field(max_length=64)]
    rules: Annotated[list[ApprovalRuleIn], Field(max_length=50)]


class ApprovalRuleOut(BaseModel):
    sequence: int
    role: str
    min_amount: Decimal | None
    max_amount: Decimal | None


class ApprovalPlanOut(BaseModel):
    doc_type: str
    label_key: str
    has_amount: bool
    roles: list[RoleOut]  # who may be asked
    rules: list[ApprovalRuleOut]


@router.get("/approval-rules")
async def list_approval_rules(session: SessionDep, ctx: ContextDep) -> list[ApprovalPlanOut]:
    return [
        ApprovalPlanOut(
            doc_type=p.doc_type.code, label_key=p.doc_type.label_key,
            has_amount=p.doc_type.has_amount,
            roles=[RoleOut(code=r.code, name=r.name) for r in p.roles],
            rules=[
                ApprovalRuleOut(sequence=r.sequence, role=role, min_amount=r.min_amount,
                                max_amount=r.max_amount)
                for r, role in p.rules
            ],
        )
        for p in await settings.approval_plans(session, ctx)
    ]  # fmt: skip


@router.put("/approval-rules", status_code=status.HTTP_204_NO_CONTENT)
async def set_approval_rules(data: ApprovalRulesIn, session: SessionDep, ctx: ContextDep) -> None:
    """Replaces the rules of the document type; an empty list removes them."""
    specs = [RuleSpec(r.sequence, r.role, r.min_amount, r.max_amount) for r in data.rules]
    await settings.set_approval_rules(session, ctx, data.doc_type, specs)


# --- audit log --------------------------------------------------------------------------


class ChangeOut(BaseModel):
    field: str
    old: str | None
    new: str | None


class AuditOut(BaseModel):
    id: int
    at: datetime
    user: str | None  # null: the system, or nobody signed in
    project: str | None
    action: str
    entity: str  # shown as i18n key audit.entity.<entity>
    entity_id: str
    subject: str | None
    path: str | None
    changes: list[ChangeOut]


class AuditTypesOut(BaseModel):
    entities: list[str]


@router.get("/audit")
async def list_audit(
    session: SessionDep, ctx: ContextDep, filters: Annotated[AuditFilter, Query()],
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page[AuditOut]:  # fmt: skip
    found = await audit_log.entries(session, ctx, filters, after=cursor, limit=limit + 1)
    page = found[:limit]
    more = len(found) > limit
    return Page(
        items=[AuditOut.model_validate(e, from_attributes=True) for e in page],
        next_cursor=audit_log.encode_cursor(page[-1].at, page[-1].id) if more else None,
    )


@router.get("/audit/types")
async def audit_types(ctx: ContextDep) -> AuditTypesOut:
    """Record types the log can be narrowed to."""
    require(ctx, AUDIT_READ)
    return AuditTypesOut(entities=audit_log.entities())


@router.get("/audit.xlsx", **XLSX_ROUTE)
async def export_audit(
    session: SessionDep, ctx: ContextDep, filters: Annotated[AuditFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await audit_log.audit_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("denetim-kaydi.xlsx", data)

"""Administrator settings (faz-19/03): the parameters modules declare in their manifests, the
module switches and the approval rules of every document type.

A parameter applies to figures calculated afterwards; stored figures never change (D-037).
Removing a value falls back: project → organization → default."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import approvals
from buildowl.core.approvals import RuleSpec
from buildowl.core.context import Conflict, NotFound, ServiceContext, require
from buildowl.core.models import ApprovalRule, Org, Parameter, Project, Role, RolePermission
from buildowl.core.modules import enabled_modules, set_module_enabled
from buildowl.core.permissions import APPROVALS_MANAGE, SETTINGS_MANAGE
from buildowl.core.registry import DocumentType, Registry, Setting, registry

CORE = "core"
CORE_SETTINGS: tuple[Setting, ...] = (  # server health limits (core/ops.py)
    Setting("ops.backup_max_age_hours", "int", "26", minimum="1", maximum="8760"),
    Setting("ops.disk_min_free_percent", "decimal", "10", maximum="100"),
    Setting("ops.errors_max_24h", "int", "20"),
)


class InvalidSetting(Conflict):
    code = "invalid_setting"


class InvalidRules(Conflict):
    code = "invalid_rules"


@dataclass(frozen=True, slots=True)
class SettingValue:
    module: str
    setting: Setting
    org_value: str | None
    project_value: str | None  # only when a project was asked for


async def _lock_org(session: AsyncSession, ctx: ServiceContext) -> None:
    """One change of the organization's settings at a time."""
    await session.execute(select(Org.id).where(Org.id == ctx.org_id).with_for_update())


async def _check_project(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID | None
) -> None:
    require(ctx, SETTINGS_MANAGE)
    if project_id is not None:
        project = await session.get(Project, project_id)
        if project is None or project.org_id != ctx.org_id:
            raise NotFound("project not found")


async def _settings(
    session: AsyncSession, ctx: ServiceContext, reg: Registry
) -> list[tuple[str, Setting]]:
    found = reg.settings(await enabled_modules(session, ctx.org_id, reg))
    return [*found, *((CORE, s) for s in CORE_SETTINGS)]


async def list_settings(
    session: AsyncSession,
    ctx: ServiceContext,
    project_id: uuid.UUID | None = None,
    reg: Registry = registry,
) -> list[SettingValue]:
    """Settings of the enabled modules; with a project only those it may override."""
    await _check_project(session, ctx, project_id)
    known = await _settings(session, ctx, reg)
    rows = await session.execute(
        select(Parameter.key, Parameter.value, Parameter.project_id).where(
            Parameter.org_id == ctx.org_id,
            Parameter.key.in_([s.key for _, s in known]),
            Parameter.project_id.is_(None) | (Parameter.project_id == project_id),
        )
    )
    values = {(key, pid): value for key, value, pid in rows}

    def shown(s: Setting, pid: uuid.UUID | None) -> str | None:
        text = values.get((s.key, pid))
        if text is None:
            return None
        try:
            return s.canonical(text)
        except ValueError:
            return text  # written by hand; the screen shows it so that it can be corrected

    return [
        SettingValue(
            module, s, shown(s, None), shown(s, project_id) if project_id is not None else None
        )
        for module, s in known
        if project_id is None or s.project
    ]


async def set_setting(
    session: AsyncSession,
    ctx: ServiceContext,
    key: str,
    value: str | None,
    project_id: uuid.UUID | None = None,
    reg: Registry = registry,
) -> None:
    """Store a value, or remove it with None (back to the inherited one)."""
    await _check_project(session, ctx, project_id)
    setting = next((s for _, s in await _settings(session, ctx, reg) if s.key == key), None)
    if setting is None or (project_id is not None and not setting.project):
        raise InvalidSetting(key)
    try:
        text = None if value is None else setting.canonical(value)
    except ValueError as error:
        raise InvalidSetting(str(error)) from None
    await _lock_org(session, ctx)
    row = await session.scalar(
        select(Parameter).where(
            Parameter.org_id == ctx.org_id,
            Parameter.key == key,
            Parameter.project_id.is_(None)
            if project_id is None
            else Parameter.project_id == project_id,
        )
    )
    with ctx.acting():
        if row is not None and text is None:
            await session.delete(row)
        elif row is not None and text is not None:
            row.value = text
        elif text is not None:
            session.add(Parameter(org_id=ctx.org_id, project_id=project_id, key=key, value=text))
        await session.flush()


# --- modules ----------------------------------------------------------------------------


async def list_modules(
    session: AsyncSession, ctx: ServiceContext, reg: Registry = registry
) -> list[tuple[str, str, bool]]:
    """(name, label key, enabled) of every installed module."""
    require(ctx, SETTINGS_MANAGE)
    on = await enabled_modules(session, ctx.org_id, reg)
    return [(m.name, m.label_key, m.name in on) for m in reg.modules.values()]


async def switch_module(
    session: AsyncSession, ctx: ServiceContext, name: str, enabled: bool, reg: Registry = registry
) -> None:
    """A module switched off is hidden from everyone; its records stay."""
    require(ctx, SETTINGS_MANAGE)
    if name not in reg.modules:
        raise NotFound("module not found")
    await _lock_org(session, ctx)
    with ctx.acting():
        await set_module_enabled(session, ctx.org_id, name, enabled, reg)


# --- approval rules ---------------------------------------------------------------------


@dataclass(slots=True)
class ApprovalPlan:
    doc_type: DocumentType
    roles: list[Role]  # may approve this type, or are already in its rules
    rules: list[tuple[ApprovalRule, str]] = field(default_factory=list[tuple[ApprovalRule, str]])


async def approval_plans(
    session: AsyncSession, ctx: ServiceContext, reg: Registry = registry
) -> list[ApprovalPlan]:
    require(ctx, APPROVALS_MANAGE)
    roles = list(
        await session.scalars(select(Role).where(Role.org_id == ctx.org_id).order_by(Role.code))
    )
    grants = {
        (role_id, permission)
        for role_id, permission in await session.execute(
            select(RolePermission.role_id, RolePermission.permission).where(
                RolePermission.role_id.in_([r.id for r in roles])
            )
        )
    }
    rows = await session.scalars(
        select(ApprovalRule)
        .where(ApprovalRule.org_id == ctx.org_id)
        .order_by(ApprovalRule.sequence, ApprovalRule.min_amount.nulls_first())
    )
    rules = list(rows)
    codes = {r.id: r.code for r in roles}
    plans: list[ApprovalPlan] = []
    for doc_type in reg.document_types(await enabled_modules(session, ctx.org_id, reg)):
        own = [r for r in rules if r.doc_type == doc_type.code]
        used = {r.role_id for r in own}
        fit = [r for r in roles if r.id in used or (r.id, doc_type.approve) in grants]
        plans.append(ApprovalPlan(doc_type, fit, [(r, codes[r.role_id]) for r in own]))
    return plans


async def set_approval_rules(
    session: AsyncSession,
    ctx: ServiceContext,
    doc_type: str,
    specs: Sequence[RuleSpec],
    reg: Registry = registry,
) -> None:
    """Replace the rules of a type; documents waiting for approval keep their plan."""
    require(ctx, APPROVALS_MANAGE)
    await _lock_org(session, ctx)
    try:
        await approvals.set_rules(session, ctx, doc_type, specs, reg)
    except ValueError as error:
        raise InvalidRules(str(error)) from None

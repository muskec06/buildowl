"""Core permissions, building a ServiceContext from role assignments, and amount masking.

Permission check itself is `buildowl.core.context.require` (single place, service layer).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import PermissionDenied, ServiceContext, require
from buildowl.core.models import ProjectMember, RolePermission, User, UserRole
from buildowl.core.modules import enabled_modules
from buildowl.core.registry import Permission, Registry, registry

__all__ = [
    "AMOUNT",
    "AMOUNTS_READ",
    "CORE_PERMISSIONS",
    "PermissionDenied",
    "load_context",
    "mask_amounts",
    "require",
]

AMOUNTS_READ = "core.amounts.read"
USERS_MANAGE = "core.users.manage"
PROJECTS_MANAGE = "core.projects.manage"
FILES_READ = "core.files.read"
FILES_WRITE = "core.files.write"
SETTINGS_MANAGE = "core.settings.manage"
APPROVALS_MANAGE = "core.approvals.manage"
PARTIES_READ = "core.parties.read"
PARTIES_WRITE = "core.parties.write"
STRUCTURE_WRITE = "core.structure.write"
SYSTEM_READ = "core.system.read"
AUDIT_READ = "core.audit.read"
CORE_PERMISSIONS: tuple[Permission, ...] = (
    # Monetary fields (contract price, payments ...) are hidden without it (site role).
    Permission(
        AMOUNTS_READ, roles=("viewer", "editor", "approver", "finance", "purchasing", "admin")
    ),
    Permission(USERS_MANAGE, roles=("admin",)),
    # Adding, renaming and closing projects.
    Permission(PROJECTS_MANAGE, roles=("admin",)),
    # Server health: backups, disk, errors (ops, D-129).
    Permission(SYSTEM_READ, roles=("admin",)),
    # Who changed what in the whole organization (core/audit_log.py).
    Permission(AUDIT_READ, roles=("admin",)),
    # Project-level attachments (no document); document attachments follow the document.
    Permission(
        FILES_READ,
        roles=("viewer", "editor", "approver", "finance", "purchasing", "site", "admin"),
    ),
    Permission(FILES_WRITE, roles=("editor", "finance", "purchasing", "site", "admin")),
    Permission(APPROVALS_MANAGE, roles=("admin",)),
    # Parameters (rates, limits), cost codes and module switches.
    Permission(SETTINGS_MANAGE, roles=("admin",)),
    # Company cards: contact details and notes (names alone are readable by everyone).
    Permission(
        PARTIES_READ, roles=("viewer", "editor", "approver", "finance", "purchasing", "admin")
    ),
    Permission(PARTIES_WRITE, roles=("editor", "finance", "purchasing", "admin")),
    # A project's places (block / floor) and work items (codes, plan quantity, weight).
    Permission(STRUCTURE_WRITE, roles=("editor", "admin")),
)


class _AmountMarker:
    """Annotated metadata marking a money field: Annotated[Decimal | None, AMOUNT]."""


AMOUNT = _AmountMarker()


def _allowed(reg: Registry, enabled: set[str]) -> set[str]:
    return {p.name for p in CORE_PERMISSIONS} | {p.name for p in reg.permissions(enabled)}


async def load_context(
    session: AsyncSession, user: User, reg: Registry = registry
) -> ServiceContext:
    """Org-wide roles give org permissions; project memberships give project permissions.
    Permissions of modules disabled for the org are dropped."""
    allowed = _allowed(reg, await enabled_modules(session, user.org_id, reg))
    org_rows = await session.scalars(
        select(RolePermission.permission)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user.id, UserRole.org_id == user.org_id)
    )
    project_rows = await session.execute(
        select(ProjectMember.project_id, RolePermission.permission)
        .join(RolePermission, RolePermission.role_id == ProjectMember.role_id)
        .where(ProjectMember.user_id == user.id, ProjectMember.org_id == user.org_id)
    )
    per_project: defaultdict[uuid.UUID, set[str]] = defaultdict(set)
    for project_id, permission in project_rows:
        if permission in allowed:
            per_project[project_id].add(permission)
    return ServiceContext(
        org_id=user.org_id,
        user_id=user.id,
        org_permissions=frozenset(p for p in org_rows if p in allowed),
        project_permissions={k: frozenset(v) for k, v in per_project.items()},
    )


def _amount_fields(model: type[BaseModel]) -> list[str]:
    return [
        name
        for name, info in model.model_fields.items()
        if any(isinstance(m, _AmountMarker) for m in info.metadata)
    ]


def mask_amounts[M: BaseModel](
    item: M, ctx: ServiceContext, project_id: uuid.UUID | None = None
) -> M:
    """Return `item` with AMOUNT fields set to None unless the caller may read amounts."""
    if ctx.can(AMOUNTS_READ, project_id):
        return item
    update: dict[str, Any] = {name: None for name in _amount_fields(type(item))}
    return item.model_copy(update=update)

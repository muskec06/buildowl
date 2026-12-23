"""/api/v1/shell: what the web shell needs after login — menu, projects, document types — and
what belongs to no single module: the record search and the projects side by side."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select

from buildowl.core import overview, search
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.context import ServiceContext
from buildowl.core.models import Project, ProjectMember, Role, UserRole
from buildowl.core.modules import enabled_modules
from buildowl.core.registry import registry

router = APIRouter(prefix="/api/v1/shell", tags=["shell"])


class MenuItemOut(BaseModel):
    key: str
    path: str
    icon: str
    group: str
    module: str


class ProjectOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    permissions: list[str]  # effective in this project (org-wide + project role), for UI hints


class DocumentTypeOut(BaseModel):
    code: str
    label_key: str
    web_path: str  # "{entity_id}" is replaced by the document's entity id


class WidgetOut(BaseModel):
    key: str
    module: str
    permission: str  # the web hides the tile when the current project lacks it
    size: str
    default: bool  # part of this user's role-based default layout


class ShellOut(BaseModel):
    modules: list[str]
    menu: list[MenuItemOut]
    widgets: list[WidgetOut]
    projects: list[ProjectOut]
    document_types: list[DocumentTypeOut]
    permissions: list[str]  # org-wide; the server still checks every request


def _granted(ctx: ServiceContext, permission: str) -> bool:
    """Visible when granted org-wide or in at least one project."""
    return ctx.can(permission) or any(permission in p for p in ctx.project_permissions.values())


@router.get("")
async def shell(session: SessionDep, ctx: ContextDep) -> ShellOut:
    enabled = await enabled_modules(session, ctx.org_id)
    menu = [
        (
            item.order,
            MenuItemOut(
                key=item.key, path=item.path, icon=item.icon, group=item.group, module=m.name
            ),
        )
        for m in registry.modules.values()
        if m.name in enabled
        for item in m.menu
        if _granted(ctx, item.permission)
    ]
    role_codes = set(
        await session.scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == ctx.user_id, UserRole.org_id == ctx.org_id)
            .union(
                select(Role.code)
                .join(ProjectMember, ProjectMember.role_id == Role.id)
                .where(ProjectMember.user_id == ctx.user_id, ProjectMember.org_id == ctx.org_id)
            )
        )
    )
    widgets = [
        (
            w.order,
            WidgetOut(
                key=w.key,
                module=m.name,
                permission=w.permission,
                size=w.size,
                default=not w.roles or bool(role_codes & set(w.roles)),
            ),
        )
        for m in registry.modules.values()
        if m.name in enabled
        for w in m.widgets
        if _granted(ctx, w.permission)
    ]
    query = (
        select(Project)
        .where(Project.org_id == ctx.org_id, Project.is_active.is_(True))
        .order_by(Project.code)
    )
    if not ctx.org_permissions:
        query = query.where(Project.id.in_(list(ctx.project_permissions)))
    org = set(ctx.org_permissions)
    projects = [
        ProjectOut(
            id=p.id,
            code=p.code,
            name=p.name,
            permissions=sorted(org | ctx.project_permissions.get(p.id, frozenset())),
        )
        for p in await session.scalars(query)
    ]
    return ShellOut(
        modules=sorted(enabled),
        menu=[item for _, item in sorted(menu, key=lambda x: (x[0], x[1].key))],
        widgets=[w for _, w in sorted(widgets, key=lambda x: (x[0], x[1].key))],
        projects=projects,
        document_types=[
            DocumentTypeOut(code=t.code, label_key=t.label_key, web_path=t.web_path)
            for t in registry.document_types(enabled)
        ],
        permissions=sorted(org),
    )


class HitOut(BaseModel):
    kind: str  # i18n key
    title: str
    detail: str
    path: str
    project_id: uuid.UUID | None


@router.get("/search")
async def search_records(
    session: SessionDep, ctx: ContextDep, q: Annotated[str, Query(max_length=100)]
) -> list[HitOut]:
    """Records whose number or name contains `q` (at least two characters)."""
    return [
        HitOut.model_validate(h, from_attributes=True) for h in await search.search(session, ctx, q)
    ]


class MetricOut(BaseModel):
    key: str  # i18n key
    kind: Literal["money", "count", "percent"]
    value: Decimal | int | None
    alert: bool


@router.get("/projects/{project_id}/overview")
async def project_overview(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[MetricOut]:
    return [
        MetricOut.model_validate(m, from_attributes=True)
        for m in await overview.overview(session, ctx, project_id)
    ]

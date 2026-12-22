"""Projects of the organization: add, rename, close (faz-19/01). Needs `core.projects.manage`.

A closed project leaves the project picker; its records stay and it can be opened again.
Projects are never deleted."""

from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import NotFound, PermissionDenied, ServiceContext, check_org, require
from buildowl.core.models import Project
from buildowl.core.permissions import PROJECTS_MANAGE, USERS_MANAGE
from buildowl.core.structure import Code, DuplicateCode

ProjectName = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[^\r\n]+$")]


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: Code
    name: ProjectName


class ProjectUpdate(BaseModel):
    """PATCH: fields sent change."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: Code | None = None
    name: ProjectName | None = None
    is_active: bool | None = None


async def list_projects(session: AsyncSession, ctx: ServiceContext) -> list[Project]:
    """Every project, closed ones too; user administration needs them for project roles."""
    if not (ctx.can(PROJECTS_MANAGE) or ctx.can(USERS_MANAGE)):
        raise PermissionDenied(f"{PROJECTS_MANAGE} required")
    query = select(Project).where(Project.org_id == ctx.org_id).order_by(Project.code)
    return list(await session.scalars(query))


async def _check_code(
    session: AsyncSession, ctx: ServiceContext, code: str, exclude: uuid.UUID | None = None
) -> None:
    query = select(Project.id).where(
        Project.org_id == ctx.org_id, func.lower(Project.code) == code.lower()
    )
    if exclude is not None:
        query = query.where(Project.id != exclude)
    if await session.scalar(query.limit(1)) is not None:
        raise DuplicateCode(code)


async def create_project(session: AsyncSession, ctx: ServiceContext, data: ProjectIn) -> Project:
    require(ctx, PROJECTS_MANAGE)
    await _check_code(session, ctx, data.code)
    project = Project(org_id=ctx.org_id, code=data.code, name=data.name, is_active=True)
    with ctx.acting():
        session.add(project)
        await session.flush()
    return project


async def update_project(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, data: ProjectUpdate
) -> Project:
    require(ctx, PROJECTS_MANAGE)
    project = await session.get(Project, project_id)
    if project is None:
        raise NotFound("project not found")
    check_org(ctx, project.org_id)
    if data.code is not None:
        await _check_code(session, ctx, data.code, exclude=project.id)
    with ctx.acting():
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(project, key, value)
        await session.flush()
    return project

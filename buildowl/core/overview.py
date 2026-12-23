"""Key figures of a project, for putting projects side by side (web: /projects).

A module lists `Provider(OVERVIEW, handler)`: `handler(session, ctx, project_id=...) ->
[Metric, ...]`, with the same functions as its own screens; [] when the caller may not read them
there or there is nothing to show. Money is None for callers without `core.amounts.read`.
One project per request: the cost of an answer does not grow with the number of projects."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import NotFound, ServiceContext
from buildowl.core.models import Project
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.providers import gather

OVERVIEW = "core.project_overview"  # provider name


@dataclass(frozen=True, slots=True)
class Metric:
    key: str  # i18n key of the column
    kind: Literal["money", "count", "percent"]
    value: Decimal | int | None
    alert: bool = False  # needs attention


def money(
    ctx: ServiceContext, project_id: uuid.UUID, key: str, value: Decimal, *, alert: bool = False
) -> Metric:
    if not ctx.can(AMOUNTS_READ, project_id):
        return Metric(key, "money", None)
    return Metric(key, "money", value, alert)


async def overview(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> list[Metric]:
    project = await session.get(Project, project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    if not ctx.org_permissions and project_id not in ctx.project_permissions:
        raise NotFound("project not found")
    answers = await gather(session, ctx, OVERVIEW, project_id=project_id)
    return [metric for answer in answers for metric in answer]

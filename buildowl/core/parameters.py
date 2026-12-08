"""Org/project parameters (core_parameter): project values override org values."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Parameter


async def get_parameters(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID | None, prefix: str
) -> dict[str, str]:
    scope = Parameter.project_id.is_(None)
    if project_id is not None:
        scope = or_(scope, Parameter.project_id == project_id)
    rows = await session.execute(
        select(Parameter.key, Parameter.value, Parameter.project_id).where(
            Parameter.org_id == org_id, Parameter.key.startswith(prefix, autoescape=True), scope
        )
    )
    org_values: dict[str, str] = {}
    project_values: dict[str, str] = {}
    for key, value, pid in rows:
        (org_values if pid is None else project_values)[key] = value
    return org_values | project_values


async def get_decimal_parameters(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID | None, prefix: str
) -> dict[str, Decimal]:
    raw = await get_parameters(session, org_id, project_id, prefix)
    return {key: Decimal(value) for key, value in raw.items()}

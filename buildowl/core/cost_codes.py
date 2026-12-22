"""The organization's cost code tree (faz-19/03): add, rename, move, delete the unused.

Roots are the units contracts belong to, so a root stays a root and the others stay below one;
a code moves only from one parent to another. Needs `core.settings.manage`."""

from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import NotFound, ServiceContext, check_org, require
from buildowl.core.models import CostCode, Org
from buildowl.core.permissions import SETTINGS_MANAGE
from buildowl.core.structure import Code, DuplicateCode, InUse, InvalidParent

Name = Annotated[str, Field(min_length=1, max_length=200)]


class CostCodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: Code
    name: Name
    parent_id: uuid.UUID | None = None


class CostCodeUpdate(BaseModel):
    """PATCH: fields sent change; `parent_id` moves a code below another one."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: Code | None = None
    name: Name | None = None
    parent_id: uuid.UUID | None = None


async def _start(session: AsyncSession, ctx: ServiceContext) -> None:
    require(ctx, SETTINGS_MANAGE)
    # One change at a time: two moves could otherwise close a circle.
    await session.execute(select(Org.id).where(Org.id == ctx.org_id).with_for_update())


async def _get(session: AsyncSession, ctx: ServiceContext, code_id: uuid.UUID) -> CostCode:
    record = await session.get(CostCode, code_id)
    if record is None:
        raise NotFound("cost code not found")
    check_org(ctx, record.org_id)
    return record


async def _check_code(
    session: AsyncSession, ctx: ServiceContext, code: str, exclude: uuid.UUID | None = None
) -> None:
    query = select(CostCode.id).where(
        CostCode.org_id == ctx.org_id, func.lower(CostCode.code) == code.lower()
    )
    if exclude is not None:
        query = query.where(CostCode.id != exclude)
    if await session.scalar(query.limit(1)) is not None:
        raise DuplicateCode(code)


async def _check_parent(
    session: AsyncSession,
    ctx: ServiceContext,
    parent_id: uuid.UUID,
    record_id: uuid.UUID | None = None,
) -> None:
    """In this organization, and walking up from it never meets the record."""
    parents = {
        i: p
        for i, p in await session.execute(
            select(CostCode.id, CostCode.parent_id).where(CostCode.org_id == ctx.org_id)
        )
    }
    if parent_id not in parents:
        raise InvalidParent(str(parent_id))
    node: uuid.UUID | None = parent_id
    seen: set[uuid.UUID] = set()
    while node is not None:
        if node == record_id or node in seen:
            raise InvalidParent(str(parent_id))
        seen.add(node)
        node = parents[node]


async def create_cost_code(
    session: AsyncSession, ctx: ServiceContext, data: CostCodeIn
) -> CostCode:
    await _start(session, ctx)
    await _check_code(session, ctx, data.code)
    if data.parent_id is not None:
        await _check_parent(session, ctx, data.parent_id)
    last = await session.scalar(
        select(func.max(CostCode.sort_order)).where(CostCode.org_id == ctx.org_id)
    )
    record = CostCode(org_id=ctx.org_id, sort_order=(last or 0) + 1, **data.model_dump())
    with ctx.acting():
        session.add(record)
        await session.flush()
    return record


async def update_cost_code(
    session: AsyncSession, ctx: ServiceContext, code_id: uuid.UUID, data: CostCodeUpdate
) -> CostCode:
    await _start(session, ctx)
    record = await _get(session, ctx, code_id)
    if data.code is not None:
        await _check_code(session, ctx, data.code, record.id)
    if "parent_id" in data.model_fields_set and data.parent_id != record.parent_id:
        if data.parent_id is None or record.parent_id is None:
            raise InvalidParent("a root stays a root")
        await _check_parent(session, ctx, data.parent_id, record.id)
    with ctx.acting():
        for name in data.model_fields_set:
            value = getattr(data, name)
            if value is not None:
                setattr(record, name, value)
        await session.flush()
    return record


async def delete_cost_code(session: AsyncSession, ctx: ServiceContext, code_id: uuid.UUID) -> None:
    await _start(session, ctx)
    record = await _get(session, ctx, code_id)
    try:
        async with session.begin_nested():
            with ctx.acting():
                await session.delete(record)
                await session.flush()
    except IntegrityError as error:  # children or records of any module (RESTRICT)
        raise InUse(record.code) from error

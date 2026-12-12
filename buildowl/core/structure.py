"""A project's structure: places (`Location`: block / floor / section) and work items
(`WorkItem`: code, unit, planned quantity, weight), both trees within the project (D-123).

Codes are unique per project. A parent is in the same project and never a descendant. A record
with children or referenced elsewhere (photos, progress, activities ...) is not deleted: the
database refuses (RESTRICT) and the refusal is reported as `in_use`, so core never names the
modules that use it. Writing needs `core.structure.write` on the project."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.models import CostCode, Location, Project, WorkItem
from buildowl.core.permissions import STRUCTURE_WRITE


class DuplicateCode(Conflict):
    code = "duplicate_code"


class InvalidParent(Conflict):
    """The parent is in another project, is the record itself or one of its descendants."""

    code = "invalid_parent"


class InUse(Conflict):
    """Children or other records point to it."""

    code = "in_use"


class InvalidReference(Conflict):
    code = "invalid_reference"


Code = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^\S(.*\S)?$")]
ItemCode = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^\S(.*\S)?$")]
Quantity = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=3)]
Weight = Annotated[Decimal, Field(ge=0, max_digits=9, decimal_places=6)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LocationIn(_Input):
    code: Code
    name: Annotated[str, Field(min_length=1, max_length=200)]
    kind: Annotated[str, Field(max_length=32)] | None = None
    parent_id: uuid.UUID | None = None
    sort_order: Annotated[int, Field(ge=0, le=100000)] = 0


class LocationUpdate(_Input):
    """PATCH: fields sent change; null clears `kind` / `parent_id`."""

    code: Code | None = None
    name: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    kind: Annotated[str, Field(max_length=32)] | None = None
    parent_id: uuid.UUID | None = None
    sort_order: Annotated[int, Field(ge=0, le=100000)] | None = None


class WorkItemIn(_Input):
    code: ItemCode
    name: Annotated[str, Field(min_length=1, max_length=300)]
    unit: Annotated[str, Field(max_length=16)] | None = None
    quantity: Quantity | None = None
    weight: Weight | None = None
    parent_id: uuid.UUID | None = None
    cost_code_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None


class WorkItemUpdate(_Input):
    """PATCH: fields sent change; null clears an optional field."""

    code: ItemCode | None = None
    name: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    unit: Annotated[str, Field(max_length=16)] | None = None
    quantity: Quantity | None = None
    weight: Weight | None = None
    parent_id: uuid.UUID | None = None
    cost_code_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None


type Node = Location | WorkItem
REQUIRED = ("code", "name")


async def _project(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> None:
    project = await session.get(Project, project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    require(ctx, STRUCTURE_WRITE, project_id)


async def _get[T: (Location, WorkItem)](
    session: AsyncSession, ctx: ServiceContext, model: type[T], record_id: uuid.UUID
) -> T:
    record = await session.get(model, record_id)
    if record is None:
        raise NotFound(f"{model.__tablename__} not found")
    check_org(ctx, record.org_id)
    require(ctx, STRUCTURE_WRITE, record.project_id)
    return record


async def _check_code(
    session: AsyncSession, model: type[Node], project_id: uuid.UUID, code: str,
    exclude: uuid.UUID | None = None,
) -> None:  # fmt: skip
    query = select(model.id).where(model.project_id == project_id, model.code == code)
    if exclude is not None:
        query = query.where(model.id != exclude)
    if await session.scalar(query.limit(1)) is not None:
        raise DuplicateCode(code)


async def _check_parent(
    session: AsyncSession, model: type[Node], project_id: uuid.UUID,
    parent_id: uuid.UUID | None, record_id: uuid.UUID | None = None,
) -> None:  # fmt: skip
    """Same project, and walking up from the parent never meets the record (no cycle)."""
    node = parent_id
    seen: set[uuid.UUID] = set()
    while node is not None:
        if node == record_id or node in seen:
            raise InvalidParent(str(parent_id))
        seen.add(node)
        parent = await session.get(model, node)
        if parent is None or parent.project_id != project_id:
            raise InvalidParent(str(parent_id))
        node = parent.parent_id


async def _check_item_refs(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, values: dict[str, object]
) -> None:
    code_id = values.get("cost_code_id")
    if code_id is not None:
        code = await session.get(CostCode, code_id)
        if code is None or code.org_id != ctx.org_id:
            raise InvalidReference(f"core_cost_code {code_id}")
    location_id = values.get("location_id")
    if location_id is not None:
        location = await session.get(Location, location_id)
        if location is None or location.project_id != project_id:
            raise InvalidReference(f"core_location {location_id}")


async def create_location(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, data: LocationIn
) -> Location:
    await _project(session, ctx, project_id)
    await _check_code(session, Location, project_id, data.code)
    await _check_parent(session, Location, project_id, data.parent_id)
    record = Location(org_id=ctx.org_id, project_id=project_id, **data.model_dump())
    with ctx.acting():
        session.add(record)
        await session.flush()
    await session.refresh(record)  # numbers as stored (scale)
    return record


async def update_location(
    session: AsyncSession, ctx: ServiceContext, location_id: uuid.UUID, data: LocationUpdate
) -> Location:
    record = await _get(session, ctx, Location, location_id)
    changes = _changes(data)
    if "code" in changes:
        await _check_code(session, Location, record.project_id, str(changes["code"]), record.id)
    if "parent_id" in changes:
        parent = changes["parent_id"]
        assert parent is None or isinstance(parent, uuid.UUID)
        await _check_parent(session, Location, record.project_id, parent, record.id)
    return await _apply(session, ctx, record, changes)


async def create_work_item(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, data: WorkItemIn
) -> WorkItem:
    await _project(session, ctx, project_id)
    values = data.model_dump()
    await _check_code(session, WorkItem, project_id, data.code)
    await _check_parent(session, WorkItem, project_id, data.parent_id)
    await _check_item_refs(session, ctx, project_id, values)
    record = WorkItem(org_id=ctx.org_id, project_id=project_id, **values)
    with ctx.acting():
        session.add(record)
        await session.flush()
    await session.refresh(record)  # numbers as stored (scale)
    return record


async def update_work_item(
    session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID, data: WorkItemUpdate
) -> WorkItem:
    record = await _get(session, ctx, WorkItem, item_id)
    changes = _changes(data)
    if "code" in changes:
        await _check_code(session, WorkItem, record.project_id, str(changes["code"]), record.id)
    if "parent_id" in changes:
        parent = changes["parent_id"]
        assert parent is None or isinstance(parent, uuid.UUID)
        await _check_parent(session, WorkItem, record.project_id, parent, record.id)
    await _check_item_refs(session, ctx, record.project_id, changes)
    return await _apply(session, ctx, record, changes)


def _changes(data: BaseModel) -> dict[str, object]:
    changes = data.model_dump(exclude_unset=True)
    for name in REQUIRED:  # null means "unchanged" for required fields
        if name in changes and changes[name] is None:
            del changes[name]
    return changes


async def _apply[T: (Location, WorkItem)](
    session: AsyncSession, ctx: ServiceContext, record: T, changes: dict[str, object]
) -> T:
    with ctx.acting():
        for name, value in changes.items():
            setattr(record, name, value)
        await session.flush()
    await session.refresh(record)
    return record


async def delete_location(
    session: AsyncSession, ctx: ServiceContext, location_id: uuid.UUID
) -> None:
    await _delete(session, ctx, await _get(session, ctx, Location, location_id))


async def delete_work_item(session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID) -> None:
    await _delete(session, ctx, await _get(session, ctx, WorkItem, item_id))


async def _delete(session: AsyncSession, ctx: ServiceContext, record: Node) -> None:
    """Delete inside a savepoint: a RESTRICT refusal (children, references) becomes `in_use`."""
    try:
        async with session.begin_nested():
            with ctx.acting():
                await session.delete(record)
                await session.flush()
    except IntegrityError as error:
        raise InUse(record.code) from error

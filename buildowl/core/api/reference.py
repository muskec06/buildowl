"""/api/v1/parties, /api/v1/cost-codes, /api/v1/projects/{id}/locations|work-items: reference
lists for pickers and labels, the company card itself and a project's places and work items
(written with core.structure.write, see core/structure.py).

Any signed-in user of the org may read names; the full card needs core.parties.read and
writing it core.parties.write (see core/parties.py)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import any_, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import cost_codes, parties, structure
from buildowl.core.api.common import IdempotencyDep
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.context import NotFound, ServiceContext
from buildowl.core.cost_codes import CostCodeIn, CostCodeUpdate
from buildowl.core.models import CostCode, Location, Party, Project, WorkItem
from buildowl.core.parties import PartyCreate, PartyUpdate

router = APIRouter(prefix="/api/v1", tags=["reference"])

MAX_ROWS = 20000  # whole lists: a cut would hide records without a word


class PartyOut(BaseModel):
    id: uuid.UUID
    name: str
    roles: list[str]


class PartyDetailOut(PartyOut):
    tax_no: str | None
    phone: str | None
    email: str | None
    address: str | None
    note: str | None


def _detail(p: Party) -> PartyDetailOut:
    return PartyDetailOut(
        id=p.id, name=p.name, roles=list(p.roles), tax_no=p.tax_no, phone=p.phone,
        email=p.email, address=p.address, note=p.note,
    )  # fmt: skip


class CostCodeOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str


@router.get("/parties")
async def list_parties(
    session: SessionDep, ctx: ContextDep, role: str | None = Query(default=None, max_length=32)
) -> list[PartyOut]:
    query = select(Party).where(Party.org_id == ctx.org_id).order_by(Party.name).limit(MAX_ROWS)
    if role:
        query = query.where(literal(role) == any_(Party.roles))
    return [
        PartyOut(id=p.id, name=p.name, roles=list(p.roles)) for p in await session.scalars(query)
    ]


@router.post("/parties", status_code=status.HTTP_201_CREATED)
async def create_party(
    data: PartyCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> PartyDetailOut:
    party = await parties.create_party(session, ctx, data)
    return await idem.remember(201, _detail(party))


@router.get("/parties/{party_id}")
async def get_party(party_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> PartyDetailOut:
    return _detail(await parties.get_party(session, ctx, party_id))


@router.patch("/parties/{party_id}")
async def update_party(
    party_id: uuid.UUID, data: PartyUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> PartyDetailOut:  # fmt: skip
    party = await parties.update_party(session, ctx, party_id, data)
    return await idem.remember(200, _detail(party))


@router.get("/cost-codes")
async def list_cost_codes(
    session: SessionDep, ctx: ContextDep, roots_only: bool = False
) -> list[CostCodeOut]:
    query = (
        select(CostCode)
        .where(CostCode.org_id == ctx.org_id)
        .order_by(CostCode.sort_order, CostCode.code)
        .limit(MAX_ROWS)
    )
    if roots_only:
        query = query.where(CostCode.parent_id.is_(None))
    return [_cost_code(c) for c in await session.scalars(query)]


def _cost_code(c: CostCode) -> CostCodeOut:
    return CostCodeOut(id=c.id, parent_id=c.parent_id, code=c.code, name=c.name)


@router.post("/cost-codes", status_code=status.HTTP_201_CREATED)
async def create_cost_code(
    data: CostCodeIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> CostCodeOut:
    record = await cost_codes.create_cost_code(session, ctx, data)
    return await idem.remember(201, _cost_code(record))


@router.patch("/cost-codes/{cost_code_id}")
async def update_cost_code(
    cost_code_id: uuid.UUID, data: CostCodeUpdate, session: SessionDep, ctx: ContextDep
) -> CostCodeOut:
    return _cost_code(await cost_codes.update_cost_code(session, ctx, cost_code_id, data))


@router.delete("/cost-codes/{cost_code_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cost_code(
    cost_code_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> Response:
    await cost_codes.delete_cost_code(session, ctx, cost_code_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class LocationOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str
    kind: str | None
    sort_order: int


class WorkItemOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str
    unit: str | None
    quantity: Decimal | None
    weight: Decimal | None
    cost_code_id: uuid.UUID | None
    location_id: uuid.UUID | None


def _location(r: Location) -> LocationOut:
    return LocationOut(id=r.id, parent_id=r.parent_id, code=r.code, name=r.name, kind=r.kind,
                       sort_order=r.sort_order)  # fmt: skip


def _work_item(r: WorkItem) -> WorkItemOut:
    return WorkItemOut(
        id=r.id, parent_id=r.parent_id, code=r.code, name=r.name, unit=r.unit,
        quantity=r.quantity, weight=r.weight, cost_code_id=r.cost_code_id,
        location_id=r.location_id,
    )  # fmt: skip


async def _visible_project(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> None:
    """Names of a project's places and work items: anyone with a role on it (or org-wide)."""
    project = await session.get(Project, project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    if not ctx.org_permissions and project_id not in ctx.project_permissions:
        raise NotFound("project not found")


@router.get("/projects/{project_id}/locations")
async def list_locations(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[LocationOut]:
    await _visible_project(session, ctx, project_id)
    rows = await session.scalars(
        select(Location)
        .where(Location.org_id == ctx.org_id, Location.project_id == project_id)
        .order_by(Location.sort_order, Location.code)
        .limit(MAX_ROWS)
    )
    return [_location(r) for r in rows]


@router.get("/projects/{project_id}/work-items")
async def list_work_items(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[WorkItemOut]:
    await _visible_project(session, ctx, project_id)
    rows = await session.scalars(
        select(WorkItem)
        .where(WorkItem.org_id == ctx.org_id, WorkItem.project_id == project_id)
        .order_by(WorkItem.code)
        .limit(MAX_ROWS)
    )
    return [_work_item(r) for r in rows]


@router.post("/projects/{project_id}/locations", status_code=status.HTTP_201_CREATED)
async def create_location(
    project_id: uuid.UUID, data: structure.LocationIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> LocationOut:  # fmt: skip
    record = await structure.create_location(session, ctx, project_id, data)
    return await idem.remember(201, _location(record))


@router.patch("/locations/{location_id}")
async def update_location(
    location_id: uuid.UUID, data: structure.LocationUpdate, session: SessionDep,
    ctx: ContextDep, idem: IdempotencyDep,
) -> LocationOut:  # fmt: skip
    record = await structure.update_location(session, ctx, location_id, data)
    return await idem.remember(200, _location(record))


@router.delete("/locations/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location(location_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> Response:
    await structure.delete_location(session, ctx, location_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/projects/{project_id}/work-items", status_code=status.HTTP_201_CREATED)
async def create_work_item(
    project_id: uuid.UUID, data: structure.WorkItemIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> WorkItemOut:  # fmt: skip
    record = await structure.create_work_item(session, ctx, project_id, data)
    return await idem.remember(201, _work_item(record))


@router.patch("/work-items/{item_id}")
async def update_work_item(
    item_id: uuid.UUID, data: structure.WorkItemUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> WorkItemOut:  # fmt: skip
    record = await structure.update_work_item(session, ctx, item_id, data)
    return await idem.remember(200, _work_item(record))


@router.delete("/work-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_work_item(item_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> Response:
    await structure.delete_work_item(session, ctx, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

"""/api/v1/parties, /api/v1/cost-codes, /api/v1/projects/{id}/locations|work-items: reference
lists for pickers and labels, and the company card itself.

Any signed-in user of the org may read names; the full card needs core.parties.read and
writing it core.parties.write (see core/parties.py)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status
from pydantic import BaseModel
from sqlalchemy import any_, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import parties
from buildowl.core.api.common import IdempotencyDep
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.context import NotFound, ServiceContext
from buildowl.core.models import CostCode, Location, Party, Project, WorkItem
from buildowl.core.parties import PartyCreate, PartyUpdate

router = APIRouter(prefix="/api/v1", tags=["reference"])

MAX_ROWS = 2000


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
    return [
        CostCodeOut(id=c.id, parent_id=c.parent_id, code=c.code, name=c.name)
        for c in await session.scalars(query)
    ]


class LocationOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str
    kind: str | None


class WorkItemOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str
    unit: str | None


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
    return [
        LocationOut(id=r.id, parent_id=r.parent_id, code=r.code, name=r.name, kind=r.kind)
        for r in rows
    ]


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
    return [
        WorkItemOut(id=r.id, parent_id=r.parent_id, code=r.code, name=r.name, unit=r.unit)
        for r in rows
    ]

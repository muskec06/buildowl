"""/api/v1/parties, /api/v1/cost-codes: read-only reference lists for pickers and labels.

Any signed-in user of the org may read names (no amounts, no contact details)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import any_, literal, select

from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.models import CostCode, Party

router = APIRouter(prefix="/api/v1", tags=["reference"])

MAX_ROWS = 2000


class PartyOut(BaseModel):
    id: uuid.UUID
    name: str
    roles: list[str]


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

"""contract HTTP endpoints under /api/v1/contract/ (mounted from the manifest).

Approve / return / cancel / comments / history are the shared /api/v1/documents endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.api.common import (
    MAX_PAGE,
    ApiError,
    IdempotencyDep,
    Page,
    decode_cursor,
    encode_cursor,
    require_aware,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Org
from buildowl.core.permissions import mask_amounts
from buildowl.modules.contract import service
from buildowl.modules.contract.models import Contract
from buildowl.modules.contract.schemas import (
    ContractCreate,
    ContractFilter,
    ContractOut,
    ContractSummaryOut,
    ContractUpdate,
)

router = APIRouter(prefix="/api/v1/contract", tags=["contract"])


class ContractDetailOut(BaseModel):
    contract: ContractOut
    document: DocumentOut
    summary: ContractSummaryOut


class CorrectionIn(BaseModel):
    reason: Annotated[str, Field(min_length=1, max_length=2000)]
    changes: ContractUpdate = ContractUpdate()


def _out(ctx: ServiceContext, c: Contract, doc: Document, changed_at: datetime) -> ContractOut:
    out = ContractOut(
        id=c.id, project_id=c.project_id, number=c.number, party_id=c.party_id,
        unit_id=c.unit_id, contract_date=c.contract_date,
        site_handover_date=c.site_handover_date, end_date=c.end_date, amount=c.amount,
        extra_work=c.extra_work, advance=c.advance, barter_amount=c.barter_amount,
        special_terms=c.special_terms, retention_rate=c.retention_rate,
        overhead_rate=c.overhead_rate, vat_rate=c.vat_rate,
        withholding_rate=c.withholding_rate, stamp_rate=c.stamp_rate, document_id=doc.id,
        number_series=doc.number, status=doc.status, changed_at=changed_at,
    )  # fmt: skip
    return mask_amounts(out, ctx, c.project_id)


def _changed(c: Contract, doc: Document) -> datetime:
    return max(c.updated_at, doc.updated_at)


def _domain(exc: Exception) -> ApiError:
    if isinstance(exc, service.DuplicateNumber):
        return ApiError(status.HTTP_409_CONFLICT, "duplicate_number")
    return ApiError(status.HTTP_409_CONFLICT, "contract_has_claims")


async def _today(session: AsyncSession, ctx: ServiceContext) -> datetime:
    org = await session.get(Org, ctx.org_id)
    return datetime.now(ZoneInfo(org.timezone if org else "Europe/Istanbul"))


@router.get("/contracts")
async def list_contracts(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[ContractFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[ContractOut]:
    require_aware(filters.updated_after)
    after = decode_cursor(cursor) if cursor else None
    rows = await service.list_contracts(session, ctx, filters, after=after, limit=limit + 1)
    items = [_out(ctx, c, d, at) for c, d, at in rows[:limit]]
    more = len(rows) > limit
    return Page(
        items=items,
        next_cursor=encode_cursor(items[-1].changed_at, items[-1].id) if more else None,
    )


@router.post("/contracts", status_code=status.HTTP_201_CREATED)
async def create_contract(
    data: ContractCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> ContractOut:
    try:
        contract = await service.create_contract(session, ctx, data)
    except service.DuplicateNumber as exc:
        raise _domain(exc) from None
    _, doc = await service.get_contract(session, ctx, contract.id)
    return await idem.remember(201, _out(ctx, contract, doc, _changed(contract, doc)))


@router.get("/contracts/{contract_id}")
async def get_contract(
    contract_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> ContractDetailOut:
    contract, doc = await service.get_contract(session, ctx, contract_id)
    today = (await _today(session, ctx)).date()
    return ContractDetailOut(
        contract=_out(ctx, contract, doc, _changed(contract, doc)),
        document=await document_out(session, ctx, doc),
        summary=await service.contract_summary(session, ctx, contract_id, today),
    )


@router.patch("/contracts/{contract_id}")
async def update_contract(
    contract_id: uuid.UUID, data: ContractUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ContractOut:  # fmt: skip
    try:
        contract = await service.update_contract(session, ctx, contract_id, data)
    except service.DuplicateNumber as exc:
        raise _domain(exc) from None
    _, doc = await service.get_contract(session, ctx, contract.id)
    return await idem.remember(200, _out(ctx, contract, doc, _changed(contract, doc)))


@router.post("/contracts/{contract_id}/submit")
async def submit_contract(
    contract_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_contract(session, ctx, contract_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/contracts/{contract_id}/correct", status_code=status.HTTP_201_CREATED)
async def correct_contract(
    contract_id: uuid.UUID, body: CorrectionIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ContractOut:  # fmt: skip
    try:
        new, doc = await service.correct_contract(
            session, ctx, contract_id, body.changes, body.reason
        )
    except (service.DuplicateNumber, service.HasClaims) as exc:
        raise _domain(exc) from None
    return await idem.remember(201, _out(ctx, new, doc, _changed(new, doc)))

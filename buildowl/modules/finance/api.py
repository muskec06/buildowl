"""finance HTTP endpoints under /api/v1/finance/ (mounted from the manifest).

Approve / return / cancel / comments / history are the shared /api/v1/documents endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import PaymentMethod, allocated_total, unallocated
from buildowl.core.api.common import (
    MAX_PAGE,
    IdempotencyDep,
    Page,
    decode_cursor,
    encode_cursor,
    require_aware,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document
from buildowl.core.permissions import mask_amounts
from buildowl.modules.finance import service
from buildowl.modules.finance.models import Payment
from buildowl.modules.finance.schemas import (
    AllocationOut,
    PaymentCreate,
    PaymentFilter,
    PaymentOut,
    PaymentUpdate,
)

router = APIRouter(prefix="/api/v1/finance", tags=["finance"])


class PaymentDetailOut(BaseModel):
    payment: PaymentOut
    document: DocumentOut
    allocations: list[AllocationOut]


def _out(
    ctx: ServiceContext, p: Payment, doc: Document, changed_at: datetime, allocated: Decimal
) -> PaymentOut:
    out = PaymentOut(
        id=p.id, project_id=p.project_id, party_id=p.party_id, payment_date=p.payment_date,
        amount=p.amount, method=PaymentMethod(p.method), reference=p.reference,
        description=p.description, allocated=allocated,
        unallocated=unallocated(p.amount, [allocated]), document_id=doc.id,
        number_series=doc.number, status=doc.status, changed_at=changed_at,
    )  # fmt: skip
    return mask_amounts(out, ctx, p.project_id)


async def _detail(
    session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID
) -> PaymentDetailOut:
    payment, doc, allocations = await service.get_payment(session, ctx, payment_id)
    rows = await service.allocation_status(session, ctx, allocations)
    allocated = allocated_total(a.amount for a in allocations)
    items = [
        AllocationOut.model_validate(
            {
                "kind": a.kind,
                "target_id": a.target_id,
                "contract_id": a.contract_id,
                "amount": a.amount,
                "due": due,
                "open": open_,
                "exceeds_debt": exceeds,
            }
        )
        for a, due, open_, exceeds in rows
    ]
    return PaymentDetailOut(
        payment=_out(ctx, payment, doc, max(payment.updated_at, doc.updated_at), allocated),
        document=await document_out(session, ctx, doc),
        allocations=[mask_amounts(i, ctx, payment.project_id) for i in items],
    )


@router.get("/payments")
async def list_payments(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[PaymentFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[PaymentOut]:
    require_aware(filters.updated_after)
    after = decode_cursor(cursor) if cursor else None
    rows = await service.list_payments(session, ctx, filters, after=after, limit=limit + 1)
    items = [_out(ctx, p, d, at, a) for p, d, at, a in rows[:limit]]
    more = len(rows) > limit
    return Page(
        items=items,
        next_cursor=encode_cursor(items[-1].changed_at, items[-1].id) if more else None,
    )


@router.post("/payments", status_code=status.HTTP_201_CREATED)
async def create_payment(
    data: PaymentCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> PaymentDetailOut:
    payment = await service.create_payment(session, ctx, data)
    return await idem.remember(201, await _detail(session, ctx, payment.id))


@router.get("/payments/{payment_id}")
async def get_payment(
    payment_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> PaymentDetailOut:
    return await _detail(session, ctx, payment_id)


@router.patch("/payments/{payment_id}")
async def update_payment(
    payment_id: uuid.UUID, data: PaymentUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> PaymentDetailOut:  # fmt: skip
    await service.update_payment(session, ctx, payment_id, data)
    return await idem.remember(200, await _detail(session, ctx, payment_id))


@router.post("/payments/{payment_id}/submit")
async def submit_payment(
    payment_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_payment(session, ctx, payment_id)
    return await idem.remember(200, await document_out(session, ctx, doc))

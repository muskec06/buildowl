"""finance HTTP endpoints under /api/v1/finance/ (mounted from the manifest).

Approve / return / cancel / comments / history are the shared /api/v1/documents endpoints."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    CashSource,
    ChequeDirection,
    ChequeStatus,
    PaymentMethod,
    allocated_total,
    unallocated,
)
from buildowl.core.api.common import (
    MAX_PAGE,
    XLSX_ROUTE,
    IdempotencyDep,
    Page,
    XlsxColumns,
    list_out,
    page_start,
    require_aware,
    xlsx_response,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document
from buildowl.core.orgtime import local_today
from buildowl.core.permissions import AMOUNTS_READ, mask_amounts
from buildowl.modules.finance import cashflow, cheques, list_export, service
from buildowl.modules.finance.models import Cheque, Payment
from buildowl.modules.finance.schemas import (
    AllocationOut,
    CashFlowOut,
    CashFlowQuery,
    CashMonthOut,
    CashSourceOut,
    ChequeCreate,
    ChequeEventOut,
    ChequeFilter,
    ChequeMove,
    ChequeOut,
    PaymentCreate,
    PaymentFilter,
    PaymentOut,
    PaymentUpdate,
    TargetOut,
    TargetQuery,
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
                "due": t.due if t else None,
                "open": open_,
                "exceeds_debt": exceeds,
                "contract_no": t.contract_no if t else None,
                "period_end": t.period_end if t else None,
                "claim_no": t.claim_no if t else None,
                "order_no": t.order_no if t else None,
                "expense_no": t.expense_no if t else None,
            }
        )
        for a, t, open_, exceeds in rows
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
    after = page_start(cursor, filters)
    rows = await service.list_payments(session, ctx, filters, after=after, limit=limit + 1)
    items = [_out(ctx, p, d, at, a) for p, d, at, a in rows[:limit]]
    return list_out(items, filters, after, more=len(rows) > limit)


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


@router.get("/targets")
async def payment_targets(
    session: SessionDep, ctx: ContextDep, query: Annotated[TargetQuery, Query()]
) -> list[TargetOut]:
    rows = await service.open_targets(
        session, ctx, query.project_id, query.party_id, query.payment_id
    )
    out = [
        TargetOut.model_validate(
            {
                "kind": t.kind,
                "target_id": t.id,
                "contract_id": t.contract_id,
                "contract_no": t.contract_no,
                "period_end": t.period_end,
                "claim_no": t.claim_no,
                "order_no": t.order_no,
                "expense_no": t.expense_no,
                "due": t.due,
                "allocated": allocated,
                "open": left,
            }
        )
        for t, allocated, left in rows
    ]
    return [mask_amounts(o, ctx, query.project_id) for o in out]


@router.post("/payments/{payment_id}/submit")
async def submit_payment(
    payment_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_payment(session, ctx, payment_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


# --- cheques ---------------------------------------------------------------------------


class ChequeDetailOut(BaseModel):
    cheque: ChequeOut
    history: list[ChequeEventOut]


def _cheque_out(ctx: ServiceContext, c: Cheque, today: date) -> ChequeOut:
    out = ChequeOut(
        id=c.id, direction=ChequeDirection(c.direction), project_id=c.project_id, bank=c.bank,
        cheque_no=c.cheque_no, drawer=c.drawer, party_id=c.party_id, due_date=c.due_date,
        amount=c.amount, status=ChequeStatus(c.status), payment_id=c.payment_id, note=c.note,
        overdue=cheques.overdue(c, today), next_statuses=cheques.next_statuses(c),
        changed_at=c.updated_at,
    )  # fmt: skip
    return mask_amounts(out, ctx, c.project_id)


async def _cheque_detail(
    session: AsyncSession, ctx: ServiceContext, cheque_id: uuid.UUID
) -> ChequeDetailOut:
    cheque, events = await cheques.get_cheque(session, ctx, cheque_id)
    today = await local_today(session, ctx.org_id)
    history = [
        ChequeEventOut(
            from_status=ChequeStatus(e.from_status) if e.from_status else None,
            to_status=ChequeStatus(e.to_status),
            on=e.on,
            party_id=e.party_id,
            actor_id=e.actor_id,
            note=e.note,
            recorded_at=e.created_at,
        )
        for e in events
    ]
    return ChequeDetailOut(cheque=_cheque_out(ctx, cheque, today), history=history)


@router.get("/cheques")
async def list_cheques(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[ChequeFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[ChequeOut]:
    require_aware(filters.updated_after)
    after = page_start(cursor, filters)
    today = await local_today(session, ctx.org_id)
    rows = await cheques.list_cheques(session, ctx, filters, today, after=after, limit=limit + 1)
    items = [_cheque_out(ctx, c, today) for c in rows[:limit]]
    return list_out(items, filters, after, more=len(rows) > limit)


@router.post("/cheques", status_code=status.HTTP_201_CREATED)
async def create_cheque(
    data: ChequeCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> ChequeDetailOut:
    cheque = await cheques.create_cheque(session, ctx, data)
    return await idem.remember(201, await _cheque_detail(session, ctx, cheque.id))


@router.get("/cheques/{cheque_id}")
async def get_cheque(cheque_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> ChequeDetailOut:
    return await _cheque_detail(session, ctx, cheque_id)


@router.post("/cheques/{cheque_id}/status")
async def move_cheque(
    cheque_id: uuid.UUID, data: ChequeMove, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ChequeDetailOut:  # fmt: skip
    await cheques.move_cheque(session, ctx, cheque_id, data)
    return await idem.remember(200, await _cheque_detail(session, ctx, cheque_id))


# --- cash flow -------------------------------------------------------------------------


@router.get("/cash-flow")
async def cash_flow(
    session: SessionDep, ctx: ContextDep, query: Annotated[CashFlowQuery, Query()]
) -> CashFlowOut:
    flow = await cashflow.project_cash_flow(
        session, ctx, query.project_id, query.date_from, query.date_to
    )
    amounts = ctx.can(AMOUNTS_READ, query.project_id)

    def sources(rows: list[CashSource]) -> list[CashSourceOut]:
        out = [CashSourceOut.model_validate(x, from_attributes=True) for x in rows]
        return out if amounts else [mask_amounts(x, ctx, query.project_id) for x in out]

    out = CashFlowOut(
        project_id=query.project_id, opening=flow.opening, paid=flow.paid,
        scheduled=flow.scheduled, total=flow.total, open_debt=flow.open_debt,
        sources=sources(flow.sources),
        months=[CashMonthOut(month=m.month, paid=m.paid, scheduled=m.scheduled, total=m.total,
                             cumulative=m.cumulative, sources=sources(m.sources))
                for m in flow.months],
    )  # fmt: skip
    if not amounts:
        out = mask_amounts(out, ctx, query.project_id).model_copy(
            update={"months": [mask_amounts(m, ctx, query.project_id) for m in out.months]}
        )
    return out


async def cash_flow_tool(
    session: AsyncSession, ctx: ServiceContext, query: CashFlowQuery
) -> CashFlowOut:
    """Assistant tool `finance.cash_flow`: the same figures as the endpoint (D-133)."""
    return await cash_flow(session, ctx, query)


@router.get("/cash-flow.xlsx", **XLSX_ROUTE)
async def cash_flow_xlsx(
    session: SessionDep, ctx: ContextDep, query: Annotated[CashFlowQuery, Query()],
    lang: Literal["tr", "en"] = "tr",
) -> Response:  # fmt: skip
    flow = await cashflow.project_cash_flow(
        session, ctx, query.project_id, query.date_from, query.date_to
    )
    data = cashflow.to_xlsx(flow, amounts=ctx.can(AMOUNTS_READ, query.project_id), locale=lang)
    return xlsx_response("nakit-akisi.xlsx", data)


# --- list export (the web list view: columns, text filter, sort) ----------------------


@router.get("/export/payments.xlsx", **XLSX_ROUTE)
async def export_payments(
    session: SessionDep, ctx: ContextDep, filters: Annotated[PaymentFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.payments_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("odemeler.xlsx", data)


@router.get("/export/cheques.xlsx", **XLSX_ROUTE)
async def export_cheques(
    session: SessionDep, ctx: ContextDep, filters: Annotated[ChequeFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.cheques_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("cekler.xlsx", data)

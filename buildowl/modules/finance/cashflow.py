"""Project cash out-flow (VAT included): which payments and cheques are cash items (D-105).

- An approved payment is paid on its payment date, unless it is settled by a cheque we
  issued: then the cheque is the item (money leaves on the cheque's due date).
- A cheque we issued is an item on its due date: paid once its status is paid, scheduled
  while still out; returned and bounced cheques never took money out.
- Each item is split by what its payment settles (allocations); the rest is `other`.
- Open debt: approved claims (from the claims owner, provider `finance.claim_payables`)
  minus approved payment allocations to them.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    SOURCES,
    CashFlow,
    CashItem,
    CashKind,
    CashSource,
    ChequeDirection,
    ChequeStatus,
    PaymentKind,
    allocated_total,
    cash_flow,
    split_item,
)
from buildowl.core import documents
from buildowl.core.context import NotFound, ServiceContext, check_org, require
from buildowl.core.i18n import translate
from buildowl.core.models import Document, Project
from buildowl.core.providers import gather
from buildowl.core.xlsx import Column, Row, write_table
from buildowl.modules.finance.models import Allocation, Cheque, Payment
from buildowl.modules.finance.service import PAYMENT_DOC, READ, live_allocations

PAYABLES = "finance.claim_payables"


async def cash_items(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> list[CashItem]:
    payments = (
        await session.execute(
            select(Payment.id, Payment.payment_date, Payment.amount)
            .join(Document, (Document.entity_id == Payment.id) & (Document.doc_type == PAYMENT_DOC))
            .where(
                Payment.org_id == ctx.org_id,
                Payment.project_id == project_id,
                Document.status == documents.Status.APPROVED,
            )
        )
    ).all()
    ours = list(
        await session.scalars(
            select(Cheque).where(
                Cheque.org_id == ctx.org_id,
                Cheque.project_id == project_id,
                Cheque.direction == ChequeDirection.ISSUED,
            )
        )
    )
    by_cheque = {c.payment_id for c in ours if c.payment_id is not None}
    settles: defaultdict[uuid.UUID | None, list[tuple[PaymentKind, Decimal]]] = defaultdict(list)
    for a in await session.scalars(
        live_allocations(Payment.org_id == ctx.org_id, Payment.project_id == project_id).order_by(
            Allocation.created_at, Allocation.id
        )
    ):
        settles[a.payment_id].append((PaymentKind(a.kind), a.amount))
    items = [
        item
        for pid, on, amount in payments
        if pid not in by_cheque
        for item in split_item(on, amount, CashKind.PAID, settles[pid])
    ]
    for c in ours:
        if c.status in (ChequeStatus.RETURNED, ChequeStatus.BOUNCED):
            continue
        kind = CashKind.PAID if c.status == ChequeStatus.PAID else CashKind.SCHEDULED
        items += split_item(c.due_date, c.amount, kind, settles[c.payment_id])
    return items


async def open_debt(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> Decimal:
    payables: dict[uuid.UUID, Decimal] = {}
    for answer in await gather(session, ctx, PAYABLES, project_id=project_id):
        payables.update(answer)
    if not payables:
        return Decimal(0)
    paid = await session.scalars(
        select(Allocation.amount)
        .join(Payment, Payment.id == Allocation.payment_id)
        .join(Document, (Document.entity_id == Payment.id) & (Document.doc_type == PAYMENT_DOC))
        .where(
            Allocation.org_id == ctx.org_id,
            Allocation.kind == PaymentKind.CLAIM,
            Allocation.target_id.in_(payables),
            Document.status == documents.Status.APPROVED,
        )
    )
    return allocated_total(payables.values()) - allocated_total(paid)


async def project_cash_flow(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID,
    start: date | None = None, end: date | None = None,
) -> CashFlow:  # fmt: skip
    require(ctx, READ, project_id)
    project = await session.get(Project, project_id)
    if project is None:
        raise NotFound("project not found")
    check_org(ctx, project.org_id)
    items = await cash_items(session, ctx, project_id)
    debt = await open_debt(session, ctx, project_id)
    return cash_flow(items, start=start, end=end, open_debt=debt)


COLUMNS = (
    Column("month", "finance.cashflow.month", "date"),
    Column("paid", "finance.cashflow.paid", "money"),
    Column("scheduled", "finance.cashflow.scheduled", "money"),
    Column("total", "finance.cashflow.total", "money"),
    Column("cumulative", "finance.cashflow.cumulative", "money"),
    *(Column(s.value, f"finance.cashflow.source.{s.value}", "money") for s in SOURCES),
)


def to_xlsx(flow: CashFlow, *, amounts: bool, locale: str = "tr") -> bytes:
    """Month rows (total, then the same total by what it settles), then the opening
    balance and the open claim debt; money left empty without core.amounts.read."""
    cols = [Column(c.key, translate(c.header, locale), c.kind) for c in COLUMNS]

    def m(value: Decimal) -> Decimal | None:
        return value if amounts else None

    def split(sources: list[CashSource]) -> Row:
        found = {x.source.value: x.total for x in sources}
        return {s.value: m(found.get(s.value, Decimal(0))) for s in SOURCES}

    rows: list[Row] = [
        {"month": x.month, "paid": m(x.paid), "scheduled": m(x.scheduled), "total": m(x.total),
         "cumulative": m(x.cumulative), **split(x.sources)}
        for x in flow.months
    ]  # fmt: skip
    rows.append({"month": None, "paid": m(flow.paid), "scheduled": m(flow.scheduled),
                 "total": m(flow.total), "cumulative": None, **split(flow.sources)})  # fmt: skip
    rows.append(
        {"month": translate("finance.cashflow.opening", locale), "cumulative": m(flow.opening)}
    )
    rows.append(
        {"month": translate("finance.cashflow.open_debt", locale), "cumulative": m(flow.open_debt)}
    )
    return write_table(translate("finance.cashflow.title", locale), cols, rows)

"""finance service: other modules call only this; permission checks here.

Payments are allocated to targets other modules own (contract claims and advances). Their
facts arrive through the provider `finance.payment_targets`; contract reads payments back
through `contract.payments` (core/providers, D-103). Amount rules are buildowl.calc.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import Payment as PaymentFact
from buildowl.calc import (
    PaymentKind,
    PaymentMethod,
    PaymentTarget,
    allocated_total,
    allocation_exceeds_debt,
    target_open,
    unallocated,
)
from buildowl.core import documents
from buildowl.core.audit import delete_rows
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.events import Event
from buildowl.core.listing import ListColumn, Start, list_page, status_column
from buildowl.core.models import Document, Party, Project
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.providers import gather
from buildowl.modules.finance.models import Allocation, Payment
from buildowl.modules.finance.schemas import (
    AllocationIn,
    PaymentCreate,
    PaymentFilter,
    PaymentUpdate,
)

PAYMENT_DOC = "finance.payment"
TARGETS = "finance.payment_targets"
OPEN_TARGETS = "finance.open_targets"
LIVE = (documents.Status.DRAFT, documents.Status.PENDING, documents.Status.APPROVED)
READ, WRITE = "finance.read", "finance.payment.write"

type TargetKey = tuple[str, uuid.UUID]


class AllocationExceedsPayment(Conflict):
    """The allocations add up to more than the payment."""

    code = "allocation_exceeds_payment"


class InvalidTarget(Conflict):
    """Allocation target missing, cancelled, or of another project or party."""

    code = "invalid_allocation_target"


class TargetHasPayments(Conflict):
    """A claim or contract that live payments settle cannot be cancelled (D-103)."""

    code = "target_has_payments"


# --- helpers ---------------------------------------------------------------------------


async def _get_payment(
    session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID, permission: str
) -> Payment:
    payment = await session.get(Payment, payment_id)
    if payment is None:
        raise NotFound("payment not found")
    check_org(ctx, payment.org_id)
    require(ctx, permission, payment.project_id)
    return payment


async def _check_refs(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, party_id: uuid.UUID
) -> None:
    project = await session.get(Project, project_id)
    party = await session.get(Party, party_id)
    for record in (project, party):
        if record is not None:
            check_org(ctx, record.org_id)
    if project is None or party is None:
        raise NotFound("project or party not found")


async def targets(
    session: AsyncSession, ctx: ServiceContext, keys: Iterable[TargetKey]
) -> dict[TargetKey, PaymentTarget]:
    """Facts of allocation targets from the modules that own them (missing = unknown)."""
    wanted = list(dict.fromkeys(keys))
    found: dict[TargetKey, PaymentTarget] = {}
    if wanted:
        for answer in await gather(session, ctx, TARGETS, keys=wanted):
            found.update(answer)
    return found


async def _check_allocations(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, party_id: uuid.UUID,
    amount: Decimal, allocations: Sequence[AllocationIn],
) -> dict[TargetKey, PaymentTarget]:  # fmt: skip
    # A cancel of a target waits for this payment (and then meets its veto), or this waits for it.
    await documents.lock_entities(
        session, ctx.org_id, [a.target_id for a in allocations], share=True
    )
    found = await targets(session, ctx, [(a.kind, a.target_id) for a in allocations])
    for a in allocations:
        t = found.get((a.kind, a.target_id))
        if t is None or not t.live or t.project_id != project_id or t.party_id != party_id:
            raise InvalidTarget(f"{a.kind}:{a.target_id}")
    if unallocated(amount, [a.amount for a in allocations]) < 0:
        raise AllocationExceedsPayment(str(amount))
    return found


def _add_allocations(
    session: AsyncSession, ctx: ServiceContext, payment: Payment,
    allocations: Sequence[AllocationIn], found: Mapping[TargetKey, PaymentTarget],
) -> None:  # fmt: skip
    for a in allocations:
        session.add(
            Allocation(
                org_id=ctx.org_id, payment_id=payment.id, kind=a.kind, target_id=a.target_id,
                contract_id=found[(a.kind, a.target_id)].contract_id, amount=a.amount,
            )
        )  # fmt: skip


async def allocations_of(session: AsyncSession, payment_id: uuid.UUID) -> list[Allocation]:
    return list(
        await session.scalars(
            select(Allocation)
            .where(Allocation.payment_id == payment_id)
            .order_by(Allocation.created_at, Allocation.id)
        )
    )


def _live_allocations(*conditions: ColumnElement[bool]) -> Select[Allocation]:
    return (
        select(Allocation)
        .join(Payment, Payment.id == Allocation.payment_id)
        .join(Document, (Document.entity_id == Payment.id) & (Document.doc_type == PAYMENT_DOC))
        .where(Document.status.in_(LIVE), *conditions)
    )


# --- payments --------------------------------------------------------------------------


async def create_payment(
    session: AsyncSession, ctx: ServiceContext, data: PaymentCreate
) -> Payment:
    require(ctx, WRITE, data.project_id)
    await _check_refs(session, ctx, data.project_id, data.party_id)
    found = await _check_allocations(
        session, ctx, data.project_id, data.party_id, data.amount, data.allocations
    )
    payment = Payment(org_id=ctx.org_id, **data.model_dump(exclude={"allocations"}))
    with ctx.acting():
        session.add(payment)
        await session.flush()
        _add_allocations(session, ctx, payment, data.allocations, found)
        await documents.create_document(session, ctx, PAYMENT_DOC, payment.id, payment.project_id)
    return payment


async def get_payment(
    session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID
) -> tuple[Payment, Document, list[Allocation]]:
    payment = await _get_payment(session, ctx, payment_id, READ)
    doc = await documents.get_document(session, ctx, PAYMENT_DOC, payment.id)
    return payment, doc, await allocations_of(session, payment.id)


async def update_payment(
    session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID, data: PaymentUpdate
) -> Payment:
    """Change a draft payment; allocations are checked again against the new amount/party."""
    payment = await _get_payment(session, ctx, payment_id, WRITE)
    documents.ensure_editable(await documents.lock_document(session, ctx, PAYMENT_DOC, payment))
    changes = data.model_dump(exclude_unset=True, exclude={"allocations"})
    party_id = changes.get("party_id", payment.party_id)
    await _check_refs(session, ctx, payment.project_id, party_id)
    if data.allocations is not None:
        wanted = data.allocations
    else:
        wanted = [
            AllocationIn.model_validate(
                {"kind": a.kind, "target_id": a.target_id, "amount": a.amount}
            )
            for a in await allocations_of(session, payment.id)
        ]
    amount = changes.get("amount", payment.amount)
    found = await _check_allocations(session, ctx, payment.project_id, party_id, amount, wanted)
    with ctx.acting():
        for name, value in changes.items():
            setattr(payment, name, value)
        if data.allocations is not None:
            await delete_rows(
                session, select(Allocation).where(Allocation.payment_id == payment.id)
            )
            _add_allocations(session, ctx, payment, wanted, found)
        await session.flush()
    session.expire(payment)
    await session.refresh(payment)
    return payment


async def submit_payment(
    session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID
) -> Document:
    """Send for approval; approval limits use the payment amount (VAT included)."""
    payment = await _get_payment(session, ctx, payment_id, WRITE)
    doc = await documents.lock_document(session, ctx, PAYMENT_DOC, payment)
    return await documents.submit(session, ctx, doc, amount=payment.amount)


def _readable_projects(ctx: ServiceContext) -> list[uuid.UUID] | None:
    if ctx.can(READ):
        return None
    return [pid for pid, perms in ctx.project_permissions.items() if READ in perms]


async def list_payments(
    session: AsyncSession, ctx: ServiceContext, filters: PaymentFilter, *,
    after: Start | None = None, limit: int = 50,
) -> list[tuple[Payment, Document, datetime, Decimal]]:  # fmt: skip
    """Payments with document, change time and allocated total; newest change first."""
    changed = func.greatest(Payment.updated_at, Document.updated_at).label("changed_at")
    allocated = (
        select(func.coalesce(func.sum(Allocation.amount), 0))
        .where(Allocation.payment_id == Payment.id)
        .scalar_subquery()
    )
    query = (
        select(Payment, Document, changed, allocated)
        .join(Document, (Document.entity_id == Payment.id) & (Document.doc_type == PAYMENT_DOC))
        .where(Payment.org_id == ctx.org_id)
    )
    if filters.project_id is not None:
        require(ctx, READ, filters.project_id)
        query = query.where(Payment.project_id == filters.project_id)
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Payment.project_id.in_(projects))
    if filters.party_id is not None:
        query = query.where(Payment.party_id == filters.party_id)
    if filters.contract_id is not None:
        query = query.where(
            select(Allocation.id)
            .where(
                (Allocation.payment_id == Payment.id)
                & (Allocation.contract_id == filters.contract_id)
            )
            .exists()
        )
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    if filters.date_from is not None:
        query = query.where(Payment.payment_date >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(Payment.payment_date <= filters.date_to)
    if filters.updated_after is not None:
        query = query.where(changed > filters.updated_after)
    query = query.outerjoin(Party, Party.id == Payment.party_id)
    columns = {
        "payment_date": ListColumn(Payment.payment_date, "date"),
        "party": ListColumn(Party.name),
        "method": ListColumn(
            Payment.method, labels={m.value: f"payment.method.{m}" for m in PaymentMethod}
        ),
        "reference": ListColumn(Payment.reference),
        "number_series": ListColumn(Document.number),
        "amount": ListColumn(Payment.amount, "money"),
        "unallocated": ListColumn(Payment.amount - allocated, "money"),
        "status": status_column(Document.status),
    }
    query = list_page(
        query, filters, columns, changed=changed, key=Payment.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip
    return [(p, d, at, Decimal(a)) for p, d, at, a in (await session.execute(query)).all()]


async def _live_paid(
    session: AsyncSession, keys: Sequence[TargetKey], exclude_payment: uuid.UUID | None = None
) -> defaultdict[TargetKey, list[Decimal]]:
    """Live allocation amounts per target (optionally without one payment's own)."""
    live: defaultdict[TargetKey, list[Decimal]] = defaultdict(list)
    if keys:
        conditions: list[ColumnElement[bool]] = [Allocation.target_id.in_({k[1] for k in keys})]
        if exclude_payment is not None:
            conditions.append(Allocation.payment_id != exclude_payment)
        for row in await session.scalars(_live_allocations(*conditions)):
            live[(row.kind, row.target_id)].append(row.amount)
    return live


async def allocation_status(
    session: AsyncSession, ctx: ServiceContext, allocations: Sequence[Allocation]
) -> list[tuple[Allocation, PaymentTarget | None, Decimal | None, bool]]:
    """Per allocation: its target (None when the owner module is off), what is still open on
    it after every live allocation (calc), and the allocation_exceeds_debt warning."""
    keys = [(a.kind, a.target_id) for a in allocations]
    found = await targets(session, ctx, keys)
    live = await _live_paid(session, keys)
    result: list[tuple[Allocation, PaymentTarget | None, Decimal | None, bool]] = []
    for a in allocations:
        t = found.get((a.kind, a.target_id))
        if t is None:
            result.append((a, None, None, False))
            continue
        paid = live[(a.kind, a.target_id)]
        exceeds = allocation_exceeds_debt(allocated_total(paid), t.due)
        result.append((a, t, target_open(t.due, paid), exceeds))
    return result


async def open_targets(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, party_id: uuid.UUID,
    exclude_payment: uuid.UUID | None = None,
) -> list[tuple[PaymentTarget, Decimal, Decimal]]:  # fmt: skip
    """Targets a payment to the party can settle, with what other live payments already
    allocated to each and what stays open (form picker)."""
    require(ctx, READ, project_id)
    found: list[PaymentTarget] = []
    for answer in await gather(
        session, ctx, OPEN_TARGETS, project_id=project_id, party_id=party_id
    ):
        found.extend(answer)
    live = await _live_paid(session, [(t.kind, t.id) for t in found], exclude_payment)
    result: list[tuple[PaymentTarget, Decimal, Decimal]] = []
    for t in found:
        paid = live[(t.kind, t.id)]
        result.append((t, allocated_total(paid), target_open(t.due, paid)))
    return result


# --- providers and vetoes for other modules --------------------------------------------


async def contract_payments(
    session: AsyncSession, ctx: ServiceContext, *, contract_ids: Sequence[uuid.UUID],
    statuses: Sequence[str],
) -> dict[uuid.UUID, list[PaymentFact]]:  # fmt: skip
    """Provider `contract.payments`: allocations of payments whose document is in `statuses`,
    per contract, as calc payments (kind claim / advance)."""
    found: dict[uuid.UUID, list[PaymentFact]] = defaultdict(list)
    if not contract_ids:
        return found
    rows = await session.scalars(
        select(Allocation)
        .join(Payment, Payment.id == Allocation.payment_id)
        .join(Document, (Document.entity_id == Payment.id) & (Document.doc_type == PAYMENT_DOC))
        .where(
            Allocation.org_id == ctx.org_id,
            Allocation.contract_id.in_(contract_ids),
            Document.status.in_(statuses),
        )
    )
    for a in rows:
        if a.contract_id is not None:  # always set here (filtered on contract_id)
            found[a.contract_id].append(PaymentFact(kind=PaymentKind(a.kind), amount=a.amount))
    return found


async def _veto(session: AsyncSession, event: Event, *conditions: ColumnElement[bool]) -> None:
    hit = await session.scalar(
        _live_allocations(Allocation.org_id == event.org_id, *conditions).limit(1)
    )
    if hit is not None:
        raise TargetHasPayments(str(event.payload["entity_id"]))


async def on_claim_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: a claim that live payments settle stays (cancel the payment first)."""
    claim_id = uuid.UUID(str(event.payload["entity_id"]))
    await _veto(
        session, event, Allocation.kind == PaymentKind.CLAIM, Allocation.target_id == claim_id
    )


async def on_release_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: a retention release that live payments settle stays (cancel the payment first)."""
    release_id = uuid.UUID(str(event.payload["entity_id"]))
    await _veto(
        session, event, Allocation.kind == PaymentKind.RETENTION, Allocation.target_id == release_id
    )


async def on_contract_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: a contract with live payments (advance or claims) stays."""
    contract_id = uuid.UUID(str(event.payload["entity_id"]))
    await _veto(session, event, Allocation.contract_id == contract_id)


async def on_order_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: a purchase order that live payments settle stays (cancel the payment first)."""
    order_id = uuid.UUID(str(event.payload["entity_id"]))
    await _veto(
        session, event,
        Allocation.kind == PaymentKind.PURCHASE_ORDER, Allocation.target_id == order_id,
    )  # fmt: skip


async def on_expense_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: an expense that live payments settle stays (cancel the payment first)."""
    expense_id = uuid.UUID(str(event.payload["entity_id"]))
    await _veto(
        session, event, Allocation.kind == PaymentKind.EXPENSE, Allocation.target_id == expense_id
    )


async def cost_paid(
    session: AsyncSession, ctx: ServiceContext, *, keys: Sequence[tuple[str, uuid.UUID]]
) -> dict[tuple[str, uuid.UUID], Decimal]:
    """Provider `cost.paid`: what approved payments allocated to each target (kind, id)."""
    found: dict[tuple[str, uuid.UUID], Decimal] = {}
    wanted = set(keys)
    if not wanted:
        return found
    rows = await session.scalars(
        select(Allocation)
        .join(Payment, Payment.id == Allocation.payment_id)
        .join(Document, (Document.entity_id == Payment.id) & (Document.doc_type == PAYMENT_DOC))
        .where(
            Allocation.org_id == ctx.org_id,
            Allocation.target_id.in_({i for _, i in wanted}),
            Document.status == documents.Status.APPROVED,
        )
    )
    for a in rows:
        key = (a.kind, a.target_id)
        if key in wanted:
            found[key] = allocated_total([found.get(key, Decimal(0)), a.amount])
    return found

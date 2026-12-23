"""Cheque register: issued and received cheques, due dates and status history.

Not an approval document: every status change is checked against the calc state machine,
stored as a dated finance_cheque_event and written to the audit log.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    ChequeDirection,
    ChequeStatus,
    PaymentMethod,
    can_move,
    initial_status,
    is_overdue,
)
from buildowl.calc.cheque import SETTLED, TRANSITIONS
from buildowl.core import documents
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.documents import InvalidTransition
from buildowl.core.listing import ListColumn, Start, list_page
from buildowl.core.models import Party, Project
from buildowl.core.orgtime import local_today
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.reminders import Due, lead_days
from buildowl.core.search import LIMIT, Hit, matches, readable
from buildowl.modules.finance.models import Cheque, ChequeEvent, Payment
from buildowl.modules.finance.schemas import ChequeCreate, ChequeFilter, ChequeMove
from buildowl.modules.finance.service import LIVE, PAYMENT_DOC

READ, WRITE = "finance.read", "finance.cheque.write"
REMINDER_DAYS = "finance.reminder_days"


class InvalidChequeLink(Conflict):
    """The payment cannot be settled by this cheque (method, party, amount, status, taken)."""

    code = "invalid_cheque_payment"


class ChequeDateOrder(Conflict):
    """A status change dated before the previous one or in the future."""

    code = "cheque_date_order"


async def _get(
    session: AsyncSession, ctx: ServiceContext, cheque_id: uuid.UUID, permission: str
) -> Cheque:
    cheque = await session.get(Cheque, cheque_id)
    if cheque is None:
        raise NotFound("cheque not found")
    check_org(ctx, cheque.org_id)
    require(ctx, permission, cheque.project_id)
    return cheque


async def _check_ref(session: AsyncSession, ctx: ServiceContext, model: type[Party] | type[Project],
                     ref: uuid.UUID) -> None:  # fmt: skip
    record = await session.get(model, ref)
    if record is None:
        raise NotFound(f"{model.__tablename__} not found")
    check_org(ctx, record.org_id)


async def _check_link(
    session: AsyncSession, ctx: ServiceContext, cheque: Cheque, payment_id: uuid.UUID
) -> None:
    """The payment is ours to settle with this cheque: method cheque, same party and amount,
    not cancelled, no other cheque on it."""
    payment = await session.get(Payment, payment_id)
    if payment is None:
        raise NotFound("payment not found")
    check_org(ctx, payment.org_id)
    doc = await documents.get_document(session, ctx, PAYMENT_DOC, payment.id)
    taken = await session.scalar(
        select(Cheque.id).where(Cheque.payment_id == payment.id, Cheque.id != cheque.id)
    )
    if (
        payment.method != PaymentMethod.CHEQUE
        or payment.party_id != cheque.party_id
        or payment.amount != cheque.amount
        or doc.status not in LIVE
        or taken is not None
        or (cheque.project_id is not None and cheque.project_id != payment.project_id)
    ):
        raise InvalidChequeLink(str(payment_id))
    cheque.project_id = payment.project_id


def _event(ctx: ServiceContext, cheque: Cheque, prev: str | None, on: date,
           party_id: uuid.UUID | None, note: str | None) -> ChequeEvent:  # fmt: skip
    return ChequeEvent(
        org_id=ctx.org_id, cheque_id=cheque.id, from_status=prev, to_status=cheque.status, on=on,
        party_id=party_id, actor_id=ctx.user_id, note=note,
    )  # fmt: skip


async def create_cheque(session: AsyncSession, ctx: ServiceContext, data: ChequeCreate) -> Cheque:
    """Register a cheque: issued ones start `issued`, received ones `portfolio`. Only an
    issued cheque may settle a payment at creation (a received one does so when endorsed)."""
    require(ctx, WRITE, data.project_id)
    await _check_ref(session, ctx, Party, data.party_id)
    if data.project_id is not None:
        await _check_ref(session, ctx, Project, data.project_id)
    cheque = Cheque(org_id=ctx.org_id, status=initial_status(data.direction), **data.model_dump())
    if data.payment_id is not None:
        if data.direction is not ChequeDirection.ISSUED:
            raise InvalidChequeLink(str(data.payment_id))
        await _check_link(session, ctx, cheque, data.payment_id)
        require(ctx, WRITE, cheque.project_id)
    today = await local_today(session, ctx.org_id)
    with ctx.acting():
        session.add(cheque)
        await session.flush()
        session.add(_event(ctx, cheque, None, today, data.party_id, data.note))
        await session.flush()
    return cheque


async def move_cheque(
    session: AsyncSession, ctx: ServiceContext, cheque_id: uuid.UUID, data: ChequeMove
) -> Cheque:
    """Change status along the calc state machine; endorsing passes it to `party_id`."""
    cheque = await _get(session, ctx, cheque_id, WRITE)
    current = ChequeStatus(cheque.status)
    if not can_move(current, data.status):
        raise InvalidTransition(f"cheque {current} -> {data.status}")
    endorsing = data.status is ChequeStatus.ENDORSED
    if endorsing and data.party_id is None:
        raise InvalidTransition("endorsing needs the receiving party")
    if (data.party_id is not None or data.payment_id is not None) and not endorsing:
        raise InvalidTransition("party and payment are given only when endorsing")
    today = await local_today(session, ctx.org_id)
    on = data.on or today
    last = await session.scalar(
        select(func.max(ChequeEvent.on)).where(
            ChequeEvent.cheque_id == cheque.id, ChequeEvent.from_status.is_not(None)
        )
    )  # registration day does not count: old cheques may be entered late
    if on > today or (last is not None and on < last):
        raise ChequeDateOrder(on.isoformat())
    with ctx.acting():
        if endorsing:
            assert data.party_id is not None
            await _check_ref(session, ctx, Party, data.party_id)
            cheque.party_id = data.party_id
            if data.payment_id is not None:
                await _check_link(session, ctx, cheque, data.payment_id)
                cheque.payment_id = data.payment_id
        cheque.status = data.status
        session.add(_event(ctx, cheque, current, on, data.party_id, data.note))
        await session.flush()
    return cheque


async def get_cheque(
    session: AsyncSession, ctx: ServiceContext, cheque_id: uuid.UUID
) -> tuple[Cheque, list[ChequeEvent]]:
    cheque = await _get(session, ctx, cheque_id, READ)
    events = await session.scalars(
        select(ChequeEvent)
        .where(ChequeEvent.cheque_id == cheque.id)
        .order_by(ChequeEvent.from_status.is_not(None), ChequeEvent.on, ChequeEvent.created_at)
    )
    return cheque, list(events)


def next_statuses(cheque: Cheque) -> list[ChequeStatus]:
    return sorted(TRANSITIONS[ChequeStatus(cheque.status)])


async def search(session: AsyncSession, ctx: ServiceContext, *, needle: str) -> list[Hit]:
    """Provider `core.search`: cheques by number."""
    rows = await session.execute(
        select(Cheque, Party.name)
        .join(Party, Party.id == Cheque.party_id)
        .where(
            Cheque.org_id == ctx.org_id, readable(ctx, READ, Cheque.project_id),
            matches(Cheque.cheque_no, needle),
        )
        .order_by(func.length(Cheque.cheque_no), Cheque.due_date.desc(), Cheque.id)
        .limit(LIMIT)
    )  # fmt: skip
    return [
        Hit("finance.search.cheque", c.cheque_no, f"{c.bank} · {firm}", f"/finance/cheques/{c.id}",
            c.project_id)
        for c, firm in rows.all()
    ]  # fmt: skip


async def due(session: AsyncSession, ctx: ServiceContext, *, today: date) -> list[Due]:
    """Provider `core.due`: cheques we must pay or collect (an endorsed one is out of our hands)."""
    until = today + timedelta(days=await lead_days(session, ctx.org_id, REMINDER_DAYS, 7))
    ours = (ChequeStatus.PORTFOLIO.value, ChequeStatus.ISSUED.value)
    rows = await session.scalars(select(Cheque).where(
        Cheque.org_id == ctx.org_id, Cheque.status.in_(ours), Cheque.due_date <= until
    ))  # fmt: skip
    return [
        Due(code=f"finance.cheque_{c.direction}", entity_id=c.id, label=f"{c.bank} {c.cheque_no}",
            on=c.due_date, permission=WRITE, path=f"/finance/cheques/{c.id}",
            list_path="/finance/cheques", project_id=c.project_id)
        for c in rows
    ]  # fmt: skip


def overdue(cheque: Cheque, today: date) -> bool:
    return is_overdue(ChequeStatus(cheque.status), cheque.due_date, today)


def _readable(ctx: ServiceContext) -> list[uuid.UUID] | None:
    if ctx.can(READ):
        return None
    return [pid for pid, perms in ctx.project_permissions.items() if READ in perms]


async def list_cheques(
    session: AsyncSession, ctx: ServiceContext, filters: ChequeFilter, today: date, *,
    after: Start | None = None, limit: int = 50,
) -> list[Cheque]:  # fmt: skip
    """Cheques newest change first; `overdue` uses `today` (org day)."""
    query = select(Cheque).where(Cheque.org_id == ctx.org_id)
    if filters.project_id is not None:
        require(ctx, READ, filters.project_id)
        query = query.where(Cheque.project_id == filters.project_id)
    else:
        projects = _readable(ctx)
        if projects is not None:  # project-scoped readers see only their projects' cheques
            query = query.where(Cheque.project_id.in_(projects))
    if filters.party_id is not None:
        query = query.where(Cheque.party_id == filters.party_id)
    if filters.direction is not None:
        query = query.where(Cheque.direction == filters.direction)
    if filters.status is not None:
        query = query.where(Cheque.status == filters.status)
    if filters.due_from is not None:
        query = query.where(Cheque.due_date >= filters.due_from)
    if filters.due_to is not None:
        query = query.where(Cheque.due_date <= filters.due_to)
    if filters.overdue is not None:
        late = (Cheque.due_date < today) & Cheque.status.not_in([s.value for s in SETTLED])
        query = query.where(late if filters.overdue else ~late)
    if filters.updated_after is not None:
        query = query.where(Cheque.updated_at > filters.updated_after)
    query = query.outerjoin(Party, Party.id == Cheque.party_id)
    columns = {
        "due_date": ListColumn(Cheque.due_date, "date"),
        "direction": ListColumn(
            Cheque.direction, labels={m.value: f"cheque.direction.{m}" for m in ChequeDirection}
        ),
        "cheque_no": ListColumn(Cheque.cheque_no),
        "bank": ListColumn(Cheque.bank),
        "party": ListColumn(Party.name),
        "amount": ListColumn(Cheque.amount, "money"),
        "status": ListColumn(
            Cheque.status, labels={m.value: f"cheque.status.{m}" for m in ChequeStatus}
        ),
    }
    query = list_page(
        query, filters, columns, changed=Cheque.updated_at, key=Cheque.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip
    return list(await session.scalars(query))

"""procurement service: the only interface other code uses. Permission checks happen here.

Requests are approval documents (procurement.request, TLP); quotes are records entered for an
approved request and compared line by line (amounts from calc/procurement). Orders are approval
documents (procurement.order, SPR; amount = VAT-included total) made from a quote or directly;
deliveries are records against approved orders and never exceed the ordered quantity."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    LineAmount,
    PaymentKind,
    PaymentTarget,
    cheapest,
    delivery_fits,
    exceeds_request,
    line_amount,
    open_quantity,
    quantity_total,
    quote_total,
)
from buildowl.calc.cost import CostSource, SourceLine
from buildowl.calc.supplier import OrderDelivery
from buildowl.core import documents
from buildowl.core.audit import delete_rows
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.events import Event, bus
from buildowl.core.listing import ListColumn, Start, list_page, status_column
from buildowl.core.models import CostCode, Document, Party, Project, WorkItem
from buildowl.core.modules import enabled_modules
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.reminders import Due, lead_days
from buildowl.modules.procurement import events
from buildowl.modules.procurement.models import (
    Delivery,
    DeliveryLine,
    Order,
    OrderLine,
    Quote,
    QuoteLine,
    Request,
    RequestLine,
)
from buildowl.modules.procurement.schemas import (
    DeliveryCreate,
    OrderCreate,
    OrderFilter,
    OrderLineIn,
    OrderUpdate,
    QuoteCreate,
    QuoteLineIn,
    QuoteUpdate,
    RequestCreate,
    RequestFilter,
    RequestLineIn,
    RequestUpdate,
)

REQUEST_DOC = "procurement.request"
READ = "procurement.read"
REQUEST_WRITE = "procurement.request.write"
QUOTE_WRITE = "procurement.quote.write"
ORDER_DOC = "procurement.order"
ORDER_WRITE = "procurement.order.write"
REMINDER_DAYS = "procurement.reminder_days"
DELIVERY_WRITE = "procurement.delivery.write"


class RequestNotApproved(Conflict):
    """Quotes are taken for approved requests only."""

    code = "request_not_approved"


class InvalidQuoteLine(Conflict):
    """A quoted line is not a line of the quote's request, or is quoted twice."""

    code = "invalid_quote_line"


class QuoteOrdered(Conflict):
    """A quote that a live order was made from is no longer changed or deleted."""

    code = "quote_ordered"


class OrderNotApproved(Conflict):
    """Deliveries are recorded against approved orders only."""

    code = "order_not_approved"


class InvalidOrderLine(Conflict):
    """A line is not a line of the order, is repeated, or a quote order's lines are replaced."""

    code = "invalid_order_line"


class DeliveryExceedsOrder(Conflict):
    """A delivery would bring more than was ordered for a line."""

    code = "delivery_exceeds_order"


class OrderHasDeliveries(Conflict):
    """Veto: an order with deliveries cannot be cancelled."""

    code = "order_has_deliveries"


class InvalidReference(Conflict):
    """A cost code / work item / party / project is missing or does not fit (other project)."""

    code = "invalid_reference"


# --- helpers -----------------------------------------------------------------------------


async def _same_org(
    session: AsyncSession, ctx: ServiceContext,
    model: type[Project] | type[Party] | type[CostCode] | type[WorkItem], ref: uuid.UUID,
) -> Project | Party | CostCode | WorkItem:  # fmt: skip
    record = await session.get(model, ref)
    if record is None or record.org_id != ctx.org_id:
        raise InvalidReference(f"{model.__tablename__} {ref}")
    return record


async def _check_lines(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID,
    lines: Sequence[RequestLineIn] | Sequence[OrderLineIn],
) -> None:  # fmt: skip
    for line in lines:
        await _same_org(session, ctx, CostCode, line.cost_code_id)
        if line.work_item_id is not None:
            item = await _same_org(session, ctx, WorkItem, line.work_item_id)
            if getattr(item, "project_id", None) != project_id:
                raise InvalidReference(f"work item {line.work_item_id} of another project")


def _add_lines(
    session: AsyncSession, ctx: ServiceContext, request: Request, lines: Sequence[RequestLineIn]
) -> None:
    for position, line in enumerate(lines, start=1):
        session.add(
            RequestLine(org_id=ctx.org_id, request_id=request.id, position=position,
                        **line.model_dump())
        )  # fmt: skip


async def _get_request(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID, permission: str
) -> Request:
    request = await session.get(Request, request_id)
    if request is None:
        raise NotFound("request not found")
    check_org(ctx, request.org_id)
    require(ctx, permission, request.project_id)
    return request


async def request_lines(session: AsyncSession, request_id: uuid.UUID) -> list[RequestLine]:
    rows = await session.scalars(
        select(RequestLine)
        .where(RequestLine.request_id == request_id)
        .order_by(RequestLine.position)
    )
    return list(rows)


# --- requests ----------------------------------------------------------------------------


async def create_request(
    session: AsyncSession, ctx: ServiceContext, data: RequestCreate
) -> Request:
    require(ctx, REQUEST_WRITE, data.project_id)
    await _same_org(session, ctx, Project, data.project_id)
    await _check_lines(session, ctx, data.project_id, data.lines)
    request = Request(org_id=ctx.org_id, **data.model_dump(exclude={"lines"}))
    with ctx.acting():
        session.add(request)
        await session.flush()
        _add_lines(session, ctx, request, data.lines)
        await documents.create_document(session, ctx, REQUEST_DOC, request.id, request.project_id)
        await session.flush()
    return request


async def get_request(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID
) -> tuple[Request, Document, list[RequestLine]]:
    request = await _get_request(session, ctx, request_id, READ)
    doc = await documents.get_document(session, ctx, REQUEST_DOC, request.id)
    return request, doc, await request_lines(session, request.id)


async def update_request(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID, data: RequestUpdate
) -> Request:
    request = await _get_request(session, ctx, request_id, REQUEST_WRITE)
    documents.ensure_editable(await documents.lock_document(session, ctx, REQUEST_DOC, request))
    changes = data.model_dump(exclude_unset=True, exclude={"lines"})
    if changes.get("request_date", ...) is None:
        changes.pop("request_date")  # required field: null keeps it
    if data.lines is not None:
        await _check_lines(session, ctx, request.project_id, data.lines)
    with ctx.acting():
        for name, value in changes.items():
            setattr(request, name, value)
        if data.lines is not None:
            await delete_rows(
                session, select(RequestLine).where(RequestLine.request_id == request.id)
            )
            _add_lines(session, ctx, request, data.lines)
        await session.flush()
    session.expire(request)
    await session.refresh(request)
    return request


async def submit_request(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID
) -> Document:
    """Send for approval. A request has no price, so amount-limited rules do not apply."""
    request = await _get_request(session, ctx, request_id, REQUEST_WRITE)
    doc = await documents.lock_document(session, ctx, REQUEST_DOC, request)
    return await documents.submit(session, ctx, doc)


def _readable_projects(ctx: ServiceContext) -> list[uuid.UUID] | None:
    if ctx.can(READ):
        return None
    return [pid for pid, perms in ctx.project_permissions.items() if READ in perms]


async def list_requests(
    session: AsyncSession, ctx: ServiceContext, filters: RequestFilter, *,
    after: Start | None = None, limit: int = 50,
) -> list[tuple[Request, Document, datetime, int]]:  # fmt: skip
    """Requests with document, change time and line count; newest change first."""
    changed = func.greatest(Request.updated_at, Document.updated_at).label("changed_at")
    count = (
        select(func.count(RequestLine.id))
        .where(RequestLine.request_id == Request.id)
        .scalar_subquery()
    )
    query = (
        select(Request, Document, changed, count)
        .join(Document, (Document.entity_id == Request.id) & (Document.doc_type == REQUEST_DOC))
        .where(Request.org_id == ctx.org_id)
    )
    if filters.project_id is not None:
        require(ctx, READ, filters.project_id)
        query = query.where(Request.project_id == filters.project_id)
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Request.project_id.in_(projects))
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    if filters.date_from is not None:
        query = query.where(Request.request_date >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(Request.request_date <= filters.date_to)
    if filters.updated_after is not None:
        query = query.where(changed > filters.updated_after)
    columns = {
        "request_date": ListColumn(Request.request_date, "date"),
        "number_series": ListColumn(Document.number),
        "description": ListColumn(Request.description),
        "line_count": ListColumn(count, "count"),
        "needed_by": ListColumn(Request.needed_by, "date"),
        "status": status_column(Document.status),
    }
    query = list_page(
        query, filters, columns, changed=changed, key=Request.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip
    return [(r, d, at, int(n)) for r, d, at, n in (await session.execute(query)).all()]


# --- quotes ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PricedLine:
    line: QuoteLine
    amount: LineAmount


@dataclass(frozen=True, slots=True)
class PricedQuote:
    quote: Quote
    lines: list[PricedLine]
    total: LineAmount
    complete: bool


def _price(quote: Quote, lines: Iterable[QuoteLine], wanted: Sequence[RequestLine]) -> PricedQuote:
    by_id = {r.id: r for r in wanted}
    priced = [
        PricedLine(q, line_amount(by_id[q.request_line_id].quantity, q.unit_price, q.vat_rate))
        for q in lines
        if q.request_line_id in by_id
    ]
    priced.sort(key=lambda p: by_id[p.line.request_line_id].position)
    complete = {p.line.request_line_id for p in priced} == set(by_id)
    return PricedQuote(quote, priced, quote_total(p.amount for p in priced), complete)


async def _approved_request(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID
) -> Request:
    request = await _get_request(session, ctx, request_id, QUOTE_WRITE)
    # locked: quotes and orders of one request are written one after the other (D-143)
    doc = await documents.lock_document(session, ctx, REQUEST_DOC, request)
    if doc.status != documents.Status.APPROVED:
        raise RequestNotApproved(str(request.id))
    return request


async def _check_quote_lines(
    session: AsyncSession, request: Request, lines: Sequence[QuoteLineIn]
) -> None:
    valid = {r.id for r in await request_lines(session, request.id)}
    ids = [line.request_line_id for line in lines]
    if len(set(ids)) != len(ids) or not set(ids) <= valid:
        raise InvalidQuoteLine(str(request.id))


def _add_quote_lines(
    session: AsyncSession, ctx: ServiceContext, quote: Quote, lines: Sequence[QuoteLineIn]
) -> None:
    for line in lines:
        session.add(QuoteLine(org_id=ctx.org_id, quote_id=quote.id, **line.model_dump()))


async def _get_quote(
    session: AsyncSession, ctx: ServiceContext, quote_id: uuid.UUID, permission: str
) -> Quote:
    quote = await session.get(Quote, quote_id)
    if quote is None:
        raise NotFound("quote not found")
    check_org(ctx, quote.org_id)
    require(ctx, permission, quote.project_id)
    return quote


async def create_quote(session: AsyncSession, ctx: ServiceContext, data: QuoteCreate) -> Quote:
    request = await _approved_request(session, ctx, data.request_id)
    await _same_org(session, ctx, Party, data.party_id)
    await _check_quote_lines(session, request, data.lines)
    quote = Quote(
        org_id=ctx.org_id, project_id=request.project_id, **data.model_dump(exclude={"lines"})
    )
    with ctx.acting():
        session.add(quote)
        await session.flush()
        _add_quote_lines(session, ctx, quote, data.lines)
        await session.flush()
    return quote


async def _ensure_not_ordered(session: AsyncSession, quote: Quote) -> None:
    ordered = await session.scalar(
        select(func.count(Order.id))
        .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
        .where(Order.quote_id == quote.id, Document.status != documents.Status.CANCELLED)
    )
    if ordered:
        raise QuoteOrdered(str(quote.id))


async def update_quote(
    session: AsyncSession, ctx: ServiceContext, quote_id: uuid.UUID, data: QuoteUpdate
) -> Quote:
    quote = await _get_quote(session, ctx, quote_id, QUOTE_WRITE)
    request = await _approved_request(session, ctx, quote.request_id)
    await _ensure_not_ordered(session, quote)
    changes = data.model_dump(exclude_unset=True, exclude={"lines"})
    for required in ("party_id", "quote_date"):
        if changes.get(required, ...) is None:
            changes.pop(required)
    if "party_id" in changes:
        await _same_org(session, ctx, Party, changes["party_id"])
    if data.lines is not None:
        await _check_quote_lines(session, request, data.lines)
    with ctx.acting():
        for name, value in changes.items():
            setattr(quote, name, value)
        if data.lines is not None:
            await delete_rows(session, select(QuoteLine).where(QuoteLine.quote_id == quote.id))
            _add_quote_lines(session, ctx, quote, data.lines)
        await session.flush()
    session.expire(quote)
    await session.refresh(quote)
    return quote


async def delete_quote(session: AsyncSession, ctx: ServiceContext, quote_id: uuid.UUID) -> None:
    quote = await _get_quote(session, ctx, quote_id, QUOTE_WRITE)
    await _approved_request(session, ctx, quote.request_id)
    await _ensure_not_ordered(session, quote)
    if await session.scalar(select(func.count(Order.id)).where(Order.quote_id == quote.id)):
        raise QuoteOrdered(str(quote.id))  # cancelled orders still point at it
    with ctx.acting():
        await delete_rows(session, select(QuoteLine).where(QuoteLine.quote_id == quote.id))
        await session.delete(quote)
        await session.flush()


async def _priced(
    session: AsyncSession, quotes: Sequence[Quote], wanted: Sequence[RequestLine]
) -> list[PricedQuote]:
    ids = [q.id for q in quotes]
    rows = (
        await session.scalars(select(QuoteLine).where(QuoteLine.quote_id.in_(ids))) if ids else []
    )
    by_quote: dict[uuid.UUID, list[QuoteLine]] = {i: [] for i in ids}
    for line in rows:
        by_quote[line.quote_id].append(line)
    return [_price(q, by_quote[q.id], wanted) for q in quotes]


async def get_quote(session: AsyncSession, ctx: ServiceContext, quote_id: uuid.UUID) -> PricedQuote:
    quote = await _get_quote(session, ctx, quote_id, READ)
    [priced] = await _priced(session, [quote], await request_lines(session, quote.request_id))
    return priced


async def list_quotes(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID
) -> tuple[list[RequestLine], list[PricedQuote]]:
    """Quotes of a request, oldest first, priced against its lines."""
    request = await _get_request(session, ctx, request_id, READ)
    quotes = await session.scalars(
        select(Quote).where(Quote.request_id == request.id).order_by(Quote.created_at, Quote.id)
    )
    wanted = await request_lines(session, request.id)
    return wanted, await _priced(session, list(quotes), wanted)


@dataclass(frozen=True, slots=True)
class Comparison:
    lines: list[RequestLine]
    quotes: list[PricedQuote]
    cheapest_quotes: frozenset[uuid.UUID]  # lowest net total among complete quotes
    cheapest_offers: dict[uuid.UUID, frozenset[uuid.UUID]]  # request line -> quote ids
    ordered: frozenset[uuid.UUID]  # quotes with a live order: no longer changed


async def compare(session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID) -> Comparison:
    lines, quotes = await list_quotes(session, ctx, request_id)
    best_total = cheapest({p.quote.id: p.total.net for p in quotes if p.complete})
    offers: dict[uuid.UUID, frozenset[uuid.UUID]] = {}
    for line in lines:
        prices = {
            p.quote.id: next(
                (x.line.unit_price for x in p.lines if x.line.request_line_id == line.id), None
            )
            for p in quotes
        }
        offers[line.id] = cheapest(prices)
    ordered = await session.scalars(
        select(Order.quote_id)
        .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
        .where(
            Order.quote_id.in_([p.quote.id for p in quotes]),
            Document.status != documents.Status.CANCELLED,
        )
    )
    return Comparison(lines, quotes, best_total, offers, frozenset(i for i in ordered if i))


# --- orders ------------------------------------------------------------------------------


async def _publish(
    session: AsyncSession, ctx: ServiceContext, name: str, project_id: uuid.UUID, **payload: str
) -> None:
    event = Event(name, ctx.org_id, payload, project_id=project_id, actor_id=ctx.user_id)
    await bus.publish(event, session, await enabled_modules(session, ctx.org_id))


async def _get_order(
    session: AsyncSession, ctx: ServiceContext, order_id: uuid.UUID, permission: str
) -> Order:
    order = await session.get(Order, order_id)
    if order is None:
        raise NotFound("order not found")
    check_org(ctx, order.org_id)
    require(ctx, permission, order.project_id)
    return order


async def order_lines(session: AsyncSession, order_id: uuid.UUID) -> list[OrderLine]:
    rows = await session.scalars(
        select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.position)
    )
    return list(rows)


def _add_order_lines(
    session: AsyncSession, ctx: ServiceContext, order: Order, lines: Sequence[OrderLineIn]
) -> None:
    for position, line in enumerate(lines, start=1):
        session.add(
            OrderLine(org_id=ctx.org_id, order_id=order.id, position=position,
                      **line.model_dump())
        )  # fmt: skip


async def _lines_from_quote(
    session: AsyncSession, ctx: ServiceContext, quote: Quote
) -> list[OrderLine]:
    rows = await session.execute(
        select(QuoteLine, RequestLine)
        .join(RequestLine, RequestLine.id == QuoteLine.request_line_id)
        .where(QuoteLine.quote_id == quote.id)
        .order_by(RequestLine.position)
    )
    return [
        OrderLine(
            org_id=ctx.org_id,
            position=n,
            request_line_id=r.id,
            description=r.description,
            quantity=r.quantity,
            unit=r.unit,
            unit_price=q.unit_price,
            vat_rate=q.vat_rate,
            cost_code_id=r.cost_code_id,
            work_item_id=r.work_item_id,
        )
        for n, (q, r) in enumerate(rows.all(), start=1)
    ]


async def create_order(session: AsyncSession, ctx: ServiceContext, data: OrderCreate) -> Order:
    fields = {"order_date": data.order_date, "delivery_due": data.delivery_due, "note": data.note}
    if data.quote_id is not None:
        quote = await session.get(Quote, data.quote_id)
        if quote is None:
            raise NotFound("quote not found")
        check_org(ctx, quote.org_id)
        require(ctx, ORDER_WRITE, quote.project_id)
        await documents.lock_entities(session, ctx.org_id, [quote.request_id])
        quote = await session.get(Quote, data.quote_id, populate_existing=True)
        if quote is None:  # deleted while this waited
            raise NotFound("quote not found")
        request_doc = await documents.get_document(session, ctx, REQUEST_DOC, quote.request_id)
        if request_doc.status != documents.Status.APPROVED:
            raise RequestNotApproved(str(quote.request_id))
        order = Order(
            org_id=ctx.org_id, project_id=quote.project_id, party_id=quote.party_id,
            request_id=quote.request_id, quote_id=quote.id, **fields,
        )  # fmt: skip
        lines = await _lines_from_quote(session, ctx, quote)
    else:
        assert data.project_id and data.party_id and data.lines  # schema validator
        require(ctx, ORDER_WRITE, data.project_id)
        await _same_org(session, ctx, Project, data.project_id)
        await _same_org(session, ctx, Party, data.party_id)
        await _check_lines(session, ctx, data.project_id, data.lines)
        order = Order(
            org_id=ctx.org_id, project_id=data.project_id, party_id=data.party_id, **fields
        )
        lines = [
            OrderLine(org_id=ctx.org_id, position=n, **line.model_dump())
            for n, line in enumerate(data.lines, start=1)
        ]
    with ctx.acting():
        session.add(order)
        await session.flush()
        for line in lines:
            line.order_id = order.id
        session.add_all(lines)
        await documents.create_document(session, ctx, ORDER_DOC, order.id, order.project_id)
        await session.flush()
    return order


async def update_order(
    session: AsyncSession, ctx: ServiceContext, order_id: uuid.UUID, data: OrderUpdate
) -> Order:
    order = await _get_order(session, ctx, order_id, ORDER_WRITE)
    documents.ensure_editable(await documents.lock_document(session, ctx, ORDER_DOC, order))
    changes = data.model_dump(exclude_unset=True, exclude={"lines", "quantities"})
    if changes.get("order_date", ...) is None:
        changes.pop("order_date")
    current = {line.id: line for line in await order_lines(session, order.id)}
    if data.quantities is not None:
        ids = [q.id for q in data.quantities]
        if len(set(ids)) != len(ids) or not set(ids) <= set(current):
            raise InvalidOrderLine(str(order.id))
    if data.lines is not None:
        if order.quote_id is not None or data.quantities is not None:
            raise InvalidOrderLine("lines of an order made from a quote are not replaced")
        await _check_lines(session, ctx, order.project_id, data.lines)
    with ctx.acting():
        for name, value in changes.items():
            setattr(order, name, value)
        for q in data.quantities or ():
            current[q.id].quantity = q.quantity
        if data.lines is not None:
            await delete_rows(session, select(OrderLine).where(OrderLine.order_id == order.id))
            _add_order_lines(session, ctx, order, data.lines)
        await session.flush()
    session.expire(order)
    await session.refresh(order)
    return order


def order_total(lines: Iterable[OrderLine]) -> LineAmount:
    return quote_total(line_amount(x.quantity, x.unit_price, x.vat_rate) for x in lines)


async def submit_order(session: AsyncSession, ctx: ServiceContext, order_id: uuid.UUID) -> Document:
    """Send for approval with the VAT-included total (amount-limited rules apply)."""
    order = await _get_order(session, ctx, order_id, ORDER_WRITE)
    doc = await documents.lock_document(session, ctx, ORDER_DOC, order)
    total = order_total(await order_lines(session, order.id))
    return await documents.submit(session, ctx, doc, amount=total.gross)


async def _delivered(
    session: AsyncSession, line_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, list[Decimal]]:
    found: dict[uuid.UUID, list[Decimal]] = {i: [] for i in line_ids}
    if line_ids:
        rows = await session.execute(
            select(DeliveryLine.order_line_id, DeliveryLine.quantity).where(
                DeliveryLine.order_line_id.in_(line_ids)
            )
        )
        for line_id, qty in rows.all():
            found[line_id].append(qty)
    return found


async def _requested_overrun(session: AsyncSession, lines: Sequence[OrderLine]) -> set[uuid.UUID]:
    """Request lines whose live orders together ask for more than was requested."""
    wanted = {x.request_line_id for x in lines if x.request_line_id is not None}
    if not wanted:
        return set()
    rows = await session.execute(
        select(RequestLine.id, RequestLine.quantity, OrderLine.quantity)
        .join(OrderLine, OrderLine.request_line_id == RequestLine.id)
        .join(
            Document, (Document.entity_id == OrderLine.order_id) & (Document.doc_type == ORDER_DOC)
        )
        .where(RequestLine.id.in_(wanted), Document.status != documents.Status.CANCELLED)
    )
    requested: dict[uuid.UUID, Decimal] = {}
    ordered: dict[uuid.UUID, list[Decimal]] = {}
    for rid, req_qty, ord_qty in rows.all():
        requested[rid] = req_qty
        ordered.setdefault(rid, []).append(ord_qty)
    return {rid for rid, qty in requested.items() if exceeds_request(qty, ordered[rid])}


@dataclass(frozen=True, slots=True)
class OrderLineState:
    line: OrderLine
    amount: LineAmount
    delivered: Decimal
    open: Decimal
    exceeds_request: bool


@dataclass(frozen=True, slots=True)
class OrderState:
    order: Order
    document: Document
    lines: list[OrderLineState]
    total: LineAmount

    @property
    def fully_delivered(self) -> bool:
        return all(x.open <= 0 for x in self.lines)

    @property
    def changed_at(self) -> datetime:
        return max(self.order.updated_at, self.document.updated_at)


async def _states(
    session: AsyncSession, orders: Sequence[tuple[Order, Document]]
) -> list[OrderState]:
    ids = [o.id for o, _ in orders]
    rows = (
        await session.scalars(
            select(OrderLine).where(OrderLine.order_id.in_(ids)).order_by(OrderLine.position)
        )
        if ids
        else []
    )
    by_order: dict[uuid.UUID, list[OrderLine]] = {i: [] for i in ids}
    for line in rows:
        by_order[line.order_id].append(line)
    all_lines = [x for lines in by_order.values() for x in lines]
    delivered = await _delivered(session, [x.id for x in all_lines])
    overrun = await _requested_overrun(session, all_lines)
    states: list[OrderState] = []
    for order, doc in orders:
        lines = [
            OrderLineState(
                line=x,
                amount=line_amount(x.quantity, x.unit_price, x.vat_rate),
                delivered=quantity_total(delivered[x.id]),
                open=open_quantity(x.quantity, delivered[x.id]),
                exceeds_request=x.request_line_id in overrun,
            )
            for x in by_order[order.id]
        ]
        states.append(OrderState(order, doc, lines, quote_total(x.amount for x in lines)))
    return states


async def get_order(session: AsyncSession, ctx: ServiceContext, order_id: uuid.UUID) -> OrderState:
    order = await _get_order(session, ctx, order_id, READ)
    doc = await documents.get_document(session, ctx, ORDER_DOC, order.id)
    [state] = await _states(session, [(order, doc)])
    return state


async def list_orders(
    session: AsyncSession, ctx: ServiceContext, filters: OrderFilter, *,
    after: Start | None = None, limit: int = 50,
) -> list[OrderState]:  # fmt: skip
    """Orders with totals and delivery state; newest change first."""
    changed = func.greatest(Order.updated_at, Document.updated_at)
    query = (
        select(Order, Document)
        .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
        .where(Order.org_id == ctx.org_id)
    )
    if filters.project_id is not None:
        require(ctx, READ, filters.project_id)
        query = query.where(Order.project_id == filters.project_id)
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Order.project_id.in_(projects))
    if filters.party_id is not None:
        query = query.where(Order.party_id == filters.party_id)
    if filters.request_id is not None:
        query = query.where(Order.request_id == filters.request_id)
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    if filters.updated_after is not None:
        query = query.where(changed > filters.updated_after)
    query = query.outerjoin(Party, Party.id == Order.party_id)
    # The figures shown come from calc; here the same rounding only finds and orders the rows.
    line_net = func.round(OrderLine.quantity * OrderLine.unit_price, 2)
    gross = (
        select(func.coalesce(func.sum(line_net + func.round(line_net * OrderLine.vat_rate, 2)), 0))
        .where(OrderLine.order_id == Order.id)
        .scalar_subquery()
    )
    delivered = (
        select(func.coalesce(func.sum(DeliveryLine.quantity), 0))
        .where(DeliveryLine.order_line_id == OrderLine.id)
        .scalar_subquery()
    )
    waiting = (
        select(OrderLine.id)
        .where((OrderLine.order_id == Order.id) & (OrderLine.quantity > delivered))
        .exists()
    )
    columns = {
        "order_date": ListColumn(Order.order_date, "date"),
        "number_series": ListColumn(Document.number),
        "party": ListColumn(Party.name),
        "gross": ListColumn(gross, "money"),
        "delivery_due": ListColumn(Order.delivery_due, "date"),
        "fully_delivered": ListColumn(
            waiting, labels={False: "order.delivered_all", True: "order.delivery_open"}
        ),
        "status": status_column(Document.status),
    }
    query = list_page(
        query, filters, columns, changed=changed, key=Order.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip
    return await _states(session, (await session.execute(query)).all())


async def on_order_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: an order with deliveries cannot be cancelled (rolls the cancel back)."""
    order_id = uuid.UUID(str(event.payload["entity_id"]))
    if await session.scalar(select(func.count(Delivery.id)).where(Delivery.order_id == order_id)):
        raise OrderHasDeliveries(str(order_id))


# --- deliveries --------------------------------------------------------------------------


async def record_delivery(
    session: AsyncSession, ctx: ServiceContext, data: DeliveryCreate
) -> Delivery:
    order = await _get_order(session, ctx, data.order_id, DELIVERY_WRITE)
    # one delivery at a time per order, and none while it is being cancelled
    doc = await documents.lock_document(session, ctx, ORDER_DOC, order)
    if doc.status != documents.Status.APPROVED:
        raise OrderNotApproved(str(order.id))
    lines = {x.id: x for x in await order_lines(session, order.id)}
    ids = [x.order_line_id for x in data.lines]
    if len(set(ids)) != len(ids) or not set(ids) <= set(lines):
        raise InvalidOrderLine(str(order.id))
    before = await _delivered(session, ids)
    for x in data.lines:
        if not delivery_fits(lines[x.order_line_id].quantity, before[x.order_line_id], x.quantity):
            raise DeliveryExceedsOrder(f"line {lines[x.order_line_id].position}")
    delivery = Delivery(
        org_id=ctx.org_id, order_id=order.id, project_id=order.project_id,
        delivered_on=data.delivered_on, waybill_no=data.waybill_no, note=data.note,
    )  # fmt: skip
    with ctx.acting():
        session.add(delivery)
        await session.flush()
        session.add_all(
            DeliveryLine(org_id=ctx.org_id, delivery_id=delivery.id, **x.model_dump())
            for x in data.lines
        )
        await session.flush()
    await _publish(
        session, ctx, events.DELIVERY_RECORDED, order.project_id, order_id=str(order.id),
        delivery_id=str(delivery.id), delivered_on=delivery.delivered_on.isoformat(),
    )  # fmt: skip
    return delivery


async def list_deliveries(
    session: AsyncSession, ctx: ServiceContext, order_id: uuid.UUID
) -> list[tuple[Delivery, list[DeliveryLine]]]:
    """Deliveries of an order, oldest first."""
    order = await _get_order(session, ctx, order_id, READ)
    deliveries = list(
        await session.scalars(
            select(Delivery)
            .where(Delivery.order_id == order.id)
            .order_by(Delivery.delivered_on, Delivery.created_at)
        )
    )
    ids = [d.id for d in deliveries]
    lines = (
        await session.scalars(select(DeliveryLine).where(DeliveryLine.delivery_id.in_(ids)))
        if ids
        else []
    )
    by_delivery: dict[uuid.UUID, list[DeliveryLine]] = {i: [] for i in ids}
    for line in lines:
        by_delivery[line.delivery_id].append(line)
    return [(d, by_delivery[d.id]) for d in deliveries]


# --- providers for other modules ---------------------------------------------------------


async def _order_targets(
    session: AsyncSession, ctx: ServiceContext, *conditions: ColumnElement[bool]
) -> list[PaymentTarget]:
    rows = (
        await session.execute(
            select(Order, Document)
            .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
            .where(Order.org_id == ctx.org_id, *conditions)
            .order_by(Order.order_date, Order.id)
        )
    ).all()
    return [
        PaymentTarget(
            kind=PaymentKind.PURCHASE_ORDER,
            id=st.order.id,
            contract_id=None,
            project_id=st.order.project_id,
            party_id=st.order.party_id,
            due=st.total.gross,
            live=st.document.status == documents.Status.APPROVED,
            order_no=st.document.number,
        )
        for st in await _states(session, rows)
    ]


async def payment_targets(
    session: AsyncSession, ctx: ServiceContext, *, keys: Sequence[tuple[str, uuid.UUID]]
) -> dict[tuple[str, uuid.UUID], PaymentTarget]:
    """Provider `finance.payment_targets`: purchase orders (due = VAT-included total; payable
    once approved). Unknown or other-org ids are left out."""
    ids = [i for k, i in keys if k == PaymentKind.PURCHASE_ORDER]
    if not ids:
        return {}
    return {(t.kind, t.id): t for t in await _order_targets(session, ctx, Order.id.in_(ids))}


async def open_targets(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID, party_id: uuid.UUID
) -> list[PaymentTarget]:
    """Provider `finance.open_targets`: approved purchase orders of the firm in the project."""
    return await _order_targets(
        session, ctx, Order.project_id == project_id, Order.party_id == party_id,
        Document.status == documents.Status.APPROVED,
    )  # fmt: skip


async def open_orders(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> list[OrderState]:
    """Approved orders of the project still waiting for goods, earliest due first (widget)."""
    require(ctx, READ, project_id)
    rows = (
        await session.execute(
            select(Order, Document)
            .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
            .where(
                Order.org_id == ctx.org_id,
                Order.project_id == project_id,
                Document.status == documents.Status.APPROVED,
            )
        )
    ).all()
    states = [st for st in await _states(session, rows) if not st.fully_delivered]
    return sorted(
        states,
        key=lambda st: (st.order.delivery_due or date.max, st.order.order_date, st.order.id),
    )


async def due(session: AsyncSession, ctx: ServiceContext, *, today: date) -> list[Due]:
    """Provider `core.due`: approved orders whose goods have not all arrived."""
    until = today + timedelta(days=await lead_days(session, ctx.org_id, REMINDER_DAYS, 3))
    rows = (
        await session.execute(
            select(Order, Document)
            .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
            .where(
                Order.org_id == ctx.org_id,
                Document.status == documents.Status.APPROVED,
                Order.delivery_due <= until,
            )
        )
    ).all()
    return [
        Due(code="procurement.delivery", entity_id=st.order.id, label=st.document.number or "",
            on=st.order.delivery_due, permission=ORDER_WRITE,
            path=f"/procurement/orders/{st.order.id}", list_path="/procurement/orders",
            project_id=st.order.project_id)
        for st in await _states(session, rows)
        if st.order.delivery_due is not None and not st.fully_delivered
    ]  # fmt: skip


async def order_deliveries(
    session: AsyncSession, ctx: ServiceContext, *, party_id: uuid.UUID,
    project_id: uuid.UUID | None = None,
) -> list[OrderDelivery]:  # fmt: skip
    """Provider `supplier.order_deliveries`: the firm's approved orders (optionally in one
    project) with due date, latest delivery and completeness, for its delivery record."""
    conditions: list[ColumnElement[bool]] = [
        Order.party_id == party_id,
        Document.status == documents.Status.APPROVED,
    ]
    if project_id is not None:
        conditions.append(Order.project_id == project_id)
    rows = (
        await session.execute(
            select(Order, Document)
            .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
            .where(Order.org_id == ctx.org_id, *conditions)
        )
    ).all()
    states = await _states(session, rows)
    ids = [st.order.id for st in states]
    last: dict[uuid.UUID, date] = {}
    if ids:
        found = await session.execute(
            select(Delivery.order_id, func.max(Delivery.delivered_on))
            .where(Delivery.order_id.in_(ids))
            .group_by(Delivery.order_id)
        )
        last = {order_id: on for order_id, on in found.all()}
    return [
        OrderDelivery(
            order_id=str(st.order.id),
            order_no=st.document.number,
            due=st.order.delivery_due,
            last_delivered=last.get(st.order.id),
            complete=st.fully_delivered,
        )
        for st in states
    ]


async def cost_sources(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> list[CostSource]:
    """Provider `cost.sources`: every approved order of the project, line by line on its cost
    code: commitment = ordered net, actual = delivered quantity × unit price (net, rounded
    per line like the order); the order itself is the payment target."""
    rows = (
        await session.execute(
            select(Order, Document)
            .join(Document, (Document.entity_id == Order.id) & (Document.doc_type == ORDER_DOC))
            .where(
                Order.org_id == ctx.org_id,
                Order.project_id == project_id,
                Document.status == documents.Status.APPROVED,
            )
            .order_by(Order.order_date, Order.id)
        )
    ).all()
    return [
        CostSource(
            kind=str(PaymentKind.PURCHASE_ORDER), id=st.order.id, number=st.document.number,
            party_id=st.order.party_id,
            lines=tuple(
                (x.line.cost_code_id, SourceLine(
                    x.amount.net, line_amount(x.delivered, x.line.unit_price, x.line.vat_rate).net
                ))
                for x in st.lines
            ),
            payment_keys=((str(PaymentKind.PURCHASE_ORDER), st.order.id),),
        )
        for st in await _states(session, rows)
    ]  # fmt: skip

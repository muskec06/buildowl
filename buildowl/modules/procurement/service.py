"""procurement service: the only interface other code uses. Permission checks happen here.

Requests are approval documents (procurement.request, TLP); quotes are records entered for an
approved request and compared line by line (amounts from calc/procurement)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import LineAmount, cheapest, line_amount, quote_total
from buildowl.core import documents
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.models import CostCode, Document, Party, Project, WorkItem
from buildowl.modules.procurement.models import Quote, QuoteLine, Request, RequestLine
from buildowl.modules.procurement.schemas import (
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


class RequestNotApproved(Conflict):
    """Quotes are taken for approved requests only."""

    code = "request_not_approved"


class InvalidQuoteLine(Conflict):
    """A quoted line is not a line of the quote's request, or is quoted twice."""

    code = "invalid_quote_line"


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
    lines: Sequence[RequestLineIn],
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
    documents.ensure_editable(await documents.get_document(session, ctx, REQUEST_DOC, request.id))
    changes = data.model_dump(exclude_unset=True, exclude={"lines"})
    if changes.get("request_date", ...) is None:
        changes.pop("request_date")  # required field: null keeps it
    if data.lines is not None:
        await _check_lines(session, ctx, request.project_id, data.lines)
    with ctx.acting():
        for name, value in changes.items():
            setattr(request, name, value)
        if data.lines is not None:
            await session.execute(delete(RequestLine).where(RequestLine.request_id == request.id))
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
    doc = await documents.get_document(session, ctx, REQUEST_DOC, request.id)
    return await documents.submit(session, ctx, doc)


def _readable_projects(ctx: ServiceContext) -> list[uuid.UUID] | None:
    if ctx.can(READ):
        return None
    return [pid for pid, perms in ctx.project_permissions.items() if READ in perms]


async def list_requests(
    session: AsyncSession, ctx: ServiceContext, filters: RequestFilter, *,
    after: tuple[datetime, uuid.UUID] | None = None, limit: int = 50,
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
    if after is not None:
        query = query.where(
            (changed < after[0]) | ((changed == after[0]) & (Request.id < after[1]))
        )
    query = query.order_by(changed.desc(), Request.id.desc()).limit(limit)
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
    doc = await documents.get_document(session, ctx, REQUEST_DOC, request.id)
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


async def update_quote(
    session: AsyncSession, ctx: ServiceContext, quote_id: uuid.UUID, data: QuoteUpdate
) -> Quote:
    quote = await _get_quote(session, ctx, quote_id, QUOTE_WRITE)
    request = await _approved_request(session, ctx, quote.request_id)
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
            await session.execute(delete(QuoteLine).where(QuoteLine.quote_id == quote.id))
            _add_quote_lines(session, ctx, quote, data.lines)
        await session.flush()
    session.expire(quote)
    await session.refresh(quote)
    return quote


async def delete_quote(session: AsyncSession, ctx: ServiceContext, quote_id: uuid.UUID) -> None:
    quote = await _get_quote(session, ctx, quote_id, QUOTE_WRITE)
    await _approved_request(session, ctx, quote.request_id)
    with ctx.acting():
        await session.execute(delete(QuoteLine).where(QuoteLine.quote_id == quote.id))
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
    return Comparison(lines, quotes, best_total, offers)

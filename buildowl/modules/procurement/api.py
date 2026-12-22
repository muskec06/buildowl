"""procurement HTTP endpoints under /api/v1/procurement/ (mounted from the manifest).

Approve / return / cancel / comments / history of requests are the shared /api/v1/documents
endpoints. Amounts are masked per nested model (core.amounts.read)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import quote_total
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
from buildowl.core.permissions import mask_amounts
from buildowl.modules.procurement import list_export, service
from buildowl.modules.procurement.models import Delivery, DeliveryLine, Request, RequestLine
from buildowl.modules.procurement.schemas import (
    ComparedLine,
    ComparedQuote,
    ComparisonOut,
    DeliveryCreate,
    DeliveryLineOut,
    DeliveryOut,
    Offer,
    OpenOrderOut,
    OpenOrdersOut,
    OpenOrdersQuery,
    OrderCreate,
    OrderDetailOut,
    OrderFilter,
    OrderLineOut,
    OrderOut,
    OrderUpdate,
    QuoteCreate,
    QuoteDetailOut,
    QuoteLineOut,
    QuoteOut,
    QuoteUpdate,
    RequestCreate,
    RequestDetailOut,
    RequestFilter,
    RequestLineOut,
    RequestOut,
    RequestUpdate,
)

router = APIRouter(prefix="/api/v1/procurement", tags=["procurement"])


# --- requests ----------------------------------------------------------------------------


def _request_out(r: Request, doc: Document, changed_at: datetime, line_count: int) -> RequestOut:
    return RequestOut(
        id=r.id,
        project_id=r.project_id,
        request_date=r.request_date,
        needed_by=r.needed_by,
        description=r.description,
        document_id=doc.id,
        number_series=doc.number,
        status=doc.status,
        line_count=line_count,
        changed_at=changed_at,
    )


def _line_out(line: RequestLine) -> RequestLineOut:
    return RequestLineOut.model_validate(line, from_attributes=True)


async def _request_detail(
    session: AsyncSession, ctx: ServiceContext, request_id: uuid.UUID
) -> RequestDetailOut:
    request, doc, lines = await service.get_request(session, ctx, request_id)
    changed = max(request.updated_at, doc.updated_at)
    return RequestDetailOut(
        request=_request_out(request, doc, changed, len(lines)),
        document=await document_out(session, ctx, doc),
        lines=[_line_out(line) for line in lines],
    )


@router.get("/requests")
async def list_requests(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[RequestFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[RequestOut]:
    require_aware(filters.updated_after)
    after = page_start(cursor, filters)
    rows = await service.list_requests(session, ctx, filters, after=after, limit=limit + 1)
    items = [_request_out(r, d, at, n) for r, d, at, n in rows[:limit]]
    return list_out(items, filters, after, more=len(rows) > limit)


@router.post("/requests", status_code=status.HTTP_201_CREATED)
async def create_request(
    data: RequestCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> RequestDetailOut:
    request = await service.create_request(session, ctx, data)
    return await idem.remember(201, await _request_detail(session, ctx, request.id))


@router.get("/requests/{request_id}")
async def get_request(
    request_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> RequestDetailOut:
    return await _request_detail(session, ctx, request_id)


@router.patch("/requests/{request_id}")
async def update_request(
    request_id: uuid.UUID, data: RequestUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> RequestDetailOut:  # fmt: skip
    await service.update_request(session, ctx, request_id, data)
    return await idem.remember(200, await _request_detail(session, ctx, request_id))


@router.post("/requests/{request_id}/submit")
async def submit_request(
    request_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_request(session, ctx, request_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


# --- quotes ------------------------------------------------------------------------------


def _quote_out(ctx: ServiceContext, p: service.PricedQuote) -> QuoteOut:
    q = p.quote
    out = QuoteOut(
        id=q.id,
        request_id=q.request_id,
        project_id=q.project_id,
        party_id=q.party_id,
        quote_date=q.quote_date,
        valid_until=q.valid_until,
        reference=q.reference,
        note=q.note,
        net=p.total.net,
        vat=p.total.vat,
        gross=p.total.gross,
        complete=p.complete,
        changed_at=q.updated_at,
    )
    return mask_amounts(out, ctx, q.project_id)


def _quote_detail(ctx: ServiceContext, p: service.PricedQuote) -> QuoteDetailOut:
    lines = [
        QuoteLineOut(
            request_line_id=x.line.request_line_id,
            unit_price=x.line.unit_price,
            vat_rate=x.line.vat_rate,
            net=x.amount.net,
            vat=x.amount.vat,
            gross=x.amount.gross,
        )
        for x in p.lines
    ]
    return QuoteDetailOut(
        quote=_quote_out(ctx, p),
        lines=[mask_amounts(line, ctx, p.quote.project_id) for line in lines],
    )


@router.get("/requests/{request_id}/quotes")
async def list_quotes(
    request_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[QuoteOut]:
    _, quotes = await service.list_quotes(session, ctx, request_id)
    return [_quote_out(ctx, p) for p in quotes]


@router.post("/quotes", status_code=status.HTTP_201_CREATED)
async def create_quote(
    data: QuoteCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> QuoteDetailOut:
    quote = await service.create_quote(session, ctx, data)
    detail = _quote_detail(ctx, await service.get_quote(session, ctx, quote.id))
    return await idem.remember(201, detail)


@router.get("/quotes/{quote_id}")
async def get_quote(quote_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> QuoteDetailOut:
    return _quote_detail(ctx, await service.get_quote(session, ctx, quote_id))


@router.patch("/quotes/{quote_id}")
async def update_quote(
    quote_id: uuid.UUID, data: QuoteUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> QuoteDetailOut:  # fmt: skip
    await service.update_quote(session, ctx, quote_id, data)
    detail = _quote_detail(ctx, await service.get_quote(session, ctx, quote_id))
    return await idem.remember(200, detail)


@router.delete("/quotes/{quote_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quote(quote_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> Response:
    await service.delete_quote(session, ctx, quote_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- comparison --------------------------------------------------------------------------


@router.get("/requests/{request_id}/comparison")
async def comparison(request_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> ComparisonOut:
    result = await service.compare(session, ctx, request_id)
    project_id = result.quotes[0].quote.project_id if result.quotes else None

    def mask[M: ComparedQuote | Offer](item: M) -> M:
        return mask_amounts(item, ctx, project_id) if project_id else item

    quotes = [
        mask(
            ComparedQuote(
                quote_id=p.quote.id,
                party_id=p.quote.party_id,
                quote_date=p.quote.quote_date,
                valid_until=p.quote.valid_until,
                net=p.total.net,
                gross=p.total.gross,
                complete=p.complete,
                cheapest=p.quote.id in result.cheapest_quotes,
                ordered=p.quote.id in result.ordered,
            )
        )
        for p in result.quotes
    ]
    lines: list[ComparedLine] = []
    for line in result.lines:
        offers: list[Offer | None] = []
        for p in result.quotes:
            hit = next((x for x in p.lines if x.line.request_line_id == line.id), None)
            offers.append(
                None
                if hit is None
                else mask(
                    Offer(
                        quote_id=p.quote.id,
                        unit_price=hit.line.unit_price,
                        net=hit.amount.net,
                        cheapest=p.quote.id in result.cheapest_offers[line.id],
                    )
                )
            )
        lines.append(
            ComparedLine(
                request_line_id=line.id,
                position=line.position,
                description=line.description,
                quantity=line.quantity,
                unit=line.unit,
                offers=offers,
            )
        )
    return ComparisonOut(request_id=request_id, quotes=quotes, lines=lines)


# --- orders ------------------------------------------------------------------------------


def _order_out(ctx: ServiceContext, st: service.OrderState) -> OrderOut:
    o, doc = st.order, st.document
    out = OrderOut(
        id=o.id, project_id=o.project_id, party_id=o.party_id, request_id=o.request_id,
        quote_id=o.quote_id, order_date=o.order_date, delivery_due=o.delivery_due, note=o.note,
        net=st.total.net, vat=st.total.vat, gross=st.total.gross, document_id=doc.id,
        number_series=doc.number, status=doc.status, fully_delivered=st.fully_delivered,
        changed_at=st.changed_at,
    )  # fmt: skip
    return mask_amounts(out, ctx, o.project_id)


async def _order_detail(
    session: AsyncSession, ctx: ServiceContext, order_id: uuid.UUID
) -> OrderDetailOut:
    st = await service.get_order(session, ctx, order_id)
    lines = [
        OrderLineOut(
            id=x.line.id,
            position=x.line.position,
            request_line_id=x.line.request_line_id,
            description=x.line.description,
            quantity=x.line.quantity,
            unit=x.line.unit,
            unit_price=x.line.unit_price,
            vat_rate=x.line.vat_rate,
            cost_code_id=x.line.cost_code_id,
            work_item_id=x.line.work_item_id,
            net=x.amount.net,
            gross=x.amount.gross,
            delivered=x.delivered,
            open=x.open,
            exceeds_request=x.exceeds_request,
        )
        for x in st.lines
    ]
    return OrderDetailOut(
        order=_order_out(ctx, st),
        document=await document_out(session, ctx, st.document),
        lines=[mask_amounts(line, ctx, st.order.project_id) for line in lines],
    )


@router.get("/orders")
async def list_orders(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[OrderFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[OrderOut]:
    require_aware(filters.updated_after)
    after = page_start(cursor, filters)
    rows = await service.list_orders(session, ctx, filters, after=after, limit=limit + 1)
    items = [_order_out(ctx, st) for st in rows[:limit]]
    return list_out(items, filters, after, more=len(rows) > limit)


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_order(
    data: OrderCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> OrderDetailOut:
    order = await service.create_order(session, ctx, data)
    return await idem.remember(201, await _order_detail(session, ctx, order.id))


@router.get("/open-orders")
async def open_orders(
    session: SessionDep,
    ctx: ContextDep,
    project_id: uuid.UUID,
    limit: int = Query(default=10, ge=1, le=100),
) -> OpenOrdersOut:
    states = await service.open_orders(session, ctx, project_id)
    today = await local_today(session, ctx.org_id)
    overdue = [st.order.delivery_due is not None and st.order.delivery_due < today for st in states]
    out = OpenOrdersOut(
        count=len(states),
        overdue=sum(overdue),
        gross=quote_total(st.total for st in states).gross,
        items=[
            OpenOrderOut(order=_order_out(ctx, st), overdue=o)
            for st, o in zip(states, overdue, strict=True)
        ][:limit],
    )
    return mask_amounts(out, ctx, project_id)


async def open_orders_tool(
    session: AsyncSession, ctx: ServiceContext, query: OpenOrdersQuery
) -> OpenOrdersOut:
    """Assistant tool `procurement.open_orders` (D-133)."""
    return await open_orders(session, ctx, query.project_id, query.limit)


@router.get("/orders/{order_id}")
async def get_order(order_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> OrderDetailOut:
    return await _order_detail(session, ctx, order_id)


@router.patch("/orders/{order_id}")
async def update_order(
    order_id: uuid.UUID, data: OrderUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> OrderDetailOut:  # fmt: skip
    await service.update_order(session, ctx, order_id, data)
    return await idem.remember(200, await _order_detail(session, ctx, order_id))


@router.post("/orders/{order_id}/submit")
async def submit_order(
    order_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_order(session, ctx, order_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


# --- deliveries --------------------------------------------------------------------------


def _delivery_out(d: Delivery, lines: list[DeliveryLine]) -> DeliveryOut:
    return DeliveryOut(
        id=d.id, order_id=d.order_id, project_id=d.project_id, delivered_on=d.delivered_on,
        waybill_no=d.waybill_no, note=d.note, created_at=d.created_at,
        lines=[DeliveryLineOut(order_line_id=x.order_line_id, quantity=x.quantity) for x in lines],
    )  # fmt: skip


@router.get("/orders/{order_id}/deliveries")
async def list_deliveries(
    order_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[DeliveryOut]:
    return [
        _delivery_out(d, lines)
        for d, lines in await service.list_deliveries(session, ctx, order_id)
    ]


@router.post("/deliveries", status_code=status.HTTP_201_CREATED)
async def record_delivery(
    data: DeliveryCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DeliveryOut:
    delivery = await service.record_delivery(session, ctx, data)
    rows = await service.list_deliveries(session, ctx, delivery.order_id)
    [(d, lines)] = [(d, x) for d, x in rows if d.id == delivery.id]
    return await idem.remember(201, _delivery_out(d, lines))


# --- list export (the web list view: columns, text filter, sort) ----------------------


@router.get("/export/requests.xlsx", **XLSX_ROUTE)
async def export_requests(
    session: SessionDep, ctx: ContextDep, filters: Annotated[RequestFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.requests_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("talepler.xlsx", data)


@router.get("/export/orders.xlsx", **XLSX_ROUTE)
async def export_orders(
    session: SessionDep, ctx: ContextDep, filters: Annotated[OrderFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.orders_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("siparisler.xlsx", data)

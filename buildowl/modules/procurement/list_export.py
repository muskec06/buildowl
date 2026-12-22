"""Purchase request and order lists as Excel, as the web list shows them
(core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import FETCH, Spec, limited, list_xlsx, names
from buildowl.core.models import Party
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.xlsx import Row
from buildowl.modules.procurement import service
from buildowl.modules.procurement.schemas import OrderFilter, RequestFilter

REQUEST_COLUMNS: Spec = {
    "request_date": ("request.field.request_date", "date"),
    "number_series": ("list.document_no", "text"),
    "description": ("request.field.description", "text"),
    "line_count": ("request.field.line_count", "count"),
    "needed_by": ("request.field.needed_by", "date"),
    "status": ("list.status", "text"),
}
ORDER_COLUMNS: Spec = {
    "order_date": ("order.field.order_date", "date"),
    "number_series": ("list.document_no", "text"),
    "party": ("quote.field.party", "text"),
    "gross": ("quote.total.gross", "money"),
    "delivery_due": ("order.field.delivery_due", "date"),
    "fully_delivered": ("order.field.delivery", "text"),
    "status": ("list.status", "text"),
}


async def requests_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: RequestFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_requests(session, ctx, filters, limit=FETCH))
    rows: list[Row] = [
        {
            "request_date": r.request_date,
            "number_series": d.number,
            "description": r.description,
            "line_count": count,
            "needed_by": r.needed_by,
            "status": translate(f"status.{d.status}", lang),
        }
        for r, d, _, count in found
    ]
    return await list_xlsx(
        "request.list.title", REQUEST_COLUMNS, rows, columns=columns, amounts=True, lang=lang
    )


async def orders_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: OrderFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_orders(session, ctx, filters, limit=FETCH))
    parties = await names(session, Party, {s.order.party_id for s in found})
    rows: list[Row] = [
        {
            "order_date": s.order.order_date,
            "number_series": s.document.number,
            "party": parties.get(s.order.party_id, ""),
            "gross": s.total.gross,
            "delivery_due": s.order.delivery_due,
            "fully_delivered": translate(
                "order.delivered_all" if s.fully_delivered else "order.delivery_open", lang
            ),
            "status": translate(f"status.{s.document.status}", lang),
        }
        for s in found
    ]
    return await list_xlsx(
        "order.list.title", ORDER_COLUMNS, rows, columns=columns, lang=lang,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip

"""Daily report and punch lists as Excel, as the web list shows them (core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import FETCH, Spec, limited, list_xlsx, names
from buildowl.core.models import Location
from buildowl.core.xlsx import Row
from buildowl.modules.site import punch, service
from buildowl.modules.site.schemas import PunchListFilter, ReportListFilter

REPORT_COLUMNS: Spec = {
    "report_date": ("report.field.date", "date"),
    "number_series": ("list.document_no", "text"),
    "weather": ("report.field.weather", "text"),
    "headcount": ("report.field.headcount", "count"),
    "equipment_count": ("report.field.equipment_count", "count"),
    "status": ("list.status", "text"),
}
PUNCH_COLUMNS: Spec = {
    "code": ("punch.field.code", "text"),
    "title": ("punch.field.title", "text"),
    "location_id": ("site.field.location", "text"),
    "party_name": ("punch.field.party", "text"),
    "due_date": ("punch.field.due_date", "date"),
    "status": ("list.status", "text"),
    "photo_count": ("punch.field.photos", "count"),
}


async def reports_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: ReportListFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_reports(session, ctx, filters, limit=FETCH))
    rows: list[Row] = [
        {
            "report_date": x.report.report_date,
            "number_series": x.document.number,
            "weather": translate(f"report.weather.{x.report.weather}", lang)
            if x.report.weather
            else None,
            "headcount": x.headcount,
            "equipment_count": x.equipment_count,
            "status": translate(f"status.{x.document.status}", lang),
        }
        for x in found
    ]
    return await list_xlsx(
        "report.list.title", REPORT_COLUMNS, rows, columns=columns, amounts=True, lang=lang,
        view=filters,
    )  # fmt: skip


async def punch_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: PunchListFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await punch.list_items(session, ctx, filters, limit=FETCH))
    places = await names(session, Location, {x.item.location_id for x in found})
    rows: list[Row] = [
        {
            "code": punch.code(x.item),
            "title": x.item.title,
            "location_id": places.get(x.item.location_id),
            "party_name": x.party_name,
            "due_date": x.item.due_date,
            "status": translate(f"punch.status.{x.item.status}", lang),
            "photo_count": x.photo_count,
        }
        for x in found
    ]
    return await list_xlsx(
        "punch.list.title", PUNCH_COLUMNS, rows, columns=columns, amounts=True, lang=lang,
        view=filters,
    )  # fmt: skip

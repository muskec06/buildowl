"""site HTTP endpoints under /api/v1/site/.

Photo bytes are served by core: /api/v1/files/{attachment_id}/content and /thumbnail."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import files
from buildowl.core.api.common import (
    MAX_PAGE,
    XLSX_ROUTE,
    IdempotencyDep,
    Page,
    XlsxColumns,
    decode_cursor,
    encode_cursor,
    xlsx_response,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.api.files import StoreDep
from buildowl.core.config import max_upload_bytes
from buildowl.core.context import ServiceContext
from buildowl.core.filetypes import UnsupportedFile
from buildowl.modules.site import list_export, punch, service
from buildowl.modules.site.progress import EntryRow
from buildowl.modules.site.schemas import (
    CrewOut,
    DailyReportCreate,
    DailyReportDetailOut,
    DailyReportFilter,
    DailyReportOut,
    DailyReportUpdate,
    EquipmentOut,
    PhotoFilter,
    PhotoMeta,
    PhotoOut,
    PhotoUpdate,
    ProgressItemOut,
    ProgressOut,
    ProgressQuery,
    ProgressSummaryOut,
    PunchCreate,
    PunchDetailOut,
    PunchEventOut,
    PunchFilter,
    PunchListFilter,
    PunchOut,
    PunchPhotoOut,
    PunchPhotosIn,
    PunchTransition,
    PunchUpdate,
    ReportListFilter,
)

router = APIRouter(prefix="/api/v1/site", tags=["site"])


def _out(ctx: ServiceContext, row: service.PhotoRow) -> PhotoOut:
    p, a = row.photo, row.attachment
    return PhotoOut(
        id=p.id, project_id=p.project_id, attachment_id=p.attachment_id,
        filename=a.filename if a else None,
        has_thumbnail=bool(a and a.thumbnail_key), width=a.width if a else None,
        height=a.height if a else None, latitude=a.latitude if a else None,
        longitude=a.longitude if a else None, taken_at=p.taken_at,
        uploaded_by=p.uploaded_by, uploader_name=row.uploader_name,
        location_id=p.location_id, work_item_id=p.work_item_id, cost_code_id=p.cost_code_id,
        tags=list(p.tags), note=p.note, created_at=p.created_at, updated_at=p.updated_at,
        can_edit=service.can_edit(ctx, p),
    )  # fmt: skip


MAX_OFFSET = 1_000_000


def _offset_page[T](rows: list[T], offset: int, limit: int) -> Page[T]:
    """A page of a list whose order has no single key; `rows` holds one more than `limit`."""
    more = len(rows) > limit
    return Page(items=rows[:limit], next_cursor=str(offset + limit) if more else None)


@router.get("/photos")
async def list_photos(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[PhotoFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[PhotoOut]:
    after = decode_cursor(cursor) if cursor else None
    rows = await service.list_photos(session, ctx, filters, after=after, limit=limit + 1)
    items = [_out(ctx, r) for r in rows[:limit]]
    more = len(rows) > limit
    return Page(
        items=items,
        next_cursor=encode_cursor(items[-1].taken_at, items[-1].id) if more else None,
    )


@router.post("/photos", status_code=status.HTTP_201_CREATED)
async def upload_photo(
    session: SessionDep,
    ctx: ContextDep,
    store: StoreDep,
    idem: IdempotencyDep,
    response: Response,
    file: Annotated[UploadFile, File()],
    meta: Annotated[PhotoMeta, Form()],
) -> PhotoOut:
    """Multipart: `file` plus the PhotoMeta fields (`tags` repeated). 200 when the same image
    was already uploaded to the project, 201 when created."""
    data = await file.read(max_upload_bytes() + 1)
    try:
        photo, created = await service.upload_photo(
            session, ctx, store, filename=file.filename or "photo", data=data, meta=meta
        )
    except files.FileTooLarge:
        raise HTTPException(413, detail={"code": "file_too_large"}) from None
    except UnsupportedFile:
        raise HTTPException(415, detail={"code": "unsupported_file"}) from None
    code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    response.status_code = code
    out = _out(ctx, await service.get_photo(session, ctx, photo.id))
    return await idem.remember(code, out)


@router.get("/photos/{photo_id}")
async def get_photo(photo_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> PhotoOut:
    return _out(ctx, await service.get_photo(session, ctx, photo_id))


@router.patch("/photos/{photo_id}")
async def update_photo(
    photo_id: uuid.UUID, data: PhotoUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> PhotoOut:  # fmt: skip
    await service.update_photo(session, ctx, photo_id, data)
    return await idem.remember(200, _out(ctx, await service.get_photo(session, ctx, photo_id)))


@router.delete("/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_photo(
    photo_id: uuid.UUID,
    session: SessionDep,
    ctx: ContextDep,
    store: StoreDep,
    background: BackgroundTasks,
) -> Response:
    orphans = await service.delete_photo(session, ctx, photo_id)
    background.add_task(files.purge, store, orphans)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- daily reports -----------------------------------------------------------------------


def _report_out(row: service.ReportRow) -> DailyReportOut:
    r, d = row.report, row.document
    return DailyReportOut(
        id=r.id, project_id=r.project_id, report_date=r.report_date, weather=r.weather,
        temp_min=r.temp_min, temp_max=r.temp_max, work_done=r.work_done,
        obstacles=r.obstacles, note=r.note, headcount=row.headcount,
        equipment_count=row.equipment_count, document_id=d.id, number_series=d.number,
        status=d.status, changed_at=row.changed_at,
    )  # fmt: skip


def _progress_out(row: EntryRow) -> ProgressOut:
    e, w = row.entry, row.item
    return ProgressOut(
        work_item_id=w.id, code=w.code, name=w.name, unit=w.unit, planned_quantity=w.quantity,
        quantity=e.quantity, percent=e.percent, completion=row.completion,
        previous_percent=row.previous, backwards=row.backwards, reason=e.reason,
    )  # fmt: skip


async def _report_detail(
    session: SessionDep, ctx: ServiceContext, report_id: uuid.UUID
) -> DailyReportDetailOut:
    row, crew, equipment = await service.get_report(session, ctx, report_id)
    photos = await service.report_photos(session, ctx, row.report)
    return DailyReportDetailOut(
        report=_report_out(row),
        document=await document_out(session, ctx, row.document),
        crew=[CrewOut(trade=c.trade, party_id=c.party_id, headcount=c.headcount, note=c.note)
              for c in crew],
        equipment=[EquipmentOut(name=e.name, quantity=e.quantity, note=e.note)
                   for e in equipment],
        progress=[_progress_out(p)
                  for p in await service.report_progress(session, ctx, row.report)],
        photos=[_out(ctx, p) for p in photos],
    )  # fmt: skip


@router.get("/reports")
async def list_reports(
    session: SessionDep, ctx: ContextDep, filters: Annotated[DailyReportFilter, Query()],
    cursor: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[DailyReportOut]:  # fmt: skip
    rows = await service.list_reports(session, ctx, filters, offset=cursor, limit=limit + 1)
    return _offset_page([_report_out(r) for r in rows], cursor, limit)


@router.get("/reports/previous")
async def previous_report(
    project_id: uuid.UUID, before: date, session: SessionDep, ctx: ContextDep
) -> DailyReportDetailOut | None:
    """The latest live report before a day: the template "copy from the previous day"."""
    report = await service.previous_report(session, ctx, project_id, before)
    return await _report_detail(session, ctx, report.id) if report else None


@router.post("/reports", status_code=status.HTTP_201_CREATED)
async def create_report(
    data: DailyReportCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DailyReportDetailOut:
    report = await service.create_report(session, ctx, data)
    return await idem.remember(201, await _report_detail(session, ctx, report.id))


@router.get("/reports/{report_id}")
async def get_report(
    report_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> DailyReportDetailOut:
    return await _report_detail(session, ctx, report_id)


@router.patch("/reports/{report_id}")
async def update_report(
    report_id: uuid.UUID, data: DailyReportUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> DailyReportDetailOut:  # fmt: skip
    await service.update_report(session, ctx, report_id, data)
    return await idem.remember(200, await _report_detail(session, ctx, report_id))


@router.post("/reports/{report_id}/submit")
async def submit_report(
    report_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_report(session, ctx, report_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


# --- progress ----------------------------------------------------------------------------


@router.get("/progress")
async def progress_summary(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep, as_of: date | None = None
) -> ProgressSummaryOut:
    """Each leaf work item's latest approved state and the project's physical progress %."""
    result = await service.progress_summary(session, ctx, project_id, as_of)
    return ProgressSummaryOut(
        project_id=project_id, as_of=as_of, physical_percent=result.physical_percent,
        reported_at=result.reported_at,
        items=[
            ProgressItemOut(
                work_item_id=r.item.id, code=r.item.code, name=r.item.name, unit=r.item.unit,
                planned_quantity=r.item.quantity, weight=r.item.weight,
                quantity=r.state.entry.quantity if r.state else None, completion=r.completion,
                report_id=r.state.entry.report_id if r.state else None,
                report_date=r.state.report_date if r.state else None,
            )
            for r in result.items
        ],
    )  # fmt: skip


async def progress_tool(
    session: AsyncSession, ctx: ServiceContext, query: ProgressQuery
) -> ProgressSummaryOut:
    """Assistant tool `site.progress` (D-133)."""
    return await progress_summary(query.project_id, session, ctx, query.as_of)


# --- punch list --------------------------------------------------------------------------


def _punch_out(ctx: ServiceContext, row: punch.PunchRow) -> PunchOut:
    i = row.item
    return PunchOut(
        id=i.id, project_id=i.project_id, code=punch.code(i), title=i.title,
        description=i.description, location_id=i.location_id, work_item_id=i.work_item_id,
        party_id=i.party_id, party_name=row.party_name, due_date=i.due_date, status=i.status,
        overdue=row.overdue, photo_count=row.photo_count, created_by=i.created_by,
        creator_name=row.creator_name, created_at=i.created_at, updated_at=i.updated_at,
        status_changed_at=i.status_changed_at, can_edit=punch.can_edit(ctx, i),
        transitions=punch.transitions(ctx, i),
    )  # fmt: skip


async def _punch_detail(
    session: SessionDep, ctx: ServiceContext, item_id: uuid.UUID
) -> PunchDetailOut:
    row, photos, events = await punch.get_item(session, ctx, item_id)
    return PunchDetailOut(
        item=_punch_out(ctx, row),
        photos=[PunchPhotoOut(stage=stage,
                              photo=_out(ctx, await service.get_photo(session, ctx, pid)))
                for stage, pid in photos],
        events=[PunchEventOut(from_status=e.from_status, to_status=e.to_status, note=e.note,
                              actor_name=name, at=e.created_at) for e, name in events],
    )  # fmt: skip


@router.get("/punch")
async def list_punch(
    session: SessionDep, ctx: ContextDep, filters: Annotated[PunchFilter, Query()],
    cursor: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[PunchOut]:  # fmt: skip
    rows = await punch.list_items(session, ctx, filters, offset=cursor, limit=limit + 1)
    return _offset_page([_punch_out(ctx, r) for r in rows], cursor, limit)


@router.post("/punch", status_code=status.HTTP_201_CREATED)
async def create_punch(
    data: PunchCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> PunchDetailOut:
    item = await punch.create_item(session, ctx, data)
    return await idem.remember(201, await _punch_detail(session, ctx, item.id))


@router.get("/punch/{item_id}")
async def get_punch(item_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> PunchDetailOut:
    return await _punch_detail(session, ctx, item_id)


@router.patch("/punch/{item_id}")
async def update_punch(
    item_id: uuid.UUID, data: PunchUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> PunchDetailOut:  # fmt: skip
    await punch.update_item(session, ctx, item_id, data)
    return await idem.remember(200, await _punch_detail(session, ctx, item_id))


@router.post("/punch/{item_id}/transition")
async def transition_punch(
    item_id: uuid.UUID, data: PunchTransition, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> PunchDetailOut:  # fmt: skip
    await punch.transition(session, ctx, item_id, data)
    return await idem.remember(200, await _punch_detail(session, ctx, item_id))


@router.post("/punch/{item_id}/photos")
async def add_punch_photos(
    item_id: uuid.UUID, data: PunchPhotosIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> PunchDetailOut:  # fmt: skip
    await punch.add_photos(session, ctx, item_id, data.photo_ids)
    return await idem.remember(200, await _punch_detail(session, ctx, item_id))


# --- list export (the web list view: columns, text filter, sort) ----------------------


@router.get("/export/reports.xlsx", **XLSX_ROUTE)
async def export_reports(
    session: SessionDep, ctx: ContextDep, filters: Annotated[ReportListFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.reports_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("gunluk-raporlar.xlsx", data)


@router.get("/export/punch.xlsx", **XLSX_ROUTE)
async def export_punch(
    session: SessionDep, ctx: ContextDep, filters: Annotated[PunchListFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.punch_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("eksik-isler.xlsx", data)

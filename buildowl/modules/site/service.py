"""site service: other modules call only this; permission checks here.

Site photos: the image is a core attachment (entity `site.photo`, managed: removed only here)
whose JPEG carries project, cost code, uploader and capture time in EXIF and a fixed name
`<project code>_<YYYYMMDD-HHMMSS local>_<photo id[:8]>.<ext>` (D-117). The uploader edits or
deletes their own photos; `site.photo.manage` covers everyone's.

Daily reports are approval documents (site.daily_report, GNR; no amount) with crew and
equipment lines. A project has one live (not cancelled) report per day; an approved report
never changes: a correction cancels it and a new one is made for the same day."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents, files
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.db import utcnow
from buildowl.core.events import Event, bus
from buildowl.core.filetypes import (
    IMAGE_TYPES,
    UnsupportedFile,
    image_taken_at,
    sniff,
    stamp_jpeg,
)
from buildowl.core.models import (
    Attachment,
    CostCode,
    Document,
    Location,
    Org,
    Party,
    Project,
    User,
    WorkItem,
)
from buildowl.core.modules import enabled_modules
from buildowl.core.storage import ObjectStore
from buildowl.modules.site import events, progress, punch
from buildowl.modules.site.models import DailyCrew, DailyEquipment, DailyReport, SitePhoto
from buildowl.modules.site.progress import InvalidReference
from buildowl.modules.site.schemas import (
    CrewIn,
    DailyReportCreate,
    DailyReportFilter,
    DailyReportUpdate,
    EquipmentIn,
    PhotoFilter,
    PhotoMeta,
    PhotoUpdate,
    ProgressIn,
    normalize_tags,
)

READ = "site.read"
UPLOAD = "site.photo.upload"
MANAGE = "site.photo.manage"
PHOTO = "site.photo"
DEFAULT_TZ = "Europe/Istanbul"
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


REPORT_DOC = "site.daily_report"
REPORT_WRITE = "site.daily_report.write"


class PhotoLinked(Conflict):
    """The photo documents a punch item: it stays."""

    code = "photo_linked"


class ReportExists(Conflict):
    """The project already has a live report for that day."""

    code = "report_exists"


class TemperatureOrder(Conflict):
    """The lowest temperature is above the highest."""

    code = "temp_order"


@dataclass(frozen=True, slots=True)
class PhotoRow:
    photo: SitePhoto
    attachment: Attachment | None
    uploader_name: str | None


# --- helpers -----------------------------------------------------------------------------


async def _org_tz(session: AsyncSession, ctx: ServiceContext) -> str:
    org = await session.get(Org, ctx.org_id)
    return org.timezone if org else DEFAULT_TZ


async def _project(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> Project:
    project = await session.get(Project, project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    return project


async def _check_refs(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, *,
    location_id: uuid.UUID | None, work_item_id: uuid.UUID | None,
    cost_code_id: uuid.UUID | None,
) -> CostCode | None:  # fmt: skip
    for model, ref in ((Location, location_id), (WorkItem, work_item_id)):
        if ref is None:
            continue
        record = await session.get(model, ref)
        if record is None or record.org_id != ctx.org_id or record.project_id != project_id:
            raise InvalidReference(f"{model.__tablename__} {ref}")
    if cost_code_id is None:
        return None
    code = await session.get(CostCode, cost_code_id)
    if code is None or code.org_id != ctx.org_id:
        raise InvalidReference(f"core_cost_code {cost_code_id}")
    return code


def can_edit(ctx: ServiceContext, photo: SitePhoto) -> bool:
    if ctx.can(MANAGE, photo.project_id):
        return True
    return photo.uploaded_by == ctx.user_id and ctx.can(UPLOAD, photo.project_id)


async def _photo(session: AsyncSession, ctx: ServiceContext, photo_id: uuid.UUID) -> SitePhoto:
    photo = await session.get(SitePhoto, photo_id)
    if photo is None:
        raise NotFound("photo not found")
    check_org(ctx, photo.org_id)
    return photo


async def _editable(session: AsyncSession, ctx: ServiceContext, photo_id: uuid.UUID) -> SitePhoto:
    photo = await _photo(session, ctx, photo_id)
    require(ctx, READ, photo.project_id)
    if not can_edit(ctx, photo):
        require(ctx, MANAGE, photo.project_id)  # raises PermissionDenied
    return photo


def file_name(project_code: str, taken_at: datetime, photo_id: uuid.UUID, ext: str, tz: str) -> str:
    local = taken_at.astimezone(ZoneInfo(tz))
    return files.clean_filename(f"{project_code}_{local:%Y%m%d-%H%M%S}_{str(photo_id)[:8]}.{ext}")


# --- photos ------------------------------------------------------------------------------


async def photo_owner(
    session: AsyncSession, ctx: ServiceContext, entity_id: uuid.UUID
) -> uuid.UUID | None:
    """Attachable owner of `site.photo` (D-109): the photo's project."""
    return (await _photo(session, ctx, entity_id)).project_id


async def upload_photo(
    session: AsyncSession, ctx: ServiceContext, store: ObjectStore, *,
    filename: str, data: bytes, meta: PhotoMeta,
) -> tuple[SitePhoto, bool]:  # fmt: skip
    """Store an image as a site photo. Returns (photo, created); the same bytes sent again to
    the same project return the existing photo (a retried upload)."""
    require(ctx, UPLOAD, meta.project_id)
    project = await _project(session, ctx, meta.project_id)
    code = await _check_refs(
        session, ctx, project.id, location_id=meta.location_id,
        work_item_id=meta.work_item_id, cost_code_id=meta.cost_code_id,
    )  # fmt: skip
    if not data:
        raise UnsupportedFile("empty file")
    source_sha = hashlib.sha256(data).hexdigest()
    existing = await session.scalar(
        select(SitePhoto).where(
            SitePhoto.org_id == ctx.org_id,
            SitePhoto.project_id == project.id,
            SitePhoto.source_sha256 == source_sha,
        )
    )
    if existing is not None:
        return existing, False
    content_type = sniff(data, files.clean_filename(filename))
    if content_type not in IMAGE_TYPES:
        raise UnsupportedFile("site photos are JPEG, PNG or WebP images")

    tz = await _org_tz(session, ctx)
    taken_at = image_taken_at(data, tz) or meta.taken_at or utcnow()
    if taken_at > utcnow() + timedelta(days=1):
        taken_at = utcnow()  # a camera with a wrong clock must not sort first forever
    photo = SitePhoto(
        org_id=ctx.org_id, project_id=project.id, source_sha256=source_sha,
        taken_at=taken_at.astimezone(UTC), uploaded_by=ctx.user_id,
        location_id=meta.location_id, work_item_id=meta.work_item_id,
        cost_code_id=meta.cost_code_id, tags=meta.tags, note=meta.note,
    )  # fmt: skip
    with ctx.acting():
        session.add(photo)
        await session.flush()

    user = await session.get(User, ctx.user_id) if ctx.user_id else None
    description = (
        f"BuildOwl site photo; project={project.code}; "
        f"cost_code={code.code if code else '-'}; photo={photo.id}"
    )
    try:
        stamped = stamp_jpeg(
            data, description=description, artist=user.display_name if user else "",
            taken_at=photo.taken_at, tz=tz,
        )  # fmt: skip
    except (OSError, ValueError) as exc:  # corrupt image despite valid magic bytes
        raise UnsupportedFile(f"unreadable image: {exc}") from None
    name = file_name(project.code, photo.taken_at, photo.id, EXTENSIONS[content_type], tz)
    attachment = await files.upload(
        session, ctx, store, filename=name, data=stamped, entity=PHOTO, entity_id=photo.id
    )
    with ctx.acting():
        photo.attachment_id = attachment.id
        await session.flush()
    return photo, True


async def get_photo(session: AsyncSession, ctx: ServiceContext, photo_id: uuid.UUID) -> PhotoRow:
    photo = await _photo(session, ctx, photo_id)
    require(ctx, READ, photo.project_id)
    attachment = await session.get(Attachment, photo.attachment_id) if photo.attachment_id else None
    user = await session.get(User, photo.uploaded_by) if photo.uploaded_by else None
    return PhotoRow(photo, attachment, user.display_name if user else None)


async def list_photos(
    session: AsyncSession, ctx: ServiceContext, filters: PhotoFilter, *,
    after: tuple[datetime, uuid.UUID] | None = None, limit: int = 50,
) -> list[PhotoRow]:  # fmt: skip
    """A project's photos, newest capture first."""
    require(ctx, READ, filters.project_id)
    query = (
        select(SitePhoto, Attachment, User.display_name)
        .outerjoin(Attachment, Attachment.id == SitePhoto.attachment_id)
        .outerjoin(User, User.id == SitePhoto.uploaded_by)
        .where(SitePhoto.org_id == ctx.org_id, SitePhoto.project_id == filters.project_id)
    )
    tz = ZoneInfo(await _org_tz(session, ctx))
    if filters.date_from is not None:
        start = datetime.combine(filters.date_from, time(), tz)
        query = query.where(SitePhoto.taken_at >= start)
    if filters.date_to is not None:
        end = datetime.combine(filters.date_to + timedelta(days=1), time(), tz)
        query = query.where(SitePhoto.taken_at < end)
    for column, value in (
        (SitePhoto.location_id, filters.location_id),
        (SitePhoto.work_item_id, filters.work_item_id),
        (SitePhoto.cost_code_id, filters.cost_code_id),
        (SitePhoto.uploaded_by, filters.uploaded_by),
    ):
        if value is not None:
            query = query.where(column == value)
    if filters.tag:
        tags = normalize_tags([filters.tag])
        if tags:
            query = query.where(SitePhoto.tags.contains(tags))
    if after is not None:
        query = query.where(
            (SitePhoto.taken_at < after[0])
            | ((SitePhoto.taken_at == after[0]) & (SitePhoto.id < after[1]))
        )
    query = query.order_by(SitePhoto.taken_at.desc(), SitePhoto.id.desc()).limit(limit)
    return [PhotoRow(p, a, name) for p, a, name in (await session.execute(query)).all()]


async def update_photo(
    session: AsyncSession, ctx: ServiceContext, photo_id: uuid.UUID, data: PhotoUpdate
) -> SitePhoto:
    photo = await _editable(session, ctx, photo_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("tags") is None and "tags" in changes:
        changes["tags"] = []
    merged = {
        key: changes.get(key, getattr(photo, key))
        for key in ("location_id", "work_item_id", "cost_code_id")
    }
    await _check_refs(session, ctx, photo.project_id, **merged)
    with ctx.acting():
        for key, value in changes.items():
            setattr(photo, key, value)
        await session.flush()
    return photo


async def delete_photo(
    session: AsyncSession, ctx: ServiceContext, photo_id: uuid.UUID
) -> list[str]:
    """Delete the photo and its file. Returns object keys to purge after commit."""
    photo = await _editable(session, ctx, photo_id)
    if await punch.photo_linked(session, photo.id):
        raise PhotoLinked(str(photo.id))
    keys: list[str] = []
    if photo.attachment_id is not None:
        keys = await files.delete(session, ctx, photo.attachment_id, by_owner=True)
    with ctx.acting():
        await session.delete(photo)
        await session.flush()
    return keys


# --- daily reports -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ReportRow:
    report: DailyReport
    document: Document
    headcount: int
    equipment_count: int

    @property
    def changed_at(self) -> datetime:
        return max(self.report.updated_at, self.document.updated_at)


async def _live_report(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, day: date,
    exclude: uuid.UUID | None = None,
) -> DailyReport | None:  # fmt: skip
    query = (
        select(DailyReport)
        .join(Document, (Document.entity_id == DailyReport.id) & (Document.doc_type == REPORT_DOC))
        .where(
            DailyReport.org_id == ctx.org_id,
            DailyReport.project_id == project_id,
            DailyReport.report_date == day,
            Document.status != "cancelled",
        )
    )
    if exclude is not None:
        query = query.where(DailyReport.id != exclude)
    return await session.scalar(query.limit(1))


async def _check_parties(
    session: AsyncSession, ctx: ServiceContext, crew: list[CrewIn] | None
) -> None:
    for line in crew or []:
        if line.party_id is None:
            continue
        party = await session.get(Party, line.party_id)
        if party is None or party.org_id != ctx.org_id:
            raise InvalidReference(f"core_party {line.party_id}")


async def _replace_lines(
    session: AsyncSession, ctx: ServiceContext, report: DailyReport,
    crew: list[CrewIn] | None, equipment: list[EquipmentIn] | None,
) -> None:  # fmt: skip
    """Swap the lines row by row (each delete and insert is audited)."""
    if crew is not None:
        for row in await session.scalars(select(DailyCrew).where(DailyCrew.report_id == report.id)):
            await session.delete(row)
        for i, line in enumerate(crew):
            session.add(DailyCrew(org_id=ctx.org_id, report_id=report.id, position=i,
                                  **line.model_dump()))  # fmt: skip
    if equipment is not None:
        rows = await session.scalars(
            select(DailyEquipment).where(DailyEquipment.report_id == report.id)
        )
        for row in rows:
            await session.delete(row)
        for i, line in enumerate(equipment):
            session.add(DailyEquipment(org_id=ctx.org_id, report_id=report.id, position=i,
                                       **line.model_dump()))  # fmt: skip
    await session.flush()


async def _get_report(
    session: AsyncSession, ctx: ServiceContext, report_id: uuid.UUID, permission: str
) -> DailyReport:
    report = await session.get(DailyReport, report_id)
    if report is None:
        raise NotFound("daily report not found")
    check_org(ctx, report.org_id)
    require(ctx, permission, report.project_id)
    return report


async def create_report(
    session: AsyncSession, ctx: ServiceContext, data: DailyReportCreate
) -> DailyReport:
    require(ctx, REPORT_WRITE, data.project_id)
    await _project(session, ctx, data.project_id)
    if await _live_report(session, ctx, data.project_id, data.report_date) is not None:
        raise ReportExists(f"report for {data.report_date} exists")
    await _check_parties(session, ctx, data.crew)
    fields = data.model_dump(exclude={"crew", "equipment", "progress"})
    report = DailyReport(org_id=ctx.org_id, **fields)
    await progress.check_lines(session, ctx.org_id, report, data.progress or [])
    with ctx.acting():
        session.add(report)
        await session.flush()
        await documents.create_document(session, ctx, REPORT_DOC, report.id, report.project_id)
        await _replace_lines(session, ctx, report, data.crew or [], data.equipment or [])
        await progress.replace_lines(session, ctx.org_id, report, data.progress or [])
    return report


async def update_report(
    session: AsyncSession, ctx: ServiceContext, report_id: uuid.UUID, data: DailyReportUpdate
) -> DailyReport:
    report = await _get_report(session, ctx, report_id, REPORT_WRITE)
    documents.ensure_editable(await documents.lock_document(session, ctx, REPORT_DOC, report))
    await _check_parties(session, ctx, data.crew)
    changes = data.model_dump(exclude_unset=True, exclude={"crew", "equipment", "progress"})
    lo = changes.get("temp_min", report.temp_min)
    hi = changes.get("temp_max", report.temp_max)
    if lo is not None and hi is not None and lo > hi:
        raise TemperatureOrder("temp_min above temp_max")
    if data.progress is not None:
        await progress.check_lines(session, ctx.org_id, report, data.progress)
    with ctx.acting():
        for name, value in changes.items():
            setattr(report, name, value)
        await _replace_lines(session, ctx, report, data.crew, data.equipment)
        if data.progress is not None:
            await progress.replace_lines(session, ctx.org_id, report, data.progress)
    session.expire(report)
    await session.refresh(report)
    return report


async def submit_report(
    session: AsyncSession, ctx: ServiceContext, report_id: uuid.UUID
) -> Document:
    report = await _get_report(session, ctx, report_id, REPORT_WRITE)
    doc = await documents.lock_document(session, ctx, REPORT_DOC, report)
    # re-check: a report for an earlier day may have been approved since the entry was made
    lines = [
        ProgressIn(work_item_id=e.work_item_id, quantity=e.quantity, percent=e.percent,
                   reason=e.reason)
        for e in await progress.report_entries(session, report)
    ]  # fmt: skip
    await progress.check_lines(session, ctx.org_id, report, lines)
    return await documents.submit(session, ctx, doc)


async def _rows(
    session: AsyncSession, ctx: ServiceContext, reports: list[tuple[DailyReport, Document]]
) -> list[ReportRow]:
    ids = [r.id for r, _ in reports]
    heads: dict[uuid.UUID, int] = {}
    machines: dict[uuid.UUID, int] = {}
    if ids:
        for rid, total in await session.execute(
            select(DailyCrew.report_id, func.sum(DailyCrew.headcount))
            .where(DailyCrew.report_id.in_(ids))
            .group_by(DailyCrew.report_id)
        ):
            heads[rid] = int(total)
        for rid, total in await session.execute(
            select(DailyEquipment.report_id, func.sum(DailyEquipment.quantity))
            .where(DailyEquipment.report_id.in_(ids))
            .group_by(DailyEquipment.report_id)
        ):
            machines[rid] = int(total)
    return [ReportRow(r, d, heads.get(r.id, 0), machines.get(r.id, 0)) for r, d in reports]


async def get_report(
    session: AsyncSession, ctx: ServiceContext, report_id: uuid.UUID
) -> tuple[ReportRow, list[DailyCrew], list[DailyEquipment]]:
    report = await _get_report(session, ctx, report_id, READ)
    doc = await documents.get_document(session, ctx, REPORT_DOC, report.id)
    crew = list(await session.scalars(
        select(DailyCrew).where(DailyCrew.report_id == report.id).order_by(DailyCrew.position)
    ))  # fmt: skip
    equipment = list(await session.scalars(
        select(DailyEquipment).where(DailyEquipment.report_id == report.id)
        .order_by(DailyEquipment.position)
    ))  # fmt: skip
    (row,) = await _rows(session, ctx, [(report, doc)])
    return row, crew, equipment


async def report_photos(
    session: AsyncSession, ctx: ServiceContext, report: DailyReport
) -> list[PhotoRow]:
    """Photos of the project taken on the report's day (org-local), oldest first."""
    rows = await list_photos(
        session, ctx,
        PhotoFilter(project_id=report.project_id, date_from=report.report_date,
                    date_to=report.report_date),
        limit=MAX_DAY_PHOTOS,
    )  # fmt: skip
    return rows[::-1]


MAX_DAY_PHOTOS = 200


async def list_reports(
    session: AsyncSession, ctx: ServiceContext, filters: DailyReportFilter,
    *, offset: int = 0, limit: int = 50,
) -> list[ReportRow]:  # fmt: skip
    """A project's reports, newest day first."""
    require(ctx, READ, filters.project_id)
    query = (
        select(DailyReport, Document)
        .join(Document, (Document.entity_id == DailyReport.id) & (Document.doc_type == REPORT_DOC))
        .where(DailyReport.org_id == ctx.org_id, DailyReport.project_id == filters.project_id)
    )
    if filters.date_from is not None:
        query = query.where(DailyReport.report_date >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(DailyReport.report_date <= filters.date_to)
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    query = query.order_by(DailyReport.report_date.desc(), Document.created_at.desc(),
                           DailyReport.id)  # fmt: skip
    rows = [(r, d) for r, d in (await session.execute(query.offset(offset).limit(limit))).all()]
    return await _rows(session, ctx, rows)


async def previous_report(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, before: date
) -> DailyReport | None:
    """The latest live report before `before` (a template for the next day)."""
    require(ctx, READ, project_id)
    return await session.scalar(
        select(DailyReport)
        .join(Document, (Document.entity_id == DailyReport.id) & (Document.doc_type == REPORT_DOC))
        .where(
            DailyReport.org_id == ctx.org_id,
            DailyReport.project_id == project_id,
            DailyReport.report_date < before,
            Document.status != "cancelled",
        )
        .order_by(DailyReport.report_date.desc())
        .limit(1)
    )


# --- progress ----------------------------------------------------------------------------


async def report_progress(
    session: AsyncSession, ctx: ServiceContext, report: DailyReport
) -> list[progress.EntryRow]:
    """The report's progress entries with their work items and previous approved state."""
    require(ctx, READ, report.project_id)
    return await progress.entry_rows(session, report)


async def progress_summary(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, as_of: date | None = None
) -> progress.Summary:
    """Leaf work items' approved state and the project's physical progress %."""
    require(ctx, READ, project_id)
    await _project(session, ctx, project_id)
    return await progress.summary(session, ctx.org_id, project_id, as_of)


async def on_report_approved(event: Event, session: AsyncSession) -> None:
    """Publish site.progress.recorded when an approved report carries progress entries."""
    report = await session.get(DailyReport, uuid.UUID(str(event.payload["entity_id"])))
    if report is None or not await progress.report_entries(session, report):
        return
    result = await progress.summary(session, report.org_id, report.project_id)
    recorded = Event(
        events.PROGRESS_RECORDED, report.org_id,
        {"report_id": str(report.id), "report_date": report.report_date.isoformat(),
         "physical_percent": str(result.physical_percent)},
        project_id=report.project_id, actor_id=event.actor_id,
    )  # fmt: skip
    await bus.publish(recorded, session, await enabled_modules(session, report.org_id))

"""site service: other modules call only this; permission checks here.

Site photos: the image is a core attachment (entity `site.photo`, managed: removed only here)
whose JPEG carries project, cost code, uploader and capture time in EXIF and a fixed name
`<project code>_<YYYYMMDD-HHMMSS local>_<photo id[:8]>.<ext>` (D-117). The uploader edits or
deletes their own photos; `site.photo.manage` covers everyone's."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import files
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.db import utcnow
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
    Location,
    Org,
    Project,
    User,
    WorkItem,
)
from buildowl.core.storage import ObjectStore
from buildowl.modules.site.models import SitePhoto
from buildowl.modules.site.schemas import PhotoFilter, PhotoMeta, PhotoUpdate, normalize_tags

READ = "site.read"
UPLOAD = "site.photo.upload"
MANAGE = "site.photo.manage"
PHOTO = "site.photo"
DEFAULT_TZ = "Europe/Istanbul"
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


class InvalidReference(Conflict):
    """A location / work item is not in the photo's project, or a cost code is missing."""

    code = "invalid_reference"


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
    keys: list[str] = []
    if photo.attachment_id is not None:
        keys = await files.delete(session, ctx, photo.attachment_id, by_owner=True)
    with ctx.acting():
        await session.delete(photo)
        await session.flush()
    return keys

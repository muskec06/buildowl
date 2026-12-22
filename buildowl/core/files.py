"""Attachments: upload (sniff, limits, dedupe, image thumbnail + EXIF), list, read, delete.

Rights follow the target: a document attachment needs the document's read (view) or write
(upload/delete) rule; a project attachment needs core.files.read / core.files.write on the
project. Adding to any document is allowed (like comments); deleting only while it is a draft.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import PurePath

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import antivirus
from buildowl.core import documents as docs
from buildowl.core.config import max_upload_bytes
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.filetypes import IMAGE_TYPES, UnsupportedFile, process_image, sniff
from buildowl.core.models import Attachment, Document, Org, Project
from buildowl.core.modules import enabled_modules
from buildowl.core.permissions import FILES_READ, FILES_WRITE
from buildowl.core.registry import Registry, registry, resolve
from buildowl.core.storage import ObjectStore


class FileTooLarge(ValueError):
    pass


class AttachmentManaged(Conflict):
    """The file belongs to a module record (Attachable.managed): remove it there."""

    code = "attachment_managed"


@dataclass(frozen=True, slots=True)
class Target:
    document: Document | None
    project_id: uuid.UUID | None
    entity: str | None = None
    entity_id: uuid.UUID | None = None


def clean_filename(name: str) -> str:
    base = PurePath(name.replace("\\", "/")).name.strip()
    base = "".join(ch for ch in base if ch.isprintable() and ch not in '<>:"|?*')
    return base[:200] or "file"


def _key(org_id: uuid.UUID, sha: str, suffix: str = "") -> str:
    return f"{org_id}/{sha[:2]}/{sha}{suffix}"


async def _target(
    session: AsyncSession,
    ctx: ServiceContext,
    document_id: uuid.UUID | None,
    project_id: uuid.UUID | None,
    write: bool,
    entity: str | None = None,
    entity_id: uuid.UUID | None = None,
    reg: Registry = registry,
) -> Target:
    if document_id is not None:
        doc = await docs.get_document_by_id(session, ctx, document_id)
        (docs.require_write if write else docs.require_read)(ctx, doc)
        return Target(doc, doc.project_id)
    if entity is not None or entity_id is not None:
        if entity is None or entity_id is None:
            raise ValueError("entity and entity_id go together")
        kind = reg.attachable(entity, await enabled_modules(session, ctx.org_id, reg))
        if kind is None:
            raise NotFound(f"no attachable {entity!r}")
        owner_project: uuid.UUID | None = await resolve(kind.owner)(session, ctx, entity_id)
        require(ctx, kind.write if write else kind.read, owner_project)
        return Target(None, owner_project, entity, entity_id)
    if project_id is None:
        raise ValueError("document_id, entity or project_id is required")
    project = await session.get(Project, project_id)
    if project is None:
        raise NotFound("project not found")
    check_org(ctx, project.org_id)
    require(ctx, FILES_WRITE if write else FILES_READ, project_id)
    return Target(None, project_id)


async def upload(
    session: AsyncSession,
    ctx: ServiceContext,
    store: ObjectStore,
    *,
    filename: str,
    data: bytes,
    document_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    entity: str | None = None,
    entity_id: uuid.UUID | None = None,
) -> Attachment:
    target = await _target(
        session, ctx, document_id, project_id, write=True, entity=entity, entity_id=entity_id
    )
    if len(data) > max_upload_bytes():
        raise FileTooLarge(f"file exceeds {max_upload_bytes()} bytes")
    if not data:
        raise UnsupportedFile("empty file")
    name = clean_filename(filename)
    content_type = sniff(data, name)
    sha = hashlib.sha256(data).hexdigest()
    doc_id = target.document.id if target.document else None

    existing = await session.scalar(
        select(Attachment).where(
            Attachment.org_id == ctx.org_id,
            Attachment.project_id.is_not_distinct_from(target.project_id),
            Attachment.document_id.is_not_distinct_from(doc_id),
            Attachment.entity.is_not_distinct_from(target.entity),
            Attachment.entity_id.is_not_distinct_from(target.entity_id),
            Attachment.sha256 == sha,
        )
    )
    if existing is not None:
        return existing  # same content already attached here

    await antivirus.scan(data)
    key = _key(ctx.org_id, sha)
    if not await store.exists(key):
        await store.put(key, data, content_type)
    row = Attachment(
        org_id=ctx.org_id, project_id=target.project_id, document_id=doc_id,
        entity=target.entity, entity_id=target.entity_id, filename=name,
        content_type=content_type, size=len(data), sha256=sha, storage_key=key,
        uploaded_by=ctx.user_id,
    )  # fmt: skip
    if content_type in IMAGE_TYPES:
        org = await session.get(Org, ctx.org_id)
        try:
            info = process_image(data, org.timezone if org else "Europe/Istanbul")
        except (OSError, ValueError) as exc:  # corrupt image despite valid magic bytes
            raise UnsupportedFile(f"unreadable image: {exc}") from None
        thumb_key = _key(ctx.org_id, sha, ".thumb.jpg")
        if not await store.exists(thumb_key):
            await store.put(thumb_key, info.thumbnail, "image/jpeg")
        row.thumbnail_key, row.width, row.height = thumb_key, info.width, info.height
        row.taken_at, row.latitude, row.longitude = info.taken_at, info.latitude, info.longitude
    with ctx.acting():
        session.add(row)
        await session.flush()
    return row


async def list_attachments(
    session: AsyncSession,
    ctx: ServiceContext,
    *,
    document_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    entity: str | None = None,
    entity_id: uuid.UUID | None = None,
) -> list[Attachment]:
    """Attachments of a document, of a module record, or project-level attachments."""
    target = await _target(
        session, ctx, document_id, project_id, write=False, entity=entity, entity_id=entity_id
    )
    doc_id = target.document.id if target.document else None
    query = select(Attachment).where(
        Attachment.org_id == ctx.org_id,
        Attachment.document_id.is_not_distinct_from(doc_id),
        Attachment.entity.is_not_distinct_from(target.entity),
        Attachment.entity_id.is_not_distinct_from(target.entity_id),
    )
    if doc_id is None and target.entity is None:
        query = query.where(Attachment.project_id == target.project_id)
    rows = await session.scalars(query.order_by(Attachment.created_at, Attachment.id))
    return list(rows)


async def get_attachment(
    session: AsyncSession, ctx: ServiceContext, attachment_id: uuid.UUID, *, write: bool = False
) -> Attachment:
    row = await session.get(Attachment, attachment_id)
    if row is None:
        raise NotFound("attachment not found")
    check_org(ctx, row.org_id)
    await _target(
        session, ctx, row.document_id, row.project_id, write=write, entity=row.entity,
        entity_id=row.entity_id,
    )  # fmt: skip
    return row


async def read(
    session: AsyncSession,
    ctx: ServiceContext,
    store: ObjectStore,
    attachment_id: uuid.UUID,
    *,
    thumbnail: bool = False,
) -> tuple[Attachment, bytes]:
    row = await get_attachment(session, ctx, attachment_id)
    key = row.thumbnail_key if thumbnail else row.storage_key
    if key is None:
        raise NotFound("no thumbnail")
    return row, await store.get(key)


async def delete(
    session: AsyncSession, ctx: ServiceContext, attachment_id: uuid.UUID, *,
    by_owner: bool = False, reg: Registry = registry,
) -> list[str]:  # fmt: skip
    """Delete the attachment row. Returns object keys no longer referenced in the org: the
    caller removes them from the store after commit (a rollback must not lose bytes)."""
    row = await get_attachment(session, ctx, attachment_id, write=True)
    if row.entity is not None and not by_owner:
        kind = reg.attachable(row.entity)
        if kind is not None and kind.managed:
            raise AttachmentManaged(f"{row.entity} files are removed by their module")
    if row.document_id is not None:
        doc = await session.get(Document, row.document_id)
        if doc is not None:
            await docs.lock(session, doc)  # not while it is being submitted
            docs.ensure_editable(doc)  # evidence of a submitted document stays
    keys = [k for k in (row.storage_key, row.thumbnail_key) if k]
    with ctx.acting():
        await session.delete(row)
        await session.flush()
    still_used = await session.scalar(
        select(func.count())
        .select_from(Attachment)
        .where(Attachment.org_id == ctx.org_id, Attachment.sha256 == row.sha256)
    )
    return [] if still_used else keys


async def purge(store: ObjectStore, keys: list[str]) -> None:
    for key in keys:
        await store.delete(key)

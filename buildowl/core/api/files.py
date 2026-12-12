"""/api/v1/files: upload, list, download (or redirect to a presigned URL), thumbnail, delete."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from urllib.parse import quote

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from buildowl.core import files
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.config import max_upload_bytes
from buildowl.core.context import NotFound, PermissionDenied
from buildowl.core.documents import DocumentLocked
from buildowl.core.filetypes import UnsupportedFile
from buildowl.core.models import Attachment
from buildowl.core.storage import ObjectStore

router = APIRouter(prefix="/api/v1/files", tags=["files"])


def get_store(request: Request) -> ObjectStore:
    return request.app.state.store


StoreDep = Annotated[ObjectStore, Depends(get_store)]


class AttachmentOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID | None
    project_id: uuid.UUID | None
    entity: str | None
    entity_id: uuid.UUID | None
    filename: str
    content_type: str
    size: int
    sha256: str
    has_thumbnail: bool
    width: int | None
    height: int | None
    taken_at: datetime | None
    latitude: Decimal | None
    longitude: Decimal | None
    uploaded_by: uuid.UUID | None
    created_at: datetime


def _out(row: Attachment) -> AttachmentOut:
    return AttachmentOut(
        id=row.id, document_id=row.document_id, project_id=row.project_id, entity=row.entity,
        entity_id=row.entity_id,
        filename=row.filename, content_type=row.content_type, size=row.size,
        sha256=row.sha256, has_thumbnail=row.thumbnail_key is not None, width=row.width,
        height=row.height, taken_at=row.taken_at, latitude=row.latitude,
        longitude=row.longitude, uploaded_by=row.uploaded_by, created_at=row.created_at,
    )  # fmt: skip


def _error(exc: Exception) -> HTTPException:
    mapping: list[tuple[type[Exception], int, str]] = [
        (NotFound, 404, "not_found"),
        (PermissionDenied, 403, "forbidden"),
        (DocumentLocked, 409, "document_locked"),
        (files.AttachmentManaged, 409, "attachment_managed"),
        (files.FileTooLarge, 413, "file_too_large"),
        (UnsupportedFile, 415, "unsupported_file"),
        (ValueError, 422, "invalid_request"),
    ]
    for kind, code, name in mapping:
        if isinstance(exc, kind):
            return HTTPException(code, detail={"code": name})
    raise exc


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload(
    session: SessionDep,
    ctx: ContextDep,
    store: StoreDep,
    file: Annotated[UploadFile, File()],
    document_id: Annotated[uuid.UUID | None, Form()] = None,
    project_id: Annotated[uuid.UUID | None, Form()] = None,
    entity: Annotated[str | None, Form(max_length=64)] = None,
    entity_id: Annotated[uuid.UUID | None, Form()] = None,
) -> AttachmentOut:
    data = await file.read(max_upload_bytes() + 1)
    try:
        row = await files.upload(
            session, ctx, store, filename=file.filename or "file", data=data,
            document_id=document_id, project_id=project_id, entity=entity, entity_id=entity_id,
        )  # fmt: skip
    except Exception as exc:
        raise _error(exc) from None
    return _out(row)


@router.get("")
async def list_files(
    session: SessionDep,
    ctx: ContextDep,
    document_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    entity: Annotated[str | None, Query(max_length=64)] = None,
    entity_id: uuid.UUID | None = None,
) -> list[AttachmentOut]:
    try:
        rows = await files.list_attachments(
            session, ctx, document_id=document_id, project_id=project_id, entity=entity,
            entity_id=entity_id,
        )  # fmt: skip
    except Exception as exc:
        raise _error(exc) from None
    return [_out(r) for r in rows]


async def _content(
    session: SessionDep, ctx: ContextDep, store: ObjectStore, attachment_id: uuid.UUID,
    thumbnail: bool,
) -> Response:  # fmt: skip
    try:
        row = await files.get_attachment(session, ctx, attachment_id)
        key = row.thumbnail_key if thumbnail else row.storage_key
        if key is None:
            raise NotFound("no thumbnail")
        direct = await store.url(key, row.filename)
        if direct is not None:
            return RedirectResponse(direct, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
        _, data = await files.read(session, ctx, store, attachment_id, thumbnail=thumbnail)
    except Exception as exc:
        raise _error(exc) from None
    media = "image/jpeg" if thumbnail else row.content_type
    disposition = "inline" if thumbnail else "attachment"
    return Response(
        data,
        media_type=media,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(row.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )


@router.get("/{attachment_id}/content")
async def content(
    attachment_id: uuid.UUID, session: SessionDep, ctx: ContextDep, store: StoreDep
) -> Response:
    return await _content(session, ctx, store, attachment_id, thumbnail=False)


@router.get("/{attachment_id}/thumbnail")
async def thumbnail(
    attachment_id: uuid.UUID, session: SessionDep, ctx: ContextDep, store: StoreDep
) -> Response:
    return await _content(session, ctx, store, attachment_id, thumbnail=True)


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove(
    attachment_id: uuid.UUID,
    session: SessionDep,
    ctx: ContextDep,
    store: StoreDep,
    background: BackgroundTasks,
) -> None:
    try:
        orphans = await files.delete(session, ctx, attachment_id)
    except Exception as exc:
        raise _error(exc) from None
    # Background tasks run after the request transaction has been committed.
    background.add_task(files.purge, store, orphans)

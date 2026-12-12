"""site HTTP endpoints under /api/v1/site/.

Photo bytes are served by core: /api/v1/files/{attachment_id}/content and /thumbnail."""

from __future__ import annotations

import uuid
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

from buildowl.core import files
from buildowl.core.api.common import (
    MAX_PAGE,
    IdempotencyDep,
    Page,
    decode_cursor,
    encode_cursor,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.files import StoreDep
from buildowl.core.config import max_upload_bytes
from buildowl.core.context import ServiceContext
from buildowl.core.filetypes import UnsupportedFile
from buildowl.modules.site import service
from buildowl.modules.site.schemas import PhotoFilter, PhotoMeta, PhotoOut, PhotoUpdate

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

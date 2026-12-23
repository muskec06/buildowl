"""/api/v1/notifications: list (cursor, updated_after), unread count, mark read, preferences.

Items carry the i18n key (`notification.<kind>`) and its params; the web app renders text."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from buildowl.core import notifications, push
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.models import Notification

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: str
    message_key: str
    params: dict[str, Any]
    document_id: uuid.UUID | None
    project_id: uuid.UUID | None
    read: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, n: Notification) -> NotificationOut:
        return cls(
            id=n.id, kind=n.kind, message_key=notifications.message_key(n), params=n.params,
            document_id=n.document_id, project_id=n.project_id, read=n.read_at is not None,
            created_at=n.created_at, updated_at=n.updated_at,
        )  # fmt: skip


class PageOut(BaseModel):
    items: list[NotificationOut]
    next_cursor: str | None
    unread: int


class ReadIn(BaseModel):
    ids: list[uuid.UUID] | None = Field(default=None, max_length=500)  # None = all


class PreferenceIn(BaseModel):
    kind: str
    channel: str = notifications.IN_APP
    enabled: bool


def _bad(code: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"code": code})


@router.get("")
async def list_notifications(
    session: SessionDep,
    ctx: ContextDep,
    cursor: str | None = None,
    updated_after: datetime | None = None,
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=notifications.MAX_PAGE),
) -> PageOut:
    if updated_after is not None and updated_after.tzinfo is None:
        raise _bad("timezone_required")
    try:
        page = await notifications.list_for_user(
            session, ctx, limit=limit, cursor=cursor, updated_after=updated_after,
            unread_only=unread_only,
        )  # fmt: skip
    except ValueError:
        raise _bad("invalid_cursor") from None
    return PageOut(
        items=[NotificationOut.of(n) for n in page.items],
        next_cursor=page.next_cursor,
        unread=page.unread,
    )


@router.get("/unread-count")
async def unread(session: SessionDep, ctx: ContextDep) -> dict[str, int]:
    return {"unread": await notifications.unread_count(session, ctx)}


@router.post("/read")
async def mark_read(body: ReadIn, session: SessionDep, ctx: ContextDep) -> dict[str, int]:
    return {"marked": await notifications.mark_read(session, ctx, body.ids)}


@router.get("/preferences")
async def get_preferences(session: SessionDep, ctx: ContextDep) -> dict[str, dict[str, bool]]:
    return await notifications.preferences(session, ctx)


@router.put("/preferences")
async def put_preference(
    body: PreferenceIn, session: SessionDep, ctx: ContextDep
) -> dict[str, dict[str, bool]]:
    try:
        await notifications.set_preference(session, ctx, body.kind, body.channel, body.enabled)
    except ValueError:
        raise _bad("unknown_preference") from None
    return await notifications.preferences(session, ctx)


class DeviceIn(BaseModel):
    platform: str = Field(pattern="^(android|ios)$")
    token: str = Field(min_length=8, max_length=512)


class DeviceOut(BaseModel):
    platform: str
    registered: bool


@router.post("/devices")
async def register_device(body: DeviceIn, session: SessionDep, ctx: ContextDep) -> DeviceOut:
    """The phone's push token for the signed-in user (D-140); push must be on (409)."""
    if notifications.channel(push.PUSH) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "push_off"})
    device = await push.register_device(session, ctx, body.platform, body.token)
    return DeviceOut(platform=device.platform, registered=True)


class DeviceTokenIn(BaseModel):
    token: str = Field(min_length=8, max_length=512)


@router.post("/devices/remove")
async def remove_device(
    body: DeviceTokenIn, session: SessionDep, ctx: ContextDep
) -> dict[str, bool]:
    """Forget this user's token (logout); unknown tokens answer removed=false. The token is in
    the body: paths are written to the request log (D-143)."""
    return {"removed": await push.remove_device(session, ctx, body.token)}

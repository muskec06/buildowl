"""/api/v1/views: the caller's saved list views (D-089)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from buildowl.core import views
from buildowl.core.api.common import ApiError
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.models import SavedView

router = APIRouter(prefix="/api/v1/views", tags=["views"])

ListKey = Query(pattern=r"^[a-z0-9_.-]{1,100}$")


class ViewIn(BaseModel):
    list_key: str = Field(pattern=r"^[a-z0-9_.-]{1,100}$")
    name: str = Field(min_length=1, max_length=100)
    state: dict[str, Any]


class ViewOut(BaseModel):
    id: uuid.UUID
    list_key: str
    name: str
    state: dict[str, Any]
    updated_at: datetime

    @classmethod
    def of(cls, view: SavedView) -> ViewOut:
        return cls(
            id=view.id,
            list_key=view.list_key,
            name=view.name,
            state=view.state,
            updated_at=view.updated_at,
        )


@router.get("")
async def list_views(
    session: SessionDep, ctx: ContextDep, list_key: str = ListKey
) -> list[ViewOut]:
    return [ViewOut.of(v) for v in await views.list_views(session, ctx, list_key)]


@router.put("")
async def save_view(body: ViewIn, session: SessionDep, ctx: ContextDep) -> ViewOut:
    try:
        view = await views.save_view(session, ctx, body.list_key, body.name.strip(), body.state)
    except views.ViewTooLarge:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "view_too_large") from None
    return ViewOut.of(view)


@router.delete("/{view_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_view(view_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> None:
    await views.delete_view(session, ctx, view_id)

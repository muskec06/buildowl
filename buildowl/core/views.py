"""Saved list views: per user, per list key (e.g. `contract.contracts`), audited like any write.

The state is opaque to the server (filters, sort, columns, density chosen in the web app);
it is size-capped and must be a JSON object."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import NotFound, ServiceContext
from buildowl.core.models import SavedView

MAX_STATE_BYTES = 16_000
MAX_VIEWS_PER_LIST = 50


class ViewTooLarge(ValueError):
    pass


def _user(ctx: ServiceContext) -> uuid.UUID:
    if ctx.user_id is None:
        raise ValueError("saved views need a user")
    return ctx.user_id


async def list_views(session: AsyncSession, ctx: ServiceContext, list_key: str) -> list[SavedView]:
    rows = await session.scalars(
        select(SavedView)
        .where(
            SavedView.org_id == ctx.org_id,
            SavedView.user_id == _user(ctx),
            SavedView.list_key == list_key,
        )
        .order_by(SavedView.name)
    )
    return list(rows)


async def save_view(
    session: AsyncSession, ctx: ServiceContext, list_key: str, name: str, state: dict[str, Any]
) -> SavedView:
    """Create or replace the user's view `name` on `list_key`."""
    if len(json.dumps(state)) > MAX_STATE_BYTES:
        raise ViewTooLarge("view state too large")
    views = await list_views(session, ctx, list_key)
    view = next((v for v in views if v.name == name), None)
    with ctx.acting():
        if view is None:
            if len(views) >= MAX_VIEWS_PER_LIST:
                raise ViewTooLarge("too many views")
            view = SavedView(
                org_id=ctx.org_id, user_id=_user(ctx), list_key=list_key, name=name, state=state
            )
            session.add(view)
        else:
            view.state = state
        await session.flush()
    return view


async def delete_view(session: AsyncSession, ctx: ServiceContext, view_id: uuid.UUID) -> None:
    view = await session.get(SavedView, view_id)
    if view is None or view.org_id != ctx.org_id or view.user_id != _user(ctx):
        raise NotFound("view")
    with ctx.acting():
        await session.delete(view)
        await session.flush()

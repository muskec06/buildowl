"""Punch list: defects and unfinished jobs on site, with photos and status history (D-122).

Status: open → resolved (`site.punch.write`: the fix is reported) → closed
(`site.punch.close`: checked). With `site.punch.close` an item can also be closed straight
from open, sent back from resolved, or reopened when closed; sending back and reopening need
a note. A closed item does not change; every step is written to its history. Photos are site
photos linked with the status they document; a linked photo cannot be deleted."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.db import utcnow
from buildowl.core.models import Location, Party, Project, User, WorkItem
from buildowl.core.orgtime import local_today
from buildowl.modules.site.models import PunchEvent, PunchItem, PunchPhoto, SitePhoto
from buildowl.modules.site.progress import InvalidReference
from buildowl.modules.site.schemas import (
    PunchCreate,
    PunchFilter,
    PunchTransition,
    PunchUpdate,
)

READ = "site.read"
WRITE = "site.punch.write"
CLOSE = "site.punch.close"
PREFIX = "EI"

# (from, to) -> permission
TRANSITIONS: dict[tuple[str, str], str] = {
    ("open", "resolved"): WRITE,
    ("open", "closed"): CLOSE,
    ("resolved", "closed"): CLOSE,
    ("resolved", "open"): CLOSE,
    ("closed", "open"): CLOSE,
}
NOTE_REQUIRED = {("resolved", "open"), ("closed", "open")}


class PunchTransitionInvalid(Conflict):
    code = "punch_transition"


class PunchNoteRequired(Conflict):
    """Sending a fix back or reopening a closed item needs a note."""

    code = "punch_note_required"


class PunchClosed(Conflict):
    """A closed item does not change (reopen it first)."""

    code = "punch_closed"


@dataclass(frozen=True, slots=True)
class PunchRow:
    item: PunchItem
    party_name: str | None
    creator_name: str | None
    photo_count: int
    overdue: bool


def code(item: PunchItem) -> str:
    return f"{PREFIX}-{item.seq:04d}"


def transitions(ctx: ServiceContext, item: PunchItem) -> list[str]:
    """Statuses this user may move the item to."""
    return [
        to
        for (frm, to), perm in TRANSITIONS.items()
        if frm == item.status and ctx.can(perm, item.project_id)
    ]


def can_edit(ctx: ServiceContext, item: PunchItem) -> bool:
    return item.status != "closed" and ctx.can(WRITE, item.project_id)


async def _item(session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID) -> PunchItem:
    item = await session.get(PunchItem, item_id)
    if item is None:
        raise NotFound("punch item not found")
    check_org(ctx, item.org_id)
    require(ctx, READ, item.project_id)
    return item


async def _check_refs(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, values: dict[str, object]
) -> None:
    for name, model in (("location_id", Location), ("work_item_id", WorkItem)):
        ref = values.get(name)
        if ref is None:
            continue
        record = await session.get(model, ref)
        if record is None or record.org_id != ctx.org_id or record.project_id != project_id:
            raise InvalidReference(f"{model.__tablename__} {ref}")
    party_id = values.get("party_id")
    if party_id is not None:
        party = await session.get(Party, party_id)
        if party is None or party.org_id != ctx.org_id:
            raise InvalidReference(f"core_party {party_id}")


async def _attach(
    session: AsyncSession, ctx: ServiceContext, item: PunchItem, photo_ids: Sequence[uuid.UUID]
) -> None:
    """Link photos of the item's project (already linked ones are skipped)."""
    if not photo_ids:
        return
    linked = set(
        await session.scalars(
            select(PunchPhoto.photo_id).where(PunchPhoto.punch_item_id == item.id)
        )
    )
    for photo_id in dict.fromkeys(photo_ids):
        photo = await session.get(SitePhoto, photo_id)
        if photo is None or photo.org_id != ctx.org_id or photo.project_id != item.project_id:
            raise InvalidReference(f"site_photo {photo_id}")
        if photo_id not in linked:
            session.add(PunchPhoto(org_id=ctx.org_id, punch_item_id=item.id, photo_id=photo_id,
                                   stage=item.status))  # fmt: skip
    await session.flush()


def _event(
    ctx: ServiceContext, item: PunchItem, frm: str | None, to: str, note: str | None
) -> PunchEvent:
    return PunchEvent(org_id=ctx.org_id, punch_item_id=item.id, from_status=frm, to_status=to,
                      note=note or None, actor_id=ctx.user_id)  # fmt: skip


async def create_item(session: AsyncSession, ctx: ServiceContext, data: PunchCreate) -> PunchItem:
    require(ctx, WRITE, data.project_id)
    # Lock the project row: numbers are given one at a time per project.
    project = await session.scalar(
        select(Project).where(Project.id == data.project_id).with_for_update()
    )
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    fields = data.model_dump(exclude={"photo_ids"})
    await _check_refs(session, ctx, data.project_id, fields)
    last = await session.scalar(
        select(func.max(PunchItem.seq)).where(PunchItem.project_id == data.project_id)
    )
    item = PunchItem(org_id=ctx.org_id, seq=(last or 0) + 1, status="open",
                     created_by=ctx.user_id, status_changed_at=utcnow(), **fields)  # fmt: skip
    with ctx.acting():
        session.add(item)
        await session.flush()
        session.add(_event(ctx, item, None, "open", None))
        await _attach(session, ctx, item, data.photo_ids)
    return item


async def update_item(
    session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID, data: PunchUpdate
) -> PunchItem:
    item = await _item(session, ctx, item_id)
    require(ctx, WRITE, item.project_id)
    if item.status == "closed":
        raise PunchClosed(code(item))
    changes = data.model_dump(exclude_unset=True)
    if "title" in changes and changes["title"] is None:
        del changes["title"]
    await _check_refs(session, ctx, item.project_id, changes)
    with ctx.acting():
        for name, value in changes.items():
            setattr(item, name, value)
        await session.flush()
    return item


async def transition(
    session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID, data: PunchTransition
) -> PunchItem:
    item = await _item(session, ctx, item_id)
    step = (item.status, data.to)
    permission = TRANSITIONS.get(step)
    if permission is None:
        raise PunchTransitionInvalid(f"{item.status} -> {data.to}")
    require(ctx, permission, item.project_id)
    if step in NOTE_REQUIRED and not (data.note or "").strip():
        raise PunchNoteRequired(code(item))
    with ctx.acting():
        session.add(_event(ctx, item, item.status, data.to, data.note))
        item.status = data.to
        item.status_changed_at = utcnow()
        await session.flush()
        await _attach(session, ctx, item, data.photo_ids)
    return item


async def add_photos(
    session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID, photo_ids: Sequence[uuid.UUID]
) -> PunchItem:
    item = await _item(session, ctx, item_id)
    require(ctx, WRITE, item.project_id)
    if item.status == "closed":
        raise PunchClosed(code(item))
    with ctx.acting():
        await _attach(session, ctx, item, photo_ids)
    return item


async def _rows(
    session: AsyncSession, ctx: ServiceContext, items: Sequence[PunchItem]
) -> list[PunchRow]:
    ids = [i.id for i in items]
    counts: dict[uuid.UUID, int] = {}
    if ids:
        for pid, total in await session.execute(
            select(PunchPhoto.punch_item_id, func.count())
            .where(PunchPhoto.punch_item_id.in_(ids))
            .group_by(PunchPhoto.punch_item_id)
        ):
            counts[pid] = int(total)
    party_ids = {i.party_id for i in items if i.party_id}
    user_ids = {i.created_by for i in items if i.created_by}
    parties: dict[uuid.UUID, str] = {}
    if party_ids:
        query = select(Party.id, Party.name).where(Party.id.in_(party_ids))
        parties = {pid: name for pid, name in await session.execute(query)}
    users: dict[uuid.UUID, str] = {}
    if user_ids:
        query = select(User.id, User.display_name).where(User.id.in_(user_ids))
        users = {uid: name for uid, name in await session.execute(query)}
    today = await local_today(session, ctx.org_id)
    return [
        PunchRow(
            i,
            parties.get(i.party_id) if i.party_id else None,
            users.get(i.created_by) if i.created_by else None,
            counts.get(i.id, 0),
            i.status != "closed" and i.due_date is not None and i.due_date < today,
        )
        for i in items
    ]


async def list_items(
    session: AsyncSession, ctx: ServiceContext, filters: PunchFilter,
    *, offset: int = 0, limit: int = 50,
) -> list[PunchRow]:  # fmt: skip
    """A project's items: open first, then resolved, closed; earliest due date first."""
    require(ctx, READ, filters.project_id)
    query = select(PunchItem).where(
        PunchItem.org_id == ctx.org_id, PunchItem.project_id == filters.project_id
    )
    for column, value in (
        (PunchItem.status, filters.status),
        (PunchItem.party_id, filters.party_id),
        (PunchItem.location_id, filters.location_id),
    ):
        if value is not None:
            query = query.where(column == value)
    if filters.overdue:
        today: date = await local_today(session, ctx.org_id)
        query = query.where(PunchItem.status != "closed", PunchItem.due_date < today)
    rank = case({"open": 0, "resolved": 1}, value=PunchItem.status, else_=2)
    query = query.order_by(rank, PunchItem.due_date.asc().nulls_last(), PunchItem.seq.desc())
    items = list(await session.scalars(query.offset(offset).limit(limit)))
    return await _rows(session, ctx, items)


async def get_item(
    session: AsyncSession, ctx: ServiceContext, item_id: uuid.UUID
) -> tuple[PunchRow, list[tuple[str, uuid.UUID]], list[tuple[PunchEvent, str | None]]]:
    """The item, its photos (stage, photo id; oldest first) and history (oldest first)."""
    item = await _item(session, ctx, item_id)
    (row,) = await _rows(session, ctx, [item])
    photos = [
        (stage, pid)
        for stage, pid in await session.execute(
            select(PunchPhoto.stage, PunchPhoto.photo_id)
            .where(PunchPhoto.punch_item_id == item.id)
            .order_by(PunchPhoto.created_at)
        )
    ]
    events: list[tuple[PunchEvent, str | None]] = [
        (e, name)
        for e, name in await session.execute(
            select(PunchEvent, User.display_name)
            .outerjoin(User, User.id == PunchEvent.actor_id)
            .where(PunchEvent.punch_item_id == item.id)
            .order_by(PunchEvent.created_at, PunchEvent.id)
        )
    ]
    return row, photos, events


async def photo_linked(session: AsyncSession, photo_id: uuid.UUID) -> bool:
    found = await session.scalar(
        select(PunchPhoto.id).where(PunchPhoto.photo_id == photo_id).limit(1)
    )
    return found is not None

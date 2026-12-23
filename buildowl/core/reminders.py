"""Reminders of what falls due (D-170): modules report it, people get one notice per kind.

A module lists `Provider(DUE, handler)` in its manifest; the handler returns `Due` items that end
within its own lead time or are already late. `run` (hourly, `buildowl remind`) sends each user
one notification per code and stage with the new items the user has the permission for. An item is
announced once per stage and date (`core_reminder`), so a changed date is announced again.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import notifications
from buildowl.core.context import ServiceContext
from buildowl.core.db import utcnow
from buildowl.core.models import Org, Project, ReminderSent, User
from buildowl.core.parameters import get_parameters
from buildowl.core.permissions import load_context
from buildowl.core.providers import gather

DUE = "core.due"  # provider name
FROM_HOUR = 8  # nobody is reminded at night (org time)
SHOWN = 5  # records named in one notice
SOON, LATE = "soon", "late"


@dataclass(frozen=True, slots=True)
class Due:
    """A record that ends on `on`. Texts: `reminder.<code>.soon` / `.late` with `{items}`."""

    code: str  # "<module>.<what>"
    entity_id: uuid.UUID
    label: str  # what the user calls the record: number, firm ...
    on: date
    permission: str  # who acts on it
    path: str  # the record in the web app
    list_path: str  # where several of them are seen
    project_id: uuid.UUID | None = None


async def lead_days(session: AsyncSession, org_id: uuid.UUID, key: str, default: int) -> int:
    """How many days ahead to remind (a manifest `Setting` of the module)."""
    raw = (await get_parameters(session, org_id, None, key)).get(key)
    return int(raw) if raw and raw.isdigit() else default


def stage(item: Due, today: date) -> str:
    return LATE if item.on < today else SOON


async def _new(session: AsyncSession, org_id: uuid.UUID, today: date) -> list[Due]:
    answers = await gather(session, ServiceContext(org_id=org_id), DUE, today=today)
    items: list[Due] = [item for answer in answers for item in answer]
    if not items:
        return []
    closed = set(await session.scalars(
        select(Project.id).where(Project.org_id == org_id, Project.is_active.is_(False))
    ))  # fmt: skip
    ids = {item.entity_id for item in items}
    sent = {
        (s.code, s.entity_id, s.stage, s.due)
        for s in await session.scalars(
            select(ReminderSent).where(
                ReminderSent.org_id == org_id, ReminderSent.entity_id.in_(ids)
            )
        )
    }
    return sorted(
        (i for i in items if i.project_id not in closed
         and (i.code, i.entity_id, stage(i, today), i.on) not in sent),
        key=lambda i: (i.code, i.on, i.label),
    )  # fmt: skip


def params(items: Sequence[Due], today: date) -> dict[str, object]:
    """Of one code and stage, earliest first."""
    first = items[0]
    names = ", ".join(f"{i.label} ({i.on:%d.%m.%Y})" for i in items[:SHOWN])
    return {
        "reminder": f"{first.code}.{stage(first, today)}",
        "items": names + (f" +{len(items) - SHOWN}" if len(items) > SHOWN else ""),
        "count": len(items),
        "path": first.path if len(items) == 1 else first.list_path,
    }


async def remind_org(session: AsyncSession, org_id: uuid.UUID, today: date) -> int:
    """Send what is new today; returns how many notices were made."""
    items = await _new(session, org_id, today)
    if not items:
        return 0
    users = await session.scalars(
        select(User).where(User.org_id == org_id, User.is_active).order_by(User.created_at)
    )
    count = 0
    told: set[Due] = set()
    for user in users.all():
        ctx = await load_context(session, user)
        groups: defaultdict[tuple[str, str], list[Due]] = defaultdict(list)
        for item in items:
            if ctx.can(item.permission, item.project_id):
                groups[item.code, stage(item, today)].append(item)
        for group in groups.values():
            made = await notifications.notify(
                session, org_id, [user.id], notifications.REMINDER, params=params(group, today)
            )
            count += len(made)
            told.update(group)
    # An item nobody may act on yet stays unannounced.
    session.add_all(
        ReminderSent(org_id=org_id, code=i.code, entity_id=i.entity_id,
                     stage=stage(i, today), due=i.on)
        for i in told
    )  # fmt: skip
    await session.flush()
    return count


async def run(session: AsyncSession, now: datetime | None = None, *, any_hour: bool = False) -> int:
    """Every organization, each in its own day; commits per organization."""
    count = 0
    orgs = (await session.execute(select(Org.id, Org.timezone))).all()
    for org_id, timezone in orgs:
        local = (now or utcnow()).astimezone(ZoneInfo(timezone))
        if local.hour < FROM_HOUR and not any_hour:
            continue
        # One run at a time per organization.
        await session.execute(select(Org.id).where(Org.id == org_id).with_for_update())
        count += await remind_org(session, org_id, local.date())
        await session.commit()
    return count

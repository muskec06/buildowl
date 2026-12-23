"""Notifications (PROJECT.md section 4): events -> recipients -> channels.

The in-app channel is the `core_notification` row; other channels (e-mail, push) implement
`NotificationChannel` and are added with `register_channel`. Texts are i18n keys
(`notification.<kind>`) with `params`; users can switch a kind off per channel.

Core handlers:
- document submitted / next step open -> users who may decide the current step
- document approved / returned -> its preparer (creator and submitter), not the actor
"""

from __future__ import annotations

import base64
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import approvals
from buildowl.core.context import ServiceContext
from buildowl.core.db import utcnow
from buildowl.core.events import Event, bus
from buildowl.core.models import Document, Notification, NotificationPreference, User
from buildowl.core.registry import registry

__all__ = [
    "IN_APP",
    "KINDS",
    "NotificationChannel",
    "Page",
    "list_for_user",
    "mark_read",
    "message_key",
    "notify",
    "preferences",
    "register_channel",
    "set_preference",
    "unread_count",
]

IN_APP = "in_app"
APPROVAL_PENDING = "approval.pending"
DOCUMENT_APPROVED = "document.approved"
DOCUMENT_RETURNED = "document.returned"
APPROVAL_DELEGATED = "approval.delegated"  # chosen as a deputy (core.delegations)
OPS_ALERT = "ops.alert"  # server checks failed (core.ops)
REMINDER = "reminder"  # due dates (core.reminders); the text is chosen by params["reminder"]
KINDS = (
    APPROVAL_PENDING,
    APPROVAL_DELEGATED,
    DOCUMENT_APPROVED,
    DOCUMENT_RETURNED,
    REMINDER,
    OPS_ALERT,
)
MAX_PAGE = 100


def message_key(note: Notification) -> str:
    """i18n key of the text."""
    if note.kind == REMINDER:
        what = note.params.get("reminder")
        return f"reminder.{what}" if what else "notification.reminder"
    return f"notification.{note.kind}"


class NotificationChannel(Protocol):
    """A delivery channel besides in-app (e-mail, push). Must not raise for one bad address."""

    name: str

    async def deliver(
        self, session: AsyncSession, user: User, notification: Notification
    ) -> None: ...


_channels: dict[str, NotificationChannel] = {}


def register_channel(channel: NotificationChannel) -> None:
    _channels[channel.name] = channel


def unregister_channel(name: str) -> None:
    _channels.pop(name, None)


def channel(name: str) -> NotificationChannel | None:
    return _channels.get(name)


def channel_names() -> tuple[str, ...]:
    return (IN_APP, *_channels)


# --- sending ---------------------------------------------------------------------------


async def notify(
    session: AsyncSession,
    org_id: uuid.UUID,
    user_ids: Iterable[uuid.UUID],
    kind: str,
    *,
    document: Document | None = None,
    params: dict[str, Any] | None = None,
) -> list[Notification]:
    """Create in-app notifications and hand them to the other channels, honouring opt-outs."""
    if kind not in KINDS:
        raise ValueError(f"unknown notification kind {kind!r}")
    recipients = list(dict.fromkeys(user_ids))
    if not recipients:
        return []
    off: set[tuple[uuid.UUID, str]] = {
        (uid, channel)
        for uid, channel in await session.execute(
            select(NotificationPreference.user_id, NotificationPreference.channel).where(
                NotificationPreference.user_id.in_(recipients),
                NotificationPreference.kind == kind,
                NotificationPreference.enabled.is_(False),
            )
        )
    }
    users = {
        u.id: u
        for u in await session.scalars(
            select(User).where(User.id.in_(recipients), User.org_id == org_id, User.is_active)
        )
    }
    created: list[Notification] = []
    for uid in recipients:
        if uid not in users:
            continue
        note = Notification(
            org_id=org_id, user_id=uid, kind=kind, params=dict(params or {}),
            document_id=document.id if document else None,
            project_id=document.project_id if document else None,
        )  # fmt: skip
        if (uid, IN_APP) not in off:
            session.add(note)
            created.append(note)
        for name, channel in _channels.items():
            if (uid, name) not in off:
                await channel.deliver(session, users[uid], note)
    await session.flush()
    return created


def _doc_params(doc: Document, event: Event) -> dict[str, Any]:
    return {
        "number": doc.number or "",
        "doc_type": doc.doc_type,
        "doc_label_key": _label_keys().get(doc.doc_type, doc.doc_type),
        "entity_id": str(doc.entity_id),
        "note": str(event.payload.get("note", "")),
    }


def _label_keys() -> dict[str, str]:
    return {t.code: t.label_key for t in registry.document_types()}


async def _document(event: Event, session: AsyncSession) -> Document | None:
    """The document of a document event (other events with the same suffix are ignored)."""
    raw = event.payload.get("document_id")
    if not raw or event.payload.get("doc_type") not in _label_keys():
        return None
    return await session.get(Document, uuid.UUID(str(raw)))


async def _on_pending(event: Event, session: AsyncSession) -> None:
    doc = await _document(event, session)
    if doc is None:
        return
    users = await approvals.eligible_users(session, doc)
    await notify(session, doc.org_id, users, APPROVAL_PENDING, document=doc,
                 params=_doc_params(doc, event))  # fmt: skip


async def _notify_preparer(event: Event, session: AsyncSession, kind: str) -> None:
    doc = await _document(event, session)
    if doc is None:
        return
    users = [u for u in (doc.submitted_by, doc.created_by) if u and u != event.actor_id]
    await notify(session, doc.org_id, users, kind, document=doc, params=_doc_params(doc, event))


async def _on_approved(event: Event, session: AsyncSession) -> None:
    await _notify_preparer(event, session, DOCUMENT_APPROVED)


async def _on_returned(event: Event, session: AsyncSession) -> None:
    await _notify_preparer(event, session, DOCUMENT_RETURNED)


def install() -> None:
    bus.subscribe("*.submitted", _on_pending)
    bus.subscribe(approvals.STEP_READY, _on_pending)
    bus.subscribe("*.approved", _on_approved)
    bus.subscribe("*.returned", _on_returned)


# --- reading ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Page:
    items: list[Notification]
    next_cursor: str | None
    unread: int


def _encode(n: Notification) -> str:
    raw = f"{n.updated_at.isoformat()}|{n.id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        at, id_ = raw.split("|")
        return datetime.fromisoformat(at), uuid.UUID(id_)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("invalid cursor") from exc


def _mine(ctx: ServiceContext) -> Any:
    return (Notification.org_id == ctx.org_id) & (Notification.user_id == ctx.user_id)


async def unread_count(session: AsyncSession, ctx: ServiceContext) -> int:
    if ctx.user_id is None:
        return 0
    query = select(func.count()).where(_mine(ctx), Notification.read_at.is_(None))
    return int(await session.scalar(query) or 0)


async def list_for_user(
    session: AsyncSession,
    ctx: ServiceContext,
    *,
    limit: int = 50,
    cursor: str | None = None,
    updated_after: datetime | None = None,
    unread_only: bool = False,
) -> Page:
    """Newest change first. `cursor` continues a page; `updated_after` returns only rows
    created or changed (e.g. read) after that time, for polling."""
    if ctx.user_id is None:
        return Page([], None, 0)
    limit = max(1, min(limit, MAX_PAGE))
    query = select(Notification).where(_mine(ctx))
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    if updated_after is not None:
        query = query.where(Notification.updated_at > updated_after)
    if cursor:
        at, id_ = _decode(cursor)
        query = query.where(
            (Notification.updated_at < at)
            | ((Notification.updated_at == at) & (Notification.id < id_))
        )
    query = query.order_by(Notification.updated_at.desc(), Notification.id.desc()).limit(limit + 1)
    rows = list(await session.scalars(query))
    more = len(rows) > limit
    items = rows[:limit]
    next_cursor = _encode(items[-1]) if more and items else None
    return Page(items, next_cursor, await unread_count(session, ctx))


async def mark_read(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID] | None = None
) -> int:
    """Mark the given (or, with None, all) unread notifications of the user as read."""
    if ctx.user_id is None:
        return 0
    query = select(Notification).where(_mine(ctx), Notification.read_at.is_(None))
    if ids is not None:
        query = query.where(Notification.id.in_(list(ids)))
    rows = list(await session.scalars(query))
    now = utcnow()
    with ctx.acting():
        for n in rows:
            n.read_at = now
        await session.flush()
    return len(rows)


async def preferences(session: AsyncSession, ctx: ServiceContext) -> dict[str, dict[str, bool]]:
    """{kind: {channel: enabled}} for every kind and channel (defaults to enabled)."""
    result = {k: dict.fromkeys(channel_names(), True) for k in KINDS}
    if ctx.user_id is None:
        return result
    rows = await session.scalars(
        select(NotificationPreference).where(
            NotificationPreference.org_id == ctx.org_id,
            NotificationPreference.user_id == ctx.user_id,
        )
    )
    for p in rows:
        if p.kind in result and p.channel in result[p.kind]:
            result[p.kind][p.channel] = p.enabled
    return result


async def set_preference(
    session: AsyncSession, ctx: ServiceContext, kind: str, channel: str, enabled: bool
) -> None:
    if ctx.user_id is None:
        raise ValueError("preferences need a user")
    if kind not in KINDS or channel not in channel_names():
        raise ValueError("unknown kind or channel")
    pref = await session.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == ctx.user_id,
            NotificationPreference.kind == kind,
            NotificationPreference.channel == channel,
        )
    )
    with ctx.acting():
        if pref is None:
            session.add(
                NotificationPreference(
                    org_id=ctx.org_id,
                    user_id=ctx.user_id,
                    kind=kind,
                    channel=channel,
                    enabled=enabled,
                )
            )
        else:
            pref.enabled = enabled
        await session.flush()


install()

"""Push notification channel for the mobile app (D-140).

Phones register a token (`register_device`); `PushChannel.deliver` queues one message per
device of the recipient on the session, and the messages go out after the transaction commits
(rolled back work sends nothing), on a worker thread, through a `PushSender`. The text is short
and carries no amounts or free-text notes (lock screens are public); a tap opens `path`.

Senders: `fake` (records, for tests and the e2e run); real FCM / APNs senders plug in behind
the same interface once the accounts exist (`BUILDOWL_PUSH_PROVIDER`). Tokens a sender reports
as invalid are deleted the next time the channel runs (`prune`).
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from buildowl.core import config, notifications
from buildowl.core.audit import acting_as, delete_rows
from buildowl.core.context import ServiceContext
from buildowl.core.db import utcnow
from buildowl.core.i18n import translate
from buildowl.core.models import Notification, PushDevice, User

__all__ = [
    "PLATFORMS",
    "PUSH",
    "FakePushSender",
    "PushChannel",
    "PushMessage",
    "PushSender",
    "install",
    "prune",
    "register_device",
    "remove_device",
    "wait",
]

PUSH = "push"
PLATFORMS = ("android", "ios")
OUTBOX = "buildowl.push.outbox"
# Where a tap leads (web routes); kinds not listed open the start page.
PATHS = {
    notifications.APPROVAL_PENDING: "/approvals",
    notifications.DOCUMENT_APPROVED: "/approvals",
    notifications.DOCUMENT_RETURNED: "/approvals",
    notifications.OPS_ALERT: "/system",
}
log = logging.getLogger("buildowl.push")


@dataclass(frozen=True, slots=True)
class PushMessage:
    token: str
    platform: str
    title: str
    body: str
    data: dict[str, str]  # path, notification_id


class PushSender(Protocol):
    """Delivers messages; returns the tokens the service says are no longer valid. Must not
    raise (a failed push is logged and dropped: in-app stays the record)."""

    name: str

    def send(self, messages: Sequence[PushMessage]) -> list[str]: ...


@dataclass
class FakePushSender:
    """Records what would be sent; tokens starting with "invalid-" are reported invalid."""

    name: str = "fake"
    sent: list[PushMessage] = field(default_factory=list[PushMessage])

    def send(self, messages: Sequence[PushMessage]) -> list[str]:
        self.sent.extend(messages)
        return [m.token for m in messages if m.token.startswith("invalid-")]


# --- devices ---------------------------------------------------------------------------


async def register_device(
    session: AsyncSession, ctx: ServiceContext, platform: str, token: str
) -> PushDevice:
    """Register (or move to this user) a device token; refreshes `last_seen_at`."""
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform {platform!r}")
    if ctx.user_id is None:
        raise ValueError("a user is required")
    _invalid.discard(token)
    device = await session.scalar(select(PushDevice).where(PushDevice.token == token))
    with ctx.acting():
        if device is None:
            device = PushDevice(
                org_id=ctx.org_id, user_id=ctx.user_id, platform=platform, token=token
            )
            session.add(device)
        else:
            device.org_id, device.user_id, device.platform = ctx.org_id, ctx.user_id, platform
            device.last_seen_at = utcnow()
        await session.flush()
    return device


async def remove_device(session: AsyncSession, ctx: ServiceContext, token: str) -> bool:
    """Forget a token of this user (logout, push switched off on the phone)."""
    query = select(PushDevice).where(PushDevice.token == token, PushDevice.user_id == ctx.user_id)
    with ctx.acting():
        return bool(await delete_rows(session, query))


_invalid: set[str] = set()
_invalid_lock = threading.Lock()


async def prune(session: AsyncSession) -> int:
    """Delete devices whose tokens a sender reported invalid. A token is forgotten only once its
    row is gone, so a rolled back transaction does not lose it."""
    with _invalid_lock:
        tokens = set(_invalid)
    if not tokens:
        return 0
    query = select(PushDevice).where(PushDevice.token.in_(tokens))
    present = {d.token for d in await session.scalars(query)}
    with _invalid_lock:
        _invalid.difference_update(tokens - present)
    with acting_as(None):  # the server's own clean-up, not the user whose action notifies
        return await delete_rows(session, query)


# --- channel ---------------------------------------------------------------------------


def compose(device: PushDevice, user: User, note: Notification) -> PushMessage:
    params = {k: v for k, v in note.params.items() if k != "note"}  # no free text
    return PushMessage(
        token=device.token, platform=device.platform, title="BuildOwl",
        body=translate(f"push.{note.kind}", user.locale, **params),
        data={
            "path": str(note.params.get("path") or PATHS.get(note.kind, "/")),
            "notification_id": str(note.id or ""),
        },
    )  # fmt: skip


class PushChannel:
    name = PUSH

    def __init__(self, sender: PushSender) -> None:
        self.sender = sender

    async def deliver(self, session: AsyncSession, user: User, notification: Notification) -> None:
        await prune(session)
        if not getattr(notification, "id", None):  # set at flush; the push needs it now
            notification.id = uuid.uuid4()
        devices = (await session.scalars(
            select(PushDevice).where(PushDevice.user_id == user.id).order_by(PushDevice.created_at)
        )).all()  # fmt: skip
        if not devices:
            return
        sync = session.sync_session
        tx = sync.get_nested_transaction() or sync.get_transaction()
        outbox: list[tuple[Any, PushMessage]] = session.info.setdefault(OUTBOX, [])
        outbox += [(tx, compose(d, user, notification)) for d in devices]


_threads: list[threading.Thread] = []
_lock = threading.Lock()


def _send(sender: PushSender, messages: list[PushMessage]) -> None:
    try:
        invalid = sender.send(messages)
    except Exception:  # a sender must not raise; keep the request path safe anyway
        log.exception("push sender %s failed", sender.name)
        return
    if invalid:
        with _invalid_lock:
            _invalid.update(invalid)


def _flush_outbox(session: Session) -> None:
    queued: list[tuple[Any, PushMessage]] | None = session.info.pop(OUTBOX, None)
    messages = [msg for _, msg in queued or ()]
    channel = notifications.channel(PUSH)
    if not messages or not isinstance(channel, PushChannel):
        return
    worker = threading.Thread(target=_send, args=(channel.sender, messages), name="push")
    with _lock:
        _threads[:] = [t for t in _threads if t.is_alive()]
        _threads.append(worker)
    worker.start()


def _within(tx: Any, ancestor: Any) -> bool:
    while tx is not None:
        if tx is ancestor:
            return True
        tx = tx.parent
    return False


def _drop_outbox(session: Session, previous: Any) -> None:
    queued: list[tuple[Any, PushMessage]] | None = session.info.get(OUTBOX)
    if queued:
        queued[:] = [(tx, msg) for tx, msg in queued if not _within(tx, previous)]


def wait(timeout: float = 30) -> None:
    """Block until queued pushes went out (tests, CLI)."""
    with _lock:
        pending = list(_threads)
    for t in pending:
        t.join(timeout)


def sender_from_env() -> PushSender | None:
    kind = config.push_provider()
    if kind == "fake":
        return FakePushSender()
    if kind:
        raise ValueError(f"BUILDOWL_PUSH_PROVIDER {kind!r} is not available yet (fake)")
    return None


def install(sender: PushSender | None = None) -> bool:
    """Register the channel when a sender is configured; True if push is on."""
    sender = sender or sender_from_env()
    if sender is None:
        notifications.unregister_channel(PUSH)
        return False
    notifications.register_channel(PushChannel(sender))
    if not event.contains(Session, "after_commit", _flush_outbox):
        event.listen(Session, "after_commit", _flush_outbox)
        event.listen(Session, "after_soft_rollback", _drop_outbox)
    return True

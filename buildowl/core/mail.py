"""E-mail notification channel over SMTP (D-130).

On only when `BUILDOWL_SMTP_HOST` and `BUILDOWL_SMTP_FROM` are set (`config.smtp_settings`).
`deliver` only queues a message on the session; messages go out after the transaction
commits (a rolled back notification sends nothing), on a worker thread so a slow mail server
never holds a request. A failed delivery is logged and dropped: in-app stays the record.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
import threading
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from buildowl.core import config, notifications
from buildowl.core.i18n import translate
from buildowl.core.models import Notification, User

__all__ = ["EMAIL", "EmailChannel", "SmtpSettings", "compose", "install", "send", "wait"]

EMAIL = "email"
OUTBOX = "buildowl.mail.outbox"
TLS_MODES = ("starttls", "ssl", "none")
TIMEOUT_SECONDS = 20
log = logging.getLogger("buildowl.mail")


@dataclass(frozen=True, slots=True)
class SmtpSettings:
    host: str
    port: int
    sender: str
    user: str = ""
    password: str = ""
    tls: str = "starttls"

    def __repr__(self) -> str:  # never print the password
        return f"SmtpSettings(host={self.host!r}, port={self.port}, tls={self.tls!r})"

    @classmethod
    def from_env(cls) -> SmtpSettings | None:
        raw = config.smtp_settings()
        if raw is None:
            return None
        if raw["tls"] not in TLS_MODES:
            raise ValueError(f"BUILDOWL_SMTP_TLS must be one of {', '.join(TLS_MODES)}")
        return cls(
            host=raw["host"], port=int(raw["port"]), sender=raw["from"], user=raw["user"],
            password=raw["password"], tls=raw["tls"],
        )  # fmt: skip


def message(settings: SmtpSettings, user: User, subject: str, lines: list[str]) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"BuildOwl: {subject}"[:250]
    msg["From"] = formataddr(("BuildOwl", settings.sender))
    msg["To"] = formataddr((user.display_name, user.email))
    msg["Message-ID"] = make_msgid(domain=settings.sender.rpartition("@")[2] or None)
    msg.set_content("\n".join(lines))
    return msg


def compose(settings: SmtpSettings, user: User, note: Notification) -> EmailMessage:
    """Subject is the in-app text; the body adds the app address and the opt-out hint."""
    locale = user.locale
    text = translate(notifications.message_key(note), locale, **note.params)
    lines = [text, ""]
    url = config.public_url()
    if url:
        lines += [translate("mail.open", locale, url=url), ""]
    lines.append(translate("mail.footer", locale))
    return message(settings, user, text, lines)


def enqueue(session: AsyncSession, msg: EmailMessage) -> None:
    """Send `msg` once the current transaction commits."""
    sync = session.sync_session
    tx = sync.get_nested_transaction() or sync.get_transaction()
    outbox: list[tuple[Any, EmailMessage]] = session.info.setdefault(OUTBOX, [])
    outbox.append((tx, msg))


def active_settings() -> SmtpSettings | None:
    """The settings of the installed channel; None while mail is off."""
    channel = notifications.channel(EMAIL)
    return channel.settings if isinstance(channel, EmailChannel) else None


def send(settings: SmtpSettings, messages: list[EmailMessage]) -> int:
    """Send over one connection; returns how many were accepted. Never raises."""
    sent = 0
    try:
        context = ssl.create_default_context()
        smtp: smtplib.SMTP
        if settings.tls == "ssl":
            smtp = smtplib.SMTP_SSL(
                settings.host, settings.port, timeout=TIMEOUT_SECONDS, context=context
            )
        else:
            smtp = smtplib.SMTP(settings.host, settings.port, timeout=TIMEOUT_SECONDS)
        with smtp:
            if settings.tls == "starttls":
                smtp.starttls(context=context)
            if settings.user:
                smtp.login(settings.user, settings.password)
            for msg in messages:
                try:
                    smtp.send_message(msg)
                    sent += 1
                except smtplib.SMTPException as exc:  # one bad address: keep going
                    log.warning("mail to %s refused: %s", msg["To"], exc)
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("mail server %s:%s unusable: %s", settings.host, settings.port, exc)
    return sent


class EmailChannel:
    name = EMAIL

    def __init__(self, settings: SmtpSettings) -> None:
        self.settings = settings

    async def deliver(self, session: AsyncSession, user: User, notification: Notification) -> None:
        if not user.email:
            return
        enqueue(session, compose(self.settings, user, notification))


_threads: list[threading.Thread] = []
_lock = threading.Lock()


def _flush_outbox(session: Session) -> None:
    queued: list[tuple[Any, EmailMessage]] | None = session.info.pop(OUTBOX, None)
    messages = [msg for _, msg in queued or ()]
    settings = active_settings()
    if not messages or settings is None:
        return
    # Not a daemon: a CLI run (ops-check --alert) finishes its mail before exiting.
    worker = threading.Thread(target=send, args=(settings, messages), name="mail")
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
    """A rolled back transaction or savepoint takes the mail queued inside it along."""
    queued: list[tuple[Any, EmailMessage]] | None = session.info.get(OUTBOX)
    if queued:
        queued[:] = [(tx, msg) for tx, msg in queued if not _within(tx, previous)]


def wait(timeout: float = 30) -> None:
    """Block until queued mail went out (tests, CLI)."""
    with _lock:
        pending = list(_threads)
    for t in pending:
        t.join(timeout)


def install(settings: SmtpSettings | None = None) -> bool:
    """Register the channel when SMTP is configured; True if mail is on."""
    settings = settings or SmtpSettings.from_env()
    if settings is None:
        notifications.unregister_channel(EMAIL)
        return False
    notifications.register_channel(EmailChannel(settings))
    if not event.contains(Session, "after_commit", _flush_outbox):
        event.listen(Session, "after_commit", _flush_outbox)
        event.listen(Session, "after_soft_rollback", _drop_outbox)
    return True

"""Automatic audit trail: every insert/update/delete of a mapped record is written to
core_audit_log in the same transaction. The acting user comes from a context variable."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy import Select, event, insert, inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, UOWTransaction

from buildowl.core.db import Base
from buildowl.core.models import AuditLog

_actor: ContextVar[uuid.UUID | None] = ContextVar("buildowl_audit_actor", default=None)


@contextmanager
def acting_as(user_id: uuid.UUID | None) -> Generator[None]:
    token = _actor.set(user_id)
    try:
        yield
    finally:
        _actor.reset(token)


def _json(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, Decimal | uuid.UUID):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Enum):
        return _json(value.value)
    if isinstance(value, list | tuple):
        return [_json(v) for v in value]  # pyright: ignore[reportUnknownVariableType]
    return str(value)


REDACTED = "***"


def _is_secret(obj: Base, key: str) -> bool:
    return bool(inspect(obj).mapper.columns[key].info.get("secret"))


def _value(obj: Base, key: str, value: Any) -> Any:
    if value is not None and _is_secret(obj, key):
        return REDACTED
    return _json(value)


def _columns(obj: Base) -> list[str]:
    return [attr.key for attr in inspect(obj).mapper.column_attrs]


def _snapshot(obj: Base) -> dict[str, Any]:
    return {key: _value(obj, key, getattr(obj, key)) for key in _columns(obj)}


def _diff(obj: Base) -> dict[str, Any]:
    state = inspect(obj)
    changes: dict[str, Any] = {}
    for key in _columns(obj):
        if key == "updated_at":
            continue
        hist = state.attrs[key].history
        if hist.has_changes():
            old = hist.deleted[0] if hist.deleted else None
            new = hist.added[0] if hist.added else None
            changes[key] = [_value(obj, key, old), _value(obj, key, new)]
    return changes


def _entity_id(obj: Base) -> str:
    pk = inspect(obj).identity or inspect(obj).mapper.primary_key_from_instance(obj)
    return ":".join(str(v) for v in pk)


def _row(obj: Base, action: str, changes: dict[str, Any]) -> dict[str, Any]:
    table = str(type(obj).__tablename__)
    org_id = getattr(obj, "org_id", None)
    if org_id is None and table == "core_org":
        org_id = obj.__dict__.get("id")
    return {
        "org_id": org_id,
        "project_id": getattr(obj, "project_id", None),
        "user_id": _actor.get(),
        "action": action,
        "entity": table,
        "entity_id": _entity_id(obj),
        "changes": changes,
    }


def _after_flush(session: Session, _ctx: UOWTransaction) -> None:
    rows: list[dict[str, Any]] = []
    for obj in session.new:
        if isinstance(obj, Base) and not isinstance(obj, AuditLog):
            rows.append(_row(obj, "insert", _snapshot(obj)))
    for obj in session.dirty:
        if isinstance(obj, Base) and not isinstance(obj, AuditLog) and session.is_modified(obj):
            changes = _diff(obj)
            if changes:
                rows.append(_row(obj, "update", changes))
    for obj in session.deleted:
        if isinstance(obj, Base) and not isinstance(obj, AuditLog):
            rows.append(_row(obj, "delete", _snapshot(obj)))
    if rows:
        session.connection().execute(insert(AuditLog), rows)


async def delete_rows(session: AsyncSession, query: Select[Any]) -> int:
    """Delete the selected records one by one: a bulk DELETE bypasses the audit listener.
    Flushes, so rows with the same unique key can be inserted next."""
    rows = (await session.scalars(query)).all()
    for row in rows:
        await session.delete(row)
    await session.flush()
    return len(rows)


def record_event(
    session: Session | AsyncSession,
    *,
    action: str,
    entity: str,
    entity_id: str,
    org_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    changes: dict[str, Any] | None = None,
) -> None:
    """Explicit audit row for events that are not row writes (login, logout, failed login)."""
    session.add(
        AuditLog(
            org_id=org_id,
            user_id=user_id if user_id is not None else _actor.get(),
            action=action,
            entity=entity,
            entity_id=entity_id,
            changes={k: _json(v) for k, v in (changes or {}).items()},
        )
    )


def install() -> None:
    """Register the audit listener once (idempotent)."""
    if not event.contains(Session, "after_flush", _after_flush):
        event.listen(Session, "after_flush", _after_flush)


install()

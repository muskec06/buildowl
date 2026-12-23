"""Reading the audit trail (web: /admin/audit): who changed what and when, newest first.

Values are shown as people know them: a reference to another record by that record's name.
Secret columns were never written (core/audit.py) and are hidden here again. Everything in the
organization is in the log, amounts too, so it takes both permissions."""

from __future__ import annotations

import base64
import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from itertools import chain
from typing import Any, Literal, cast
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Numeric,
    Table,
    Uuid,
    and_,
    any_,
    literal,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import REDACTED
from buildowl.core.context import Conflict, ServiceContext, require
from buildowl.core.db import Base
from buildowl.core.i18n import translate
from buildowl.core.list_export import Spec, list_xlsx
from buildowl.core.models import AuditLog, Document, Org, Project, User
from buildowl.core.permissions import AMOUNTS_READ, AUDIT_READ
from buildowl.core.registry import Registry, registry
from buildowl.core.xlsx import MAX_ROWS, Row

# The system's own housekeeping: only shown when asked for by record type.
QUIET = (
    "core_idempotency", "core_notification", "core_push_device", "core_reminder",
    "core_request_error", "core_saved_view",
)  # fmt: skip
UNLOGGED = ("core_audit_log",)
NAMES = ("name", "display_name", "number", "title", "code")  # how a record is called
PLAIN = ("id", "org_id", "created_at", "updated_at")  # says nothing the row does not already
LONG = 200
IDS = ARRAY(Uuid())


class InvalidCursor(Conflict):
    code = "invalid_cursor"


class AuditFilter(BaseModel):
    user_id: uuid.UUID | None = None
    entity: str | None = None
    entity_id: str | None = None
    date_from: date | None = None
    date_to: date | None = None  # included
    lang: Literal["tr", "en"] = "tr"


@dataclass(frozen=True, slots=True)
class Change:
    field: str
    old: str | None
    new: str | None


@dataclass(frozen=True, slots=True)
class Entry:
    id: int
    at: datetime
    user: str | None
    project: str | None
    action: str
    entity: str
    entity_id: str
    subject: str | None  # number or name of the record
    path: str | None  # web address, for documents
    changes: list[Change]


def entities() -> list[str]:
    return sorted(t for t in Base.metadata.tables if t not in UNLOGGED)


def encode_cursor(at: datetime, id_: int) -> str:
    return base64.urlsafe_b64encode(f"{at.isoformat()}|{id_}".encode()).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        at, _, id_ = raw.partition("|")
        start = datetime.fromisoformat(at), int(id_)
    except ValueError as exc:
        raise InvalidCursor(cursor) from exc
    if start[0].tzinfo is None or not 0 <= start[1] < 2**63:
        raise InvalidCursor(cursor)
    return start


def _table(entity: str) -> Table | None:
    return Base.metadata.tables.get(entity)


def _name_column(table: Table | None) -> Column[Any] | None:
    if table is None or "id" not in table.c:
        return None
    named = (table.c[n] for n in NAMES if n in table.c)
    numbered = (c for c in table.c if c.name.endswith("_no"))
    return next(chain(named, numbered), None)


def _target(entity: str, field: str) -> str | None:
    """Table a column points to. People are stored without a foreign key in places."""
    table = _table(entity)
    if table is None or field not in table.c:
        return None
    keys = table.c[field].foreign_keys
    if keys:
        return next(iter(keys)).column.table.name
    if isinstance(table.c[field].type, Uuid) and field.endswith(("_by", "user_id", "behalf_of")):
        return "core_user"
    return None


def _ids(values: Iterable[Any]) -> set[uuid.UUID]:
    out: set[uuid.UUID] = set()
    for value in values:
        try:
            out.add(uuid.UUID(str(value)))
        except ValueError:
            continue
    return out


def _pairs(row: AuditLog) -> list[tuple[str, Any, Any]]:
    """(field, old, new) of an entry: creations have no old values, deletions no new ones."""
    out: list[tuple[str, Any, Any]] = []
    for field, value in row.changes.items():
        if row.action == "update" and isinstance(value, list):
            pair = cast("list[Any]", value)
            if len(pair) == 2:
                out.append((field, pair[0], pair[1]))
                continue
        if field in PLAIN or value is None or value == []:
            continue
        kept = cast("Any", value)
        out.append((field, kept, None) if row.action == "delete" else (field, None, kept))
    return out


async def _names(
    session: AsyncSession, org_id: uuid.UUID, wanted: Mapping[str, set[uuid.UUID]]
) -> dict[tuple[str, str], str]:
    """(table, id) -> what the record is called, one query per table."""
    found: dict[tuple[str, str], str] = {}
    for entity, ids in wanted.items():
        table = _table(entity)
        column = _name_column(table)
        if table is None or column is None or not ids:
            continue
        query = select(table.c.id, column).where(table.c.id == any_(literal(list(ids), IDS)))
        if "org_id" in table.c:
            query = query.where(table.c.org_id == org_id)
        for id_, name in (await session.execute(query)).all():
            if name:
                found[entity, str(id_)] = str(name)
    return found


async def _documents(
    session: AsyncSession, org_id: uuid.UUID, rows: Sequence[AuditLog], reg: Registry
) -> dict[str, tuple[str | None, str]]:
    """Id of a document, or of what it is about -> (number, web address)."""
    ids = list(_ids(r.entity_id for r in rows))
    if not ids:
        return {}
    wanted = literal(ids, IDS)
    query = select(Document.id, Document.entity_id, Document.doc_type, Document.number).where(
        Document.org_id == org_id,
        or_(Document.id == any_(wanted), Document.entity_id == any_(wanted)),
    )
    paths = {t.code: t.web_path for m in reg.modules.values() for t in m.document_types}
    out: dict[str, tuple[str | None, str]] = {}
    for id_, entity_id, doc_type, number in (await session.execute(query)).all():
        path = paths.get(doc_type, "").replace("{entity_id}", str(entity_id))
        out[str(id_)] = out[str(entity_id)] = (number, path)
    return out


def _readable(table: Table | None, field: str, value: str, zone: ZoneInfo, lang: str) -> str:
    """Times, dates and numbers as people write them; the log keeps them as JSON text."""
    if field == "status":
        label = translate(f"status.{value}", lang)
        return value if label == f"status.{value}" else label
    kind = table.c[field].type if table is not None and field in table.c else None
    try:
        if isinstance(kind, DateTime):
            return datetime.fromisoformat(value).astimezone(zone).strftime("%d.%m.%Y %H:%M")
        if isinstance(kind, Date):
            return date.fromisoformat(value).strftime("%d.%m.%Y")
        if isinstance(kind, Numeric):
            number = f"{Decimal(value):,f}"
            return number.translate(str.maketrans(",.", ".,")) if lang == "tr" else number
    except (ValueError, InvalidOperation):  # written before the column had this type
        pass
    return value


async def entries(
    session: AsyncSession, ctx: ServiceContext, filters: AuditFilter,
    *, after: str | None = None, limit: int = 50, reg: Registry = registry,
) -> list[Entry]:  # fmt: skip
    require(ctx, AUDIT_READ)
    require(ctx, AMOUNTS_READ)
    org = await session.get_one(Org, ctx.org_id)
    zone = ZoneInfo(org.timezone)
    query = select(AuditLog).where(AuditLog.org_id == ctx.org_id)
    if filters.user_id:
        query = query.where(AuditLog.user_id == filters.user_id)
    if filters.entity:
        query = query.where(AuditLog.entity == filters.entity)
    else:
        query = query.where(AuditLog.entity.not_in(QUIET))
    if filters.entity_id:
        query = query.where(AuditLog.entity_id == filters.entity_id)
    if filters.date_from:
        query = query.where(AuditLog.at >= datetime.combine(filters.date_from, time(), zone))
    if filters.date_to and filters.date_to < date.max:
        end = datetime.combine(filters.date_to + timedelta(days=1), time(), zone)
        query = query.where(AuditLog.at < end)
    if after is not None:
        at, id_ = _decode_cursor(after)
        query = query.where(
            or_(AuditLog.at < at, and_(AuditLog.at == at, AuditLog.id < id_)), AuditLog.at <= at
        )
    rows = list(
        await session.scalars(query.order_by(AuditLog.at.desc(), AuditLog.id.desc()).limit(limit))
    )

    wanted: defaultdict[str, set[uuid.UUID]] = defaultdict(set)
    for row in rows:
        wanted[row.entity] |= _ids([row.entity_id])
        wanted[User.__tablename__] |= _ids([row.user_id])
        wanted[Project.__tablename__] |= _ids([row.project_id])
        for field, old, new in _pairs(row):
            if target := _target(row.entity, field):
                wanted[target] |= _ids([old, new])
    names = await _names(session, ctx.org_id, wanted)
    documents = await _documents(session, ctx.org_id, rows, reg)
    lang = filters.lang

    def shown(entity: str, field: str, value: Any) -> str | None:
        if value is None:
            return None
        table = _table(entity)
        if table is not None and field in table.c and table.c[field].info.get("secret"):
            return REDACTED
        if isinstance(value, bool):
            return translate(f"audit.{'yes' if value else 'no'}", lang)
        if target := _target(entity, field):
            return names.get((target, str(value)), str(value))
        return _readable(table, field, str(value), zone, lang)[:LONG]

    out: list[Entry] = []
    for row in rows:
        number, path = documents.get(row.entity_id, (None, ""))
        kept = {f: new if old is None else old for f, old, new in _pairs(row) if f in NAMES}
        subject = number or names.get((row.entity, row.entity_id))
        if subject is None and row.action in ("insert", "delete"):  # the record is gone
            subject = next((str(kept[n]) for n in NAMES if kept.get(n)), None)
        out.append(Entry(
            id=row.id, at=row.at,
            user=names.get((User.__tablename__, str(row.user_id))),
            project=names.get((Project.__tablename__, str(row.project_id))),
            action=row.action, entity=row.entity, entity_id=row.entity_id,
            subject=subject, path=path or None,
            changes=[Change(f, shown(row.entity, f, old), shown(row.entity, f, new))
                     for f, old, new in _pairs(row)],
        ))  # fmt: skip
    return out


COLUMNS: Spec = {
    "at": ("audit.at", "text"),
    "user": ("audit.user", "text"),
    "action": ("audit.action", "text"),
    "entity": ("audit.entity", "text"),
    "subject": ("audit.subject", "text"),
    "project": ("audit.project", "text"),
    "changes": ("audit.changes", "text"),
}


def _sentence(change: Change, lang: str) -> str:
    key = f"audit.field.{change.field}"
    label = translate(key, lang)
    name = change.field if label == key else label
    if change.old is None or change.new is None:
        return f"{name}: {change.new if change.old is None else change.old}"
    return f"{name}: {change.old} → {change.new}"


async def audit_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: AuditFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    """The newest `MAX_ROWS` entries of the filter: a log is always longer (the screen says so)."""
    found = await entries(session, ctx, filters, limit=MAX_ROWS)
    org = await session.get_one(Org, ctx.org_id)
    zone, lang = ZoneInfo(org.timezone), filters.lang
    rows: list[Row] = [
        {
            "at": e.at.astimezone(zone).strftime("%d.%m.%Y %H:%M:%S"),
            "user": e.user,
            "action": translate(f"audit.action.{e.action}", lang),
            "entity": translate(f"audit.entity.{e.entity}", lang),
            "subject": e.subject,
            "project": e.project,
            "changes": "; ".join(_sentence(c, lang) for c in e.changes),
        }
        for e in found
    ]
    return await list_xlsx("audit.title", COLUMNS, rows, columns=columns, amounts=True, lang=lang)

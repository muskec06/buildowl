"""Document infrastructure shared by every module (PROJECT.md section 4, D-002).

draft --submit--> pending --approve--> approved
  ^                 |
  +----return-------+
draft / pending / approved --cancel--> cancelled   (terminal)

Only drafts are editable: the module row of a pending, approved or cancelled document cannot
be updated or deleted (enforced on flush); `return` brings a pending document back to draft.
A correction is `correct()`: cancel + new linked document.
Approval runs through `core/approvals`: submit plans the steps (rules by type, amount, role);
`approve` decides the current step and approves the document after the last one; `return`
rejects (reason required). `import_approved` records historical data as approved (D-070).
Numbers (`HKD-2026-0001`) are issued at first submit from an atomic per-org/prefix/year series.
History is read from the audit log (field-level diffs of the document and its module row).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import event, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, UOWTransaction

from buildowl.core import approvals
from buildowl.core.context import NotFound, ServiceContext, check_org, require
from buildowl.core.db import Base, OrgScoped, utcnow
from buildowl.core.events import Event, bus
from buildowl.core.models import (
    AuditLog,
    Document,
    DocumentComment,
    DocumentLink,
    NumberSeries,
    Org,
)
from buildowl.core.modules import enabled_modules
from buildowl.core.registry import DocumentSummary, DocumentType, Registry, registry, resolve


class Status(StrEnum):
    DRAFT = "draft"
    PENDING = "pending"
    APPROVED = "approved"
    CANCELLED = "cancelled"


LOCKED = frozenset({Status.PENDING, Status.APPROVED, Status.CANCELLED})
TRANSITIONS: dict[str, frozenset[Status]] = {
    "submit": frozenset({Status.DRAFT}),
    "approve": frozenset({Status.PENDING}),
    "return": frozenset({Status.PENDING}),
    "cancel": frozenset({Status.DRAFT, Status.PENDING, Status.APPROVED}),
}
REPLACES = "replaces"


class InvalidTransition(ValueError):
    pass


class DocumentLocked(ValueError):
    pass


# --- numbering -------------------------------------------------------------------------


async def next_number(session: AsyncSession, org_id: uuid.UUID, prefix: str, year: int) -> str:
    """Atomic increment (INSERT ... ON CONFLICT DO UPDATE takes the row lock): concurrent
    transactions never receive the same number."""
    stmt = (
        insert(NumberSeries)
        .values(org_id=org_id, prefix=prefix, year=year, last_value=1)
        .on_conflict_do_update(
            index_elements=["org_id", "prefix", "year"],
            set_={"last_value": NumberSeries.last_value + 1},
        )
        .returning(NumberSeries.last_value)
    )
    value = (await session.execute(stmt)).scalar_one()
    return f"{prefix}-{year}-{value:04d}"


async def _local_year(session: AsyncSession, org_id: uuid.UUID, at: datetime) -> int:
    org = await session.get(Org, org_id)
    tz = ZoneInfo(org.timezone if org else "Europe/Istanbul")
    return at.astimezone(tz).year


# --- lookup ----------------------------------------------------------------------------


def _type(code: str, reg: Registry) -> DocumentType:
    return reg.document_type(code)


async def get_document(
    session: AsyncSession, ctx: ServiceContext, doc_type: str, entity_id: uuid.UUID
) -> Document:
    doc = await session.scalar(
        select(Document).where(Document.doc_type == doc_type, Document.entity_id == entity_id)
    )
    if doc is None:
        raise NotFound("document not found")
    check_org(ctx, doc.org_id)
    return doc


async def get_document_by_id(
    session: AsyncSession, ctx: ServiceContext, document_id: uuid.UUID
) -> Document:
    doc = await session.get(Document, document_id)
    if doc is None:
        raise NotFound("document not found")
    check_org(ctx, doc.org_id)
    return doc


async def lock_document(
    session: AsyncSession, ctx: ServiceContext, doc_type: str, body: OrgScoped
) -> Document:
    """The document of `body`, row-locked until the transaction ends, with both read again.

    Every edit or submit of a body starts here: concurrent changes wait for each other, so the
    status that is checked and the amount that picks the approval steps are current (D-142)."""
    doc = await get_document(session, ctx, doc_type, body.id)
    await lock(session, doc)
    await session.refresh(body)
    return doc


async def lock(session: AsyncSession, doc: Document) -> None:
    """Lock the document row and read its current state."""
    await session.refresh(doc, with_for_update=True)


async def lock_entities(
    session: AsyncSession, org_id: uuid.UUID, entity_ids: Iterable[uuid.UUID], *,
    share: bool = False,
) -> None:  # fmt: skip
    """Lock the documents of other records before checking a rule about them (D-143): their
    status cannot change until this transaction ends. `share` lets others hold it as well.

    Lock order, so that requests wait instead of deadlocking: a document before the one it
    depends on (payment, then claim, then contract); several of one kind by id."""
    await session.scalars(
        select(Document)
        .where(Document.org_id == org_id, Document.entity_id.in_(set(entity_ids)))
        .order_by(Document.id)
        .with_for_update(read=share)
        .execution_options(populate_existing=True)
    )


def ensure_editable(doc: Document) -> None:
    if doc.status in LOCKED:
        raise DocumentLocked(f"{doc.doc_type} {doc.number or doc.id} is {doc.status}")


# --- lifecycle -------------------------------------------------------------------------


async def create_document(
    session: AsyncSession,
    ctx: ServiceContext,
    doc_type: str,
    entity_id: uuid.UUID,
    project_id: uuid.UUID | None,
    reg: Registry = registry,
) -> Document:
    """Called by a module service right after it inserts the document body."""
    require(ctx, _type(doc_type, reg).write, project_id)
    doc = Document(
        org_id=ctx.org_id,
        project_id=project_id,
        doc_type=doc_type,
        entity_id=entity_id,
        status=Status.DRAFT,
        created_by=ctx.user_id,
    )
    with ctx.acting():
        session.add(doc)
        await session.flush()
    return doc


async def _publish(
    session: AsyncSession, ctx: ServiceContext, doc: Document, name: str, *, core: bool = False
) -> None:
    """Publish `<doc_type>.<name>`; with `core`, publish `name` as is."""
    payload = {
        "document_id": str(doc.id),
        "doc_type": doc.doc_type,
        "entity_id": str(doc.entity_id),
        "number": doc.number or "",
        "status": doc.status,
        "note": doc.status_note or "",
    }
    event_ = Event(
        name if core else f"{doc.doc_type}.{name}", ctx.org_id, payload, project_id=doc.project_id,
        actor_id=ctx.user_id,
    )  # fmt: skip
    await bus.publish(event_, session, await enabled_modules(session, ctx.org_id))


def _check(doc: Document, action: str) -> None:
    if doc.status not in TRANSITIONS[action]:
        raise InvalidTransition(f"cannot {action} a {doc.status} document")


async def _issue_number(session: AsyncSession, doc: Document, reg: Registry, at: datetime) -> None:
    if doc.number is None:
        year = await _local_year(session, doc.org_id, at)
        doc.number = await next_number(session, doc.org_id, _type(doc.doc_type, reg).prefix, year)


async def submit(
    session: AsyncSession,
    ctx: ServiceContext,
    doc: Document,
    reg: Registry = registry,
    *,
    amount: Decimal | None = None,
) -> Document:
    """Send for approval. `amount` (from calc) selects the amount-limited approval steps."""
    check_org(ctx, doc.org_id)
    await lock(session, doc)
    require(ctx, _type(doc.doc_type, reg).write, doc.project_id)
    _check(doc, "submit")
    now = utcnow()
    with ctx.acting():
        await _issue_number(session, doc, reg, now)
        doc.status = Status.PENDING
        doc.submitted_by, doc.submitted_at, doc.status_note = ctx.user_id, now, None
        await approvals.open_round(session, doc, amount)
        await session.flush()
    await _publish(session, ctx, doc, "submitted")
    return doc


async def approve(
    session: AsyncSession,
    ctx: ServiceContext,
    doc: Document,
    reg: Registry = registry,
    *,
    note: str | None = None,
) -> Document:
    """Approve the current step; the document is approved after its last step."""
    check_org(ctx, doc.org_id)
    await lock(session, doc)
    require(ctx, _type(doc.doc_type, reg).approve, doc.project_id)
    _check(doc, "approve")
    with ctx.acting():
        final = await approvals.decide(session, ctx, doc, True, note)
    if not final:
        await _publish(session, ctx, doc, approvals.STEP_READY, core=True)
        return doc
    with ctx.acting():
        doc.status = Status.APPROVED
        doc.approved_by, doc.approved_at = ctx.user_id, utcnow()
        await session.flush()
    await _publish(session, ctx, doc, "approved")
    return doc


async def return_to_draft(
    session: AsyncSession, ctx: ServiceContext, doc: Document, reason: str,
    reg: Registry = registry,
) -> Document:  # fmt: skip
    """Reject the current step: the round closes and the document goes back to draft."""
    check_org(ctx, doc.org_id)
    await lock(session, doc)
    require(ctx, _type(doc.doc_type, reg).approve, doc.project_id)
    _check(doc, "return")
    if not reason.strip():
        raise InvalidTransition("a rejection needs a reason")
    with ctx.acting():
        await approvals.decide(session, ctx, doc, False, reason)
        doc.status, doc.status_note = Status.DRAFT, reason
        await session.flush()
    await _publish(session, ctx, doc, "returned")
    return doc


async def import_approved(
    session: AsyncSession, ctx: ServiceContext, doc: Document, note: str,
    reg: Registry = registry,
) -> Document:  # fmt: skip
    """Record a historical draft (e.g. imported from Excel) as approved without the workflow.

    Needs the approve permission; no event is published (nothing new happened), the audit log
    keeps who did it and `note`."""
    check_org(ctx, doc.org_id)
    require(ctx, _type(doc.doc_type, reg).approve, doc.project_id)
    if doc.status != Status.DRAFT:
        raise InvalidTransition(f"cannot import-approve a {doc.status} document")
    now = utcnow()
    with ctx.acting():
        await _issue_number(session, doc, reg, now)
        doc.status, doc.status_note = Status.APPROVED, note
        doc.approved_by, doc.approved_at = ctx.user_id, now
        await session.flush()
    return doc


async def cancel(
    session: AsyncSession, ctx: ServiceContext, doc: Document, reason: str,
    reg: Registry = registry,
) -> Document:  # fmt: skip
    """Drafts/pending: writer may cancel. Approved: needs the approve permission."""
    check_org(ctx, doc.org_id)
    await lock(session, doc)
    dtype = _type(doc.doc_type, reg)
    require(ctx, dtype.approve if doc.status == Status.APPROVED else dtype.write, doc.project_id)
    _check(doc, "cancel")
    if not reason.strip():
        raise InvalidTransition("a cancellation needs a reason")
    with ctx.acting():
        doc.status, doc.status_note = Status.CANCELLED, reason
        doc.cancelled_by, doc.cancelled_at = ctx.user_id, utcnow()
        await approvals.close_round(session, doc)
        await session.flush()
    await _publish(session, ctx, doc, "cancelled")
    return doc


async def correct(
    session: AsyncSession,
    ctx: ServiceContext,
    old: Document,
    new_entity_id: uuid.UUID,
    reason: str,
    reg: Registry = registry,
) -> Document:
    """Correction = cancel the old document + new draft linked to it (`replaces`)."""
    if old.status != Status.CANCELLED:
        await cancel(session, ctx, old, reason, reg)
    new = await create_document(session, ctx, old.doc_type, new_entity_id, old.project_id, reg)
    await link(session, ctx, new, old, REPLACES)
    return new


async def allowed_actions(
    session: AsyncSession, ctx: ServiceContext, doc: Document, reg: Registry = registry
) -> list[str]:
    """What the caller may do with the document now (drives the web document header).

    edit/submit/correct are served by the module's own endpoints; the rest by /documents."""
    dtype = _type(doc.doc_type, reg)
    write = ctx.can(dtype.write, doc.project_id)
    approve = ctx.can(dtype.approve, doc.project_id)
    actions: list[str] = []
    if doc.status == Status.DRAFT and write:
        actions += ["edit", "submit"]
    if doc.status == Status.PENDING and approve and await approvals.can_decide(session, ctx, doc):
        actions += ["approve", "return"]
    if doc.status in TRANSITIONS["cancel"] and (
        approve if doc.status == Status.APPROVED else write
    ):
        actions.append("cancel")
    if write and (doc.status == Status.CANCELLED or (doc.status == Status.APPROVED and approve)):
        actions.append("correct")
    actions.append("comment")
    return actions


# --- comments, tags, links, history ----------------------------------------------------


def require_read(ctx: ServiceContext, doc: Document, reg: Registry = registry) -> None:
    """Public form of the document read rule (used by attachments)."""
    _read(ctx, doc, reg)


def require_write(ctx: ServiceContext, doc: Document, reg: Registry = registry) -> None:
    check_org(ctx, doc.org_id)
    require(ctx, _type(doc.doc_type, reg).write, doc.project_id)


def _read(ctx: ServiceContext, doc: Document, reg: Registry) -> None:
    """Reading a document needs its write or approve permission, or the module's read."""
    check_org(ctx, doc.org_id)
    dtype = _type(doc.doc_type, reg)
    read = f"{doc.doc_type.split('.', 1)[0]}.read"
    if not any(ctx.can(p, doc.project_id) for p in (read, dtype.write, dtype.approve)):
        require(ctx, read, doc.project_id)


async def add_comment(
    session: AsyncSession, ctx: ServiceContext, doc: Document, body: str,
    reg: Registry = registry,
) -> DocumentComment:  # fmt: skip
    _read(ctx, doc, reg)  # comments are allowed on any status, for anyone who can see it
    if not body.strip():
        raise ValueError("empty comment")
    comment = DocumentComment(org_id=doc.org_id, document_id=doc.id, author_id=ctx.user_id,
                              body=body.strip())  # fmt: skip
    with ctx.acting():
        session.add(comment)
        await session.flush()
    return comment


async def comments(
    session: AsyncSession, ctx: ServiceContext, doc: Document, reg: Registry = registry
) -> list[DocumentComment]:
    _read(ctx, doc, reg)
    rows = await session.scalars(
        select(DocumentComment)
        .where(DocumentComment.document_id == doc.id)
        .order_by(DocumentComment.created_at, DocumentComment.id)
    )
    return list(rows)


async def set_tags(
    session: AsyncSession, ctx: ServiceContext, doc: Document, tags: Sequence[str],
    reg: Registry = registry,
) -> Document:  # fmt: skip
    """Tags are metadata: allowed on approved documents too."""
    check_org(ctx, doc.org_id)
    require(ctx, _type(doc.doc_type, reg).write, doc.project_id)
    clean = sorted({t.strip().lower() for t in tags if t.strip()})
    with ctx.acting():
        doc.tags = clean
        await session.flush()
    return doc


async def link(
    session: AsyncSession, ctx: ServiceContext, source: Document, target: Document, kind: str
) -> DocumentLink:
    check_org(ctx, source.org_id)
    check_org(ctx, target.org_id)
    row = DocumentLink(org_id=ctx.org_id, source_id=source.id, target_id=target.id, kind=kind)
    with ctx.acting():
        session.add(row)
        await session.flush()
    return row


async def links(
    session: AsyncSession, ctx: ServiceContext, doc: Document, reg: Registry = registry
) -> list[DocumentLink]:
    _read(ctx, doc, reg)
    rows = await session.scalars(
        select(DocumentLink).where(
            or_(DocumentLink.source_id == doc.id, DocumentLink.target_id == doc.id)
        )
    )
    return list(rows)


async def history(
    session: AsyncSession, ctx: ServiceContext, doc: Document, reg: Registry = registry
) -> list[AuditLog]:
    """Field-level history of the document and its body row, oldest first."""
    _read(ctx, doc, reg)
    table = _type(doc.doc_type, reg).table
    entities = [("core_document", str(doc.id))] + ([(table, str(doc.entity_id))] if table else [])
    rows = await session.scalars(
        select(AuditLog)
        .where(
            AuditLog.org_id == doc.org_id,
            or_(*[(AuditLog.entity == e) & (AuditLog.entity_id == i) for e, i in entities]),
        )
        .order_by(AuditLog.id)
    )
    return list(rows)


_STATUS_EVENTS = {"pending": "submitted", "approved": "approved", "draft": "returned",
                  "cancelled": "cancelled"}  # fmt: skip


def history_event(row: AuditLog) -> str | None:
    """What a history row means to a reader; None for rows that only repeat another one."""
    if row.entity != "core_document":
        return "edited" if row.action == "update" else None  # the body is created with it
    if row.action == "insert":
        return "created"
    change: list[object] | None = row.changes.get("status")
    return _STATUS_EVENTS.get(str(change[1])) if change else None


async def describe(
    session: AsyncSession, ctx: ServiceContext, docs: Iterable[Document], reg: Registry = registry
) -> dict[uuid.UUID, DocumentSummary]:
    """Summaries by document id, one call per document type (DocumentType.describe)."""
    by_type: dict[str, list[Document]] = {}
    for doc in docs:
        by_type.setdefault(doc.doc_type, []).append(doc)
    out: dict[uuid.UUID, DocumentSummary] = {}
    for code, group in by_type.items():
        handler = _type(code, reg).describe
        if handler:
            found = await resolve(handler)(session, ctx, [d.entity_id for d in group])
            out.update({d.id: found[d.entity_id] for d in group if d.entity_id in found})
    return out


# --- write protection: only draft bodies may change -----------------------------------


def _guard(session: Session, _ctx: UOWTransaction, _instances: Any) -> None:
    tables = registry.guarded_tables()
    if not tables:
        return
    touched: list[tuple[str, uuid.UUID]] = []
    deleted = list(session.deleted)
    for obj in [*session.dirty, *deleted]:
        if not isinstance(obj, Base):
            continue
        table = str(getattr(type(obj), "__tablename__", ""))
        if table in tables and (obj in deleted or session.is_modified(obj)):
            entity_id = getattr(obj, "id", None)
            if isinstance(entity_id, uuid.UUID):
                touched.append((tables[table], entity_id))
    if not touched:
        return
    with session.no_autoflush:
        for doc_type, entity_id in touched:
            status = session.scalar(
                select(Document.status).where(
                    Document.doc_type == doc_type, Document.entity_id == entity_id
                )
            )
            if status in LOCKED:
                raise DocumentLocked(f"{doc_type} {entity_id} is {status}; cancel and correct")


def install() -> None:
    if not event.contains(Session, "before_flush", _guard):
        event.listen(Session, "before_flush", _guard)


install()

from buildowl.core import notifications as _notifications  # noqa: E402, F401  # pyright: ignore[reportUnusedImport]

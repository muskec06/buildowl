"""/api/v1/documents: shared actions on any module document, and the approval inbox.

Module routers create, edit and submit their documents (the module knows the body and the
approval amount); approve, return, cancel, comments and history are the same for every type."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from buildowl.core import approvals, delegations
from buildowl.core import documents as docs
from buildowl.core.api.common import IdempotencyDep
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.context import ServiceContext
from buildowl.core.models import (
    ApprovalDelegation,
    ApprovalStep,
    AuditLog,
    Document,
    DocumentComment,
    Org,
    Project,
)
from buildowl.core.orgtime import local_today
from buildowl.core.permissions import AMOUNT, AMOUNTS_READ, APPROVALS_MANAGE, mask_amounts
from buildowl.core.users import display_names

router = APIRouter(prefix="/api/v1", tags=["documents"])


class StepOut(BaseModel):
    sequence: int
    role_ids: list[uuid.UUID]
    status: str
    decided_by: uuid.UUID | None
    decided_at: datetime | None
    note: str | None
    on_behalf_of: uuid.UUID | None
    on_behalf_of_name: str | None = None


class SummaryOut(BaseModel):
    subject: str | None
    party: str | None
    date: date | None


class DocumentOut(BaseModel):
    id: uuid.UUID
    doc_type: str
    entity_id: uuid.UUID
    project_id: uuid.UUID | None
    number: str | None
    status: str
    status_note: str | None
    tags: list[str]
    amount: Annotated[Decimal | None, AMOUNT]
    created_by: uuid.UUID | None
    submitted_by: uuid.UUID | None
    submitted_at: datetime | None
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    updated_at: datetime
    steps: list[StepOut] = []
    actions: list[str] = []
    amount_hidden: bool = False  # there is an amount, the caller may not see it
    summary: SummaryOut | None = None  # approval inbox only
    acting_for: str | None = None  # the approver the caller, a deputy, would decide for

    @classmethod
    def of(
        cls, doc: Document, ctx: ServiceContext, steps: list[ApprovalStep] | None = None
    ) -> DocumentOut:
        out = cls(
            id=doc.id, doc_type=doc.doc_type, entity_id=doc.entity_id, project_id=doc.project_id,
            number=doc.number, status=doc.status, status_note=doc.status_note, tags=doc.tags,
            amount=doc.amount, created_by=doc.created_by, submitted_by=doc.submitted_by,
            submitted_at=doc.submitted_at, approved_by=doc.approved_by,
            approved_at=doc.approved_at, updated_at=doc.updated_at,
            steps=[StepOut.model_validate(s, from_attributes=True) for s in steps or []],
        )  # fmt: skip
        masked = mask_amounts(out, ctx, doc.project_id)
        masked.amount_hidden = doc.amount is not None and masked.amount is None
        return masked


async def document_out(session: SessionDep, ctx: ServiceContext, doc: Document) -> DocumentOut:
    out = DocumentOut.of(doc, ctx, await approvals.steps(session, doc))
    out.actions = await docs.allowed_actions(session, ctx, doc)
    ids = [s.on_behalf_of for s in out.steps]
    principal = await approvals.decider(session, ctx, doc) if "approve" in out.actions else None
    names = await display_names(session, ctx.org_id, [*ids, principal])
    for step in out.steps:
        step.on_behalf_of_name = names.get(step.on_behalf_of)
    out.acting_for = names.get(principal)
    return out


class NoteIn(BaseModel):
    note: Annotated[str, Field(max_length=2000)] | None = None


class ReasonIn(BaseModel):
    reason: Annotated[str, Field(min_length=1, max_length=2000)]


class CommentIn(BaseModel):
    body: Annotated[str, Field(min_length=1, max_length=5000)]


class CommentOut(BaseModel):
    id: uuid.UUID
    author_id: uuid.UUID | None
    body: str
    created_at: datetime
    author_name: str | None = None


class HistoryOut(BaseModel):
    at: datetime
    user_id: uuid.UUID | None
    user_name: str | None
    action: str
    event: str | None  # created, edited, submitted, approved, returned, cancelled
    note: str | None  # reason or note given with the event
    on_behalf_of: str | None = None  # the approver a deputy decided for
    entity: str
    changes: dict[str, Any]


async def _readable(session: SessionDep, ctx: ServiceContext, document_id: uuid.UUID) -> Document:
    doc = await docs.get_document_by_id(session, ctx, document_id)
    docs.require_read(ctx, doc)
    return doc


@router.get("/documents/{document_id}")
async def get_document(document_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> DocumentOut:
    return await document_out(session, ctx, await _readable(session, ctx, document_id))


@router.post("/documents/{document_id}/approve")
async def approve(
    document_id: uuid.UUID, body: NoteIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> DocumentOut:  # fmt: skip
    doc = await docs.approve(
        session, ctx, await docs.get_document_by_id(session, ctx, document_id), note=body.note
    )
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/documents/{document_id}/return")
async def return_to_draft(
    document_id: uuid.UUID, body: ReasonIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> DocumentOut:  # fmt: skip
    doc = await docs.get_document_by_id(session, ctx, document_id)
    doc = await docs.return_to_draft(session, ctx, doc, body.reason)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/documents/{document_id}/cancel")
async def cancel(
    document_id: uuid.UUID, body: ReasonIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> DocumentOut:  # fmt: skip
    doc = await docs.get_document_by_id(session, ctx, document_id)
    doc = await docs.cancel(session, ctx, doc, body.reason)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.get("/documents/{document_id}/comments")
async def list_comments(
    document_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[CommentOut]:
    doc = await docs.get_document_by_id(session, ctx, document_id)
    rows = await docs.comments(session, ctx, doc)
    names = await display_names(session, ctx.org_id, (c.author_id for c in rows))
    return [
        CommentOut(id=c.id, author_id=c.author_id, body=c.body, created_at=c.created_at,
                   author_name=names.get(c.author_id))
        for c in rows
    ]  # fmt: skip


@router.post("/documents/{document_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_comment(
    document_id: uuid.UUID, body: CommentIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> CommentOut:  # fmt: skip
    doc = await docs.get_document_by_id(session, ctx, document_id)
    comment: DocumentComment = await docs.add_comment(session, ctx, doc, body.body)
    out = CommentOut.model_validate(comment, from_attributes=True)
    names = await display_names(session, ctx.org_id, [comment.author_id])
    out.author_name = names.get(comment.author_id)
    return await idem.remember(201, out)


def _note(row: AuditLog) -> str | None:
    change: list[object] | None = (
        row.changes.get("status_note") if row.entity == "core_document" else None
    )
    new = change[1] if change else None
    return new if isinstance(new, str) and new else None


class PrintStepOut(BaseModel):
    sequence: int
    status: str
    decided_by: str | None
    decided_at: datetime | None
    on_behalf_of: str | None


class PrintoutOut(BaseModel):
    """What a paper copy names besides the document itself."""

    org_name: str
    project_code: str | None
    project_name: str | None
    prepared_by: str | None
    approved_by: str | None  # also set when no approval step was needed
    steps: list[PrintStepOut]


@router.get("/documents/{document_id}/printout")
async def printout(document_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> PrintoutOut:
    doc = await _readable(session, ctx, document_id)
    org = await session.get_one(Org, doc.org_id)
    project = await session.get(Project, doc.project_id) if doc.project_id else None
    steps = await approvals.steps(session, doc)
    preparer = doc.submitted_by or doc.created_by
    names = await display_names(
        session, ctx.org_id,
        [preparer, doc.approved_by, *(u for s in steps for u in (s.decided_by, s.on_behalf_of))],
    )  # fmt: skip
    return PrintoutOut(
        org_name=org.name,
        project_code=project.code if project else None,
        project_name=project.name if project else None,
        prepared_by=names.get(preparer),
        approved_by=names.get(doc.approved_by),
        steps=[
            PrintStepOut(
                sequence=s.sequence, status=s.status,
                decided_by=names.get(s.decided_by), decided_at=s.decided_at,
                on_behalf_of=names.get(s.on_behalf_of),
            )
            for s in steps
        ],
    )  # fmt: skip


async def _behalf(
    session: SessionDep, doc: Document, rows: list[AuditLog]
) -> dict[int, uuid.UUID | None]:
    """Whom the "returned" and "approved" events were decided for, by audit row id. Every
    submission ends in at most one of the two, so both are in step with the rounds."""
    done: list[ApprovalStep] = []
    for number in range(1, doc.approval_round + 1):
        decided = [s for s in await approvals.steps(session, doc, number) if s.decided_at]
        if decided and (number < doc.approval_round or doc.status != "pending"):
            done.append(decided[-1])
    returned = iter([s for s in done if s.status == approvals.REJECTED])
    approved = iter([s for s in done if s.status == approvals.APPROVED])
    found: dict[int, uuid.UUID | None] = {}
    for row in rows:
        event = docs.history_event(row)
        step = next(returned, None) if event == "returned" else None
        step = next(approved, None) if event == "approved" else step
        if step is not None:
            found[row.id] = step.on_behalf_of
    return found


@router.get("/documents/{document_id}/history")
async def history(document_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> list[HistoryOut]:
    doc = await docs.get_document_by_id(session, ctx, document_id)
    rows: list[AuditLog] = await docs.history(session, ctx, doc)
    amounts = ctx.can(AMOUNTS_READ, doc.project_id)
    behalf = await _behalf(session, doc, rows)
    names = await display_names(session, ctx.org_id, [*(r.user_id for r in rows), *behalf.values()])
    return [
        HistoryOut(
            at=r.at,
            user_id=r.user_id,
            user_name=names.get(r.user_id),
            action=r.action,
            event=docs.history_event(r),
            note=_note(r),
            on_behalf_of=names.get(behalf.get(r.id)),
            entity=r.entity,
            changes=r.changes if amounts else dict.fromkeys(r.changes, "***"),
        )
        for r in rows
    ]


@router.get("/approvals/pending")
async def pending(session: SessionDep, ctx: ContextDep) -> list[DocumentOut]:
    """Documents whose current approval step the caller may decide."""
    out: list[DocumentOut] = []
    rows = await approvals.pending_for_user(session, ctx)
    summaries = await docs.describe(session, ctx, [doc for doc, _, _ in rows])
    names = await display_names(session, ctx.org_id, [who for _, _, who in rows])
    for doc, step, who in rows:
        item = DocumentOut.of(doc, ctx, [step])
        item.actions = ["approve", "return", "comment"]  # eligible by construction
        item.acting_for = names.get(who)
        if summary := summaries.get(doc.id):
            item.summary = SummaryOut.model_validate(summary, from_attributes=True)
        out.append(item)
    return out


# --- deputies (core/delegations.py) ------------------------------------------------------


class PersonOut(BaseModel):
    id: uuid.UUID
    name: str


class DelegationOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    delegate_id: uuid.UUID
    delegate_name: str
    starts_on: date
    ends_on: date
    note: str | None
    state: Literal["planned", "active", "over"]
    can_end: bool


@router.get("/approvals/people")
async def approval_people(session: SessionDep, ctx: ContextDep) -> list[PersonOut]:
    """Names to choose a deputy from."""
    return [PersonOut(id=i, name=n) for i, n in await delegations.people(session, ctx)]


def _delegation_out(
    row: ApprovalDelegation, user_name: str, delegate_name: str, today: date, ctx: ServiceContext
) -> DelegationOut:
    over = row.ended_at is not None or row.ends_on < today
    return DelegationOut(
        id=row.id, user_id=row.user_id, user_name=user_name, delegate_id=row.delegate_id,
        delegate_name=delegate_name, starts_on=row.starts_on, ends_on=row.ends_on, note=row.note,
        state="over" if over else "planned" if row.starts_on > today else "active",
        can_end=not over and (row.user_id == ctx.user_id or ctx.can(APPROVALS_MANAGE)),
    )  # fmt: skip


@router.get("/approvals/delegations")
async def list_delegations(
    session: SessionDep, ctx: ContextDep, everyone: bool = False
) -> list[DelegationOut]:
    """The caller's own on either side; `everyone` needs the approval settings permission."""
    today = await local_today(session, ctx.org_id)
    return [
        _delegation_out(row, user_name, delegate_name, today, ctx)
        for row, user_name, delegate_name in await delegations.listing(
            session, ctx, everyone=everyone
        )
    ]


@router.post("/approvals/delegations", status_code=status.HTTP_201_CREATED)
async def create_delegation(
    body: delegations.DelegationIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DelegationOut:
    row = await delegations.create(session, ctx, body)
    names = await display_names(session, ctx.org_id, [row.user_id, row.delegate_id])
    today = await local_today(session, ctx.org_id)
    out = _delegation_out(row, names[row.user_id], names[row.delegate_id], today, ctx)
    return await idem.remember(201, out)


@router.post("/approvals/delegations/{delegation_id}/end", status_code=status.HTTP_204_NO_CONTENT)
async def end_delegation(delegation_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> None:
    await delegations.end(session, ctx, delegation_id)

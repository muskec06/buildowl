"""Approval workflow (PROJECT.md section 4, 7): rules per document type, amount range and role.

At submit the rules matching the document amount are planned into ordered steps
(`ApprovalStep`, one per sequence, per submission round). Each approval decides the current
step; the document becomes approved when the last step is approved. A rejection closes the
round and returns the document to draft (with a reason). No matching rule = one step any
holder of the type's approve permission may decide.

Segregation of duties: the preparer (creator/submitter) cannot decide, and one user decides at
most one step of a round. Later modules (finance: payer) use `participants()` for their own rule.
Amount limits compare `Decimal`s computed by the module through `calc`.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import delete_rows
from buildowl.core.context import PermissionDenied, ServiceContext, require
from buildowl.core.db import utcnow
from buildowl.core.models import (
    ApprovalRule,
    ApprovalStep,
    Document,
    ProjectMember,
    Role,
    User,
    UserRole,
)
from buildowl.core.permissions import APPROVALS_MANAGE, load_context
from buildowl.core.registry import Registry, registry

__all__ = [
    "STEP_READY",
    "AmountRequired",
    "NotEligible",
    "RuleSpec",
    "SegregationOfDuties",
    "applies",
    "current_step",
    "eligible_users",
    "participants",
    "pending_for_user",
    "rules",
    "set_rules",
    "steps",
]

STEP_READY = "core.approval.step_ready"  # core event: the next step of a document is open
PENDING, APPROVED, REJECTED, CANCELLED = "pending", "approved", "rejected", "cancelled"


class AmountRequired(ValueError):
    """The type has amount-limited rules but the document was submitted without an amount."""


class NotEligible(PermissionDenied):
    """The user does not hold a role of the current step."""


class SegregationOfDuties(PermissionDenied):
    """The preparer, or a user who already decided a step, cannot decide this step."""


@dataclass(frozen=True, slots=True)
class RuleSpec:
    sequence: int
    role: str  # role code
    min_amount: Decimal | None = None  # exclusive: applies above this limit
    max_amount: Decimal | None = None  # inclusive: applies up to this limit


def applies(rule: ApprovalRule | RuleSpec, amount: Decimal | None) -> bool:
    if amount is None:
        return rule.min_amount is None and rule.max_amount is None
    if rule.min_amount is not None and amount <= rule.min_amount:
        return False
    return rule.max_amount is None or amount <= rule.max_amount


# --- rules -----------------------------------------------------------------------------


async def rules(session: AsyncSession, org_id: uuid.UUID, doc_type: str) -> list[ApprovalRule]:
    return list(
        await session.scalars(
            select(ApprovalRule)
            .where(ApprovalRule.org_id == org_id, ApprovalRule.doc_type == doc_type)
            .order_by(ApprovalRule.sequence, ApprovalRule.min_amount.nulls_first())
        )
    )


async def set_rules(
    session: AsyncSession,
    ctx: ServiceContext,
    doc_type: str,
    specs: Sequence[RuleSpec],
    reg: Registry = registry,
) -> list[ApprovalRule]:
    """Replace the rules of a document type. Documents already submitted keep their plan."""
    require(ctx, APPROVALS_MANAGE)
    known = {t.code: t for t in reg.document_types()}
    if doc_type not in known:
        raise ValueError(f"unknown document type {doc_type!r}")
    limited = any(s.min_amount is not None or s.max_amount is not None for s in specs)
    if limited and not known[doc_type].has_amount:
        raise ValueError(f"{doc_type} has no amount to limit")
    if len({(s.sequence, s.role) for s in specs}) != len(specs):
        raise ValueError("a role once per step")
    codes = {s.role for s in specs}
    roles = {
        r.code: r.id
        for r in await session.scalars(
            select(Role).where(Role.org_id == ctx.org_id, Role.code.in_(codes))
        )
    }
    if missing := codes - roles.keys():
        raise ValueError(f"unknown roles: {', '.join(sorted(missing))}")
    for s in specs:
        if s.sequence < 1:
            raise ValueError("sequence starts at 1")
        if s.min_amount is not None and s.max_amount is not None and s.min_amount >= s.max_amount:
            raise ValueError("min_amount must be below max_amount")
    with ctx.acting():
        await delete_rows(
            session,
            select(ApprovalRule).where(
                ApprovalRule.org_id == ctx.org_id, ApprovalRule.doc_type == doc_type
            ),
        )
        session.add_all(
            ApprovalRule(
                org_id=ctx.org_id,
                doc_type=doc_type,
                sequence=s.sequence,
                role_id=roles[s.role],
                min_amount=s.min_amount,
                max_amount=s.max_amount,
            )
            for s in specs
        )
        await session.flush()
    return await rules(session, ctx.org_id, doc_type)


# --- rounds and steps (called by core/documents) ----------------------------------------


async def open_round(session: AsyncSession, doc: Document, amount: Decimal | None) -> None:
    """Plan the steps of a new submission round from the current rules."""
    all_rules = await rules(session, doc.org_id, doc.doc_type)
    if amount is None and any(
        r.min_amount is not None or r.max_amount is not None for r in all_rules
    ):
        raise AmountRequired(f"{doc.doc_type} needs an amount for its approval limits")
    plan: dict[int, list[uuid.UUID]] = {}
    for rule in all_rules:
        if applies(rule, amount):
            plan.setdefault(rule.sequence, []).append(rule.role_id)
    doc.amount = amount
    doc.approval_round += 1
    for n, sequence in enumerate(sorted(plan) or [1], start=1):
        session.add(
            ApprovalStep(
                org_id=doc.org_id,
                document_id=doc.id,
                round=doc.approval_round,
                sequence=n,
                role_ids=plan.get(sequence, []),
            )
        )
    await session.flush()


async def steps(
    session: AsyncSession, doc: Document, round_: int | None = None
) -> list[ApprovalStep]:
    return list(
        await session.scalars(
            select(ApprovalStep)
            .where(
                ApprovalStep.document_id == doc.id,
                ApprovalStep.round == (doc.approval_round if round_ is None else round_),
            )
            .order_by(ApprovalStep.sequence)
        )
    )


async def current_step(session: AsyncSession, doc: Document) -> ApprovalStep | None:
    return next((s for s in await steps(session, doc) if s.status == PENDING), None)


def _preparers(doc: Document) -> set[uuid.UUID]:
    return {u for u in (doc.created_by, doc.submitted_by) if u is not None}


async def participants(session: AsyncSession, doc: Document) -> set[uuid.UUID]:
    """Users who prepared or approved the document in its latest round."""
    users = _preparers(doc)
    users |= {
        s.decided_by for s in await steps(session, doc) if s.decided_by and s.status == APPROVED
    }
    return users


async def _role_ids(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID | None
) -> set[uuid.UUID]:
    if ctx.user_id is None:
        return set()
    org_roles = select(UserRole.role_id).where(
        UserRole.user_id == ctx.user_id, UserRole.org_id == ctx.org_id
    )
    found = set(await session.scalars(org_roles))
    if project_id is not None:
        found |= set(
            await session.scalars(
                select(ProjectMember.role_id).where(
                    ProjectMember.user_id == ctx.user_id,
                    ProjectMember.org_id == ctx.org_id,
                    ProjectMember.project_id == project_id,
                )
            )
        )
    return found


def _check_step(
    ctx: ServiceContext, step: ApprovalStep, people: set[uuid.UUID], roles: set[uuid.UUID]
) -> None:
    """The rule itself: `people` took part in the document, `roles` are the caller's."""
    if ctx.user_id is None:
        raise SegregationOfDuties("an approval needs a named user")
    if ctx.user_id in people:
        raise SegregationOfDuties("preparer or earlier approver cannot decide this step")
    if step.role_ids and not set(step.role_ids) & roles:
        raise NotEligible(f"step {step.sequence} needs another role")


async def _eligible(
    session: AsyncSession, ctx: ServiceContext, doc: Document, step: ApprovalStep
) -> None:
    people = await participants(session, doc)
    roles = await _role_ids(session, ctx, doc.project_id) if step.role_ids else set[uuid.UUID]()
    _check_step(ctx, step, people, roles)


async def can_decide(session: AsyncSession, ctx: ServiceContext, doc: Document) -> bool:
    """Whether the caller could approve or return the current step (no permission check)."""
    step = await current_step(session, doc)
    if step is None:
        return ctx.user_id is not None and ctx.user_id not in await participants(session, doc)
    try:
        await _eligible(session, ctx, doc, step)
    except (SegregationOfDuties, NotEligible):
        return False
    return True


async def decide(
    session: AsyncSession, ctx: ServiceContext, doc: Document, approve: bool, note: str | None
) -> bool:
    """Decide the current step. Returns True when the document is fully approved."""
    step = await current_step(session, doc)
    if step is None:  # submitted before approval steps existed
        await open_round(session, doc, doc.amount)
        step = await current_step(session, doc)
        assert step is not None
    await _eligible(session, ctx, doc, step)
    now = utcnow()
    step.status = APPROVED if approve else REJECTED
    step.decided_by, step.decided_at, step.note = ctx.user_id, now, note
    if not approve:
        await close_round(session, doc)
    await session.flush()
    return approve and await current_step(session, doc) is None


async def close_round(session: AsyncSession, doc: Document) -> None:
    """Cancel the open steps of the latest round (rejection or document cancel)."""
    for s in await steps(session, doc):
        if s.status == PENDING:
            s.status = CANCELLED


async def pending_for_user(
    session: AsyncSession, ctx: ServiceContext, reg: Registry = registry
) -> list[tuple[Document, ApprovalStep]]:
    """Documents whose current step this user may decide now, oldest submission first."""
    if ctx.user_id is None:
        return []
    rows = (
        await session.execute(
            select(Document, ApprovalStep)
            .join(ApprovalStep, ApprovalStep.document_id == Document.id)
            .where(
                Document.org_id == ctx.org_id,
                Document.status == "pending",
                ApprovalStep.round == Document.approval_round,
                ApprovalStep.status == PENDING,
                or_(Document.created_by.is_(None), Document.created_by != ctx.user_id),
                or_(Document.submitted_by.is_(None), Document.submitted_by != ctx.user_id),
            )
            .order_by(Document.submitted_at, ApprovalStep.sequence)
        )
    ).all()
    approve_perm = {t.code: t.approve for t in reg.document_types()}
    result: list[tuple[Document, ApprovalStep]] = []
    seen: set[uuid.UUID] = set()
    pending_ids = {doc.id for doc, _ in rows}
    approvers: dict[uuid.UUID, set[uuid.UUID]] = {i: set() for i in pending_ids}
    if pending_ids:
        for document_id, decided_by in await session.execute(
            select(ApprovalStep.document_id, ApprovalStep.decided_by)
            .join(Document, Document.id == ApprovalStep.document_id)
            .where(
                ApprovalStep.org_id == ctx.org_id,
                Document.status == "pending",
                ApprovalStep.round == Document.approval_round,
                ApprovalStep.status == APPROVED,
            )
        ):
            if decided_by is not None:
                approvers.setdefault(document_id, set()).add(decided_by)
    roles: dict[uuid.UUID | None, set[uuid.UUID]] = {}
    for doc, step in rows:
        if doc.id in seen:  # only the lowest pending step is current
            continue
        seen.add(doc.id)
        perm = approve_perm.get(doc.doc_type)
        if perm is None or not ctx.can(perm, doc.project_id):
            continue
        if doc.project_id not in roles:
            roles[doc.project_id] = await _role_ids(session, ctx, doc.project_id)
        people = _preparers(doc) | approvers[doc.id]
        try:
            _check_step(ctx, step, people, roles[doc.project_id])
        except PermissionDenied:
            continue
        result.append((doc, step))
    return result


async def eligible_users(
    session: AsyncSession, doc: Document, reg: Registry = registry
) -> list[uuid.UUID]:
    """Active users who may decide the document's current step now (notification recipients)."""
    step = await current_step(session, doc)
    if step is None or doc.status != "pending":
        return []
    perm = {t.code: t.approve for t in reg.document_types()}.get(doc.doc_type)
    users = await session.scalars(
        select(User).where(User.org_id == doc.org_id, User.is_active.is_(True)).order_by(User.email)
    )
    found: list[uuid.UUID] = []
    for user in users:
        ctx = await load_context(session, user, reg)
        if perm is None or not ctx.can(perm, doc.project_id):
            continue
        try:
            await _eligible(session, ctx, doc, step)
        except PermissionDenied:
            continue
        found.append(user.id)
    return found

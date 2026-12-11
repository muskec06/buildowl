"""cost service: other modules call only this; permission checks here.

Budgets are approval documents (cost.budget, BTC; amount = budget total, VAT excluded) with
one line per cost code. An approved budget never changes: a revision is a new budget that
names the current one in `revision_of`. The current budget of a project is its last
approved one; a project has at most one budget in draft or pending at a time."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.cost import budget_total, rollup
from buildowl.core import documents
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.models import CostCode, Document, Project
from buildowl.modules.cost.models import Budget, BudgetLine
from buildowl.modules.cost.schemas import BudgetCreate, BudgetFilter, BudgetLineIn, BudgetUpdate

BUDGET_DOC = "cost.budget"
READ = "cost.read"
BUDGET_WRITE = "cost.budget.write"
OPEN = ("draft", "pending")


class InvalidReference(Conflict):
    """A project / cost code is missing or belongs to another organization."""

    code = "invalid_reference"


class DuplicateCostCode(Conflict):
    """A cost code appears twice in one budget."""

    code = "duplicate_cost_code"


class BudgetInProgress(Conflict):
    """The project already has a budget in draft or pending."""

    code = "budget_in_progress"


class StaleRevision(Conflict):
    """`revision_of` is not the project's current approved budget."""

    code = "stale_revision"


# --- helpers -----------------------------------------------------------------------------


async def _check_lines(
    session: AsyncSession, ctx: ServiceContext, lines: Sequence[BudgetLineIn]
) -> None:
    ids = [line.cost_code_id for line in lines]
    if len(set(ids)) != len(ids):
        raise DuplicateCostCode("each cost code once per budget")
    found = set(
        await session.scalars(
            select(CostCode.id).where(CostCode.org_id == ctx.org_id, CostCode.id.in_(ids))
        )
    )
    missing = set(ids) - found
    if missing:
        raise InvalidReference(f"cost code {sorted(map(str, missing))[0]}")


def _add_lines(
    session: AsyncSession, ctx: ServiceContext, budget: Budget, lines: Sequence[BudgetLineIn]
) -> None:
    for line in lines:
        session.add(BudgetLine(org_id=ctx.org_id, budget_id=budget.id, **line.model_dump()))


async def _get_budget(
    session: AsyncSession, ctx: ServiceContext, budget_id: uuid.UUID, permission: str
) -> Budget:
    budget = await session.get(Budget, budget_id)
    if budget is None:
        raise NotFound("budget not found")
    check_org(ctx, budget.org_id)
    require(ctx, permission, budget.project_id)
    return budget


async def budget_lines(session: AsyncSession, budget_id: uuid.UUID) -> list[BudgetLine]:
    rows = await session.scalars(
        select(BudgetLine)
        .join(CostCode, CostCode.id == BudgetLine.cost_code_id)
        .where(BudgetLine.budget_id == budget_id)
        .order_by(CostCode.sort_order, CostCode.code)
    )
    return list(rows)


async def _current_id(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID
) -> uuid.UUID | None:
    return await session.scalar(
        select(Budget.id)
        .join(Document, (Document.entity_id == Budget.id) & (Document.doc_type == BUDGET_DOC))
        .where(
            Budget.org_id == org_id,
            Budget.project_id == project_id,
            Document.status == "approved",
        )
        .order_by(Document.approved_at.desc(), Budget.id.desc())
        .limit(1)
    )


async def _check_sequence(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID,
    revision_of: uuid.UUID | None,
) -> None:  # fmt: skip
    open_count = await session.scalar(
        select(func.count(Budget.id))
        .join(Document, (Document.entity_id == Budget.id) & (Document.doc_type == BUDGET_DOC))
        .where(Budget.project_id == project_id, Document.status.in_(OPEN))
    )
    if open_count:
        raise BudgetInProgress("finish or cancel the open budget of this project first")
    current = await _current_id(session, ctx.org_id, project_id)
    if revision_of != current:
        raise StaleRevision("a new budget revises the current approved budget")


# --- budgets -----------------------------------------------------------------------------


async def create_budget(session: AsyncSession, ctx: ServiceContext, data: BudgetCreate) -> Budget:
    require(ctx, BUDGET_WRITE, data.project_id)
    project = await session.get(Project, data.project_id)
    if project is None or project.org_id != ctx.org_id:
        raise InvalidReference(f"project {data.project_id}")
    await _check_lines(session, ctx, data.lines)
    await _check_sequence(session, ctx, data.project_id, data.revision_of)
    budget = Budget(org_id=ctx.org_id, **data.model_dump(exclude={"lines"}))
    with ctx.acting():
        session.add(budget)
        await session.flush()
        _add_lines(session, ctx, budget, data.lines)
        await documents.create_document(session, ctx, BUDGET_DOC, budget.id, budget.project_id)
        await session.flush()
    return budget


@dataclass(frozen=True, slots=True)
class BudgetState:
    budget: Budget
    document: Document
    lines: list[BudgetLine]
    total: Decimal
    rollup: dict[uuid.UUID, Decimal]


async def _rollup(
    session: AsyncSession, org_id: uuid.UUID, lines: Sequence[BudgetLine]
) -> dict[uuid.UUID, Decimal]:
    rows = await session.execute(
        select(CostCode.id, CostCode.parent_id).where(CostCode.org_id == org_id)
    )
    parents: dict[uuid.UUID, uuid.UUID | None] = {i: p for i, p in rows.all()}
    return rollup({line.cost_code_id: line.amount for line in lines}, parents)


async def _state(session: AsyncSession, ctx: ServiceContext, budget: Budget) -> BudgetState:
    doc = await documents.get_document(session, ctx, BUDGET_DOC, budget.id)
    lines = await budget_lines(session, budget.id)
    return BudgetState(
        budget, doc, lines, budget_total(x.amount for x in lines),
        await _rollup(session, ctx.org_id, lines),
    )  # fmt: skip


async def get_budget(
    session: AsyncSession, ctx: ServiceContext, budget_id: uuid.UUID
) -> BudgetState:
    return await _state(session, ctx, await _get_budget(session, ctx, budget_id, READ))


async def current_budget(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> BudgetState | None:
    """The project's last approved budget, or None."""
    require(ctx, READ, project_id)
    budget_id = await _current_id(session, ctx.org_id, project_id)
    return await get_budget(session, ctx, budget_id) if budget_id else None


async def update_budget(
    session: AsyncSession, ctx: ServiceContext, budget_id: uuid.UUID, data: BudgetUpdate
) -> Budget:
    budget = await _get_budget(session, ctx, budget_id, BUDGET_WRITE)
    documents.ensure_editable(await documents.get_document(session, ctx, BUDGET_DOC, budget.id))
    if data.lines is not None:
        await _check_lines(session, ctx, data.lines)
    with ctx.acting():
        if "description" in data.model_fields_set:
            budget.description = data.description
        if data.lines is not None:
            for old in await budget_lines(session, budget.id):  # one by one: audited
                await session.delete(old)
            await session.flush()
            _add_lines(session, ctx, budget, data.lines)
        await session.flush()
    session.expire(budget)
    await session.refresh(budget)
    return budget


async def submit_budget(
    session: AsyncSession, ctx: ServiceContext, budget_id: uuid.UUID
) -> Document:
    """Send for approval with the budget total (amount-limited rules apply)."""
    budget = await _get_budget(session, ctx, budget_id, BUDGET_WRITE)
    doc = await documents.get_document(session, ctx, BUDGET_DOC, budget.id)
    total = budget_total(x.amount for x in await budget_lines(session, budget.id))
    return await documents.submit(session, ctx, doc, amount=total)


async def list_budgets(
    session: AsyncSession, ctx: ServiceContext, filters: BudgetFilter
) -> list[tuple[Budget, Document, Decimal]]:
    """Budgets with document and total; newest first (a project has few)."""
    total = (
        select(func.coalesce(func.sum(BudgetLine.amount), 0))
        .where(BudgetLine.budget_id == Budget.id)
        .scalar_subquery()
    )
    query = (
        select(Budget, Document, total)
        .join(Document, (Document.entity_id == Budget.id) & (Document.doc_type == BUDGET_DOC))
        .where(Budget.org_id == ctx.org_id)
    )
    if filters.project_id is not None:
        require(ctx, READ, filters.project_id)
        query = query.where(Budget.project_id == filters.project_id)
    elif not ctx.can(READ):
        projects = [pid for pid, perms in ctx.project_permissions.items() if READ in perms]
        query = query.where(Budget.project_id.in_(projects))
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    query = query.order_by(Budget.created_at.desc(), Budget.id.desc()).limit(500)
    return [(b, d, budget_total([Decimal(t)])) for b, d, t in (await session.execute(query)).all()]

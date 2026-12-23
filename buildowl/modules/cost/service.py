"""cost service: other modules call only this; permission checks here.

Budgets are approval documents (cost.budget, BTC; amount = budget total, VAT excluded) with
one line per cost code. An approved budget never changes: a revision is a new budget that
names the current one in `revision_of`. The current budget of a project is its last
approved one; a project has at most one budget in draft or pending at a time.

Expenses are approval documents (cost.expense, GDR; amount = VAT-included total) for costs
without contract or order. An approved expense naming a firm is a payment target for finance
(PaymentKind.EXPENSE); finance vetoes cancelling one that live payments settle.

The project cost summary (calc.cost) gathers commitments from every module (`cost.sources`:
contracts, orders, and this module's approved expenses) and paid amounts from finance
(`cost.paid`), then compares them with the current budget per cost code."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import LineAmount, PaymentKind, PaymentTarget
from buildowl.calc.cost import (
    CostFigures,
    CostSource,
    Mismatch,
    SourceLine,
    budget_total,
    cost_figures,
    expense_amount,
    mismatches,
    rollup,
    rollup_figures,
    split,
)
from buildowl.calc.money import ZERO
from buildowl.core import documents
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.listing import ListColumn, Start, list_page, status_column
from buildowl.core.models import CostCode, Document, Party, Project
from buildowl.core.overview import Metric, money
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.providers import gather
from buildowl.modules.cost.models import Budget, BudgetLine, Expense
from buildowl.modules.cost.schemas import (
    BudgetCreate,
    BudgetFilter,
    BudgetLineIn,
    BudgetUpdate,
    ExpenseCreate,
    ExpenseFilter,
    ExpenseUpdate,
)

BUDGET_DOC = "cost.budget"
READ = "cost.read"
BUDGET_WRITE = "cost.budget.write"
EXPENSE_DOC = "cost.expense"
EXPENSE_WRITE = "cost.expense.write"
OPEN = ("draft", "pending")


class InvalidReference(Conflict):
    """A project / cost code / firm is missing or belongs to another organization."""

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


def _readable_projects(ctx: ServiceContext) -> list[uuid.UUID] | None:
    if ctx.can(READ):
        return None
    return [pid for pid, perms in ctx.project_permissions.items() if READ in perms]


async def _same_org(
    session: AsyncSession, ctx: ServiceContext,
    model: type[Project] | type[Party] | type[CostCode], ref: uuid.UUID,
) -> None:  # fmt: skip
    record = await session.get(model, ref)
    if record is None or record.org_id != ctx.org_id:
        raise InvalidReference(f"{model.__tablename__} {ref}")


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
    parents = await _parents(session, org_id)
    return rollup({line.cost_code_id: line.amount for line in lines}, parents)


async def _parents(session: AsyncSession, org_id: uuid.UUID) -> dict[uuid.UUID, uuid.UUID | None]:
    rows = await session.execute(
        select(CostCode.id, CostCode.parent_id).where(CostCode.org_id == org_id)
    )
    return {i: p for i, p in rows.all()}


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
    documents.ensure_editable(await documents.lock_document(session, ctx, BUDGET_DOC, budget))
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
    doc = await documents.lock_document(session, ctx, BUDGET_DOC, budget)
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
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Budget.project_id.in_(projects))
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    query = query.order_by(Budget.created_at.desc(), Budget.id.desc()).limit(500)
    return [(b, d, budget_total([Decimal(t)])) for b, d, t in (await session.execute(query)).all()]


# --- expenses ----------------------------------------------------------------------------


def expense_total(expense: Expense) -> LineAmount:
    return expense_amount(expense.net, expense.vat_rate)


async def _get_expense(
    session: AsyncSession, ctx: ServiceContext, expense_id: uuid.UUID, permission: str
) -> Expense:
    expense = await session.get(Expense, expense_id)
    if expense is None:
        raise NotFound("expense not found")
    check_org(ctx, expense.org_id)
    require(ctx, permission, expense.project_id)
    return expense


async def create_expense(
    session: AsyncSession, ctx: ServiceContext, data: ExpenseCreate
) -> Expense:
    require(ctx, EXPENSE_WRITE, data.project_id)
    await _same_org(session, ctx, Project, data.project_id)
    await _same_org(session, ctx, CostCode, data.cost_code_id)
    if data.party_id is not None:
        await _same_org(session, ctx, Party, data.party_id)
    expense = Expense(org_id=ctx.org_id, **data.model_dump())
    with ctx.acting():
        session.add(expense)
        await session.flush()
        await documents.create_document(session, ctx, EXPENSE_DOC, expense.id, expense.project_id)
        await session.flush()
    return expense


async def get_expense(
    session: AsyncSession, ctx: ServiceContext, expense_id: uuid.UUID
) -> tuple[Expense, Document]:
    expense = await _get_expense(session, ctx, expense_id, READ)
    return expense, await documents.get_document(session, ctx, EXPENSE_DOC, expense.id)


_REQUIRED = ("expense_date", "cost_code_id", "description", "net", "vat_rate")


async def update_expense(
    session: AsyncSession, ctx: ServiceContext, expense_id: uuid.UUID, data: ExpenseUpdate
) -> Expense:
    expense = await _get_expense(session, ctx, expense_id, EXPENSE_WRITE)
    documents.ensure_editable(await documents.lock_document(session, ctx, EXPENSE_DOC, expense))
    changes = data.model_dump(exclude_unset=True)
    for name in _REQUIRED:
        if name in changes and changes[name] is None:
            changes.pop(name)  # required field: null keeps it
    if changes.get("cost_code_id") is not None:
        await _same_org(session, ctx, CostCode, changes["cost_code_id"])
    if changes.get("party_id") is not None:
        await _same_org(session, ctx, Party, changes["party_id"])
    with ctx.acting():
        for name, value in changes.items():
            setattr(expense, name, value)
        await session.flush()
    session.expire(expense)
    await session.refresh(expense)
    return expense


async def submit_expense(
    session: AsyncSession, ctx: ServiceContext, expense_id: uuid.UUID
) -> Document:
    """Send for approval with the VAT-included amount (amount-limited rules apply)."""
    expense = await _get_expense(session, ctx, expense_id, EXPENSE_WRITE)
    doc = await documents.lock_document(session, ctx, EXPENSE_DOC, expense)
    return await documents.submit(session, ctx, doc, amount=expense_total(expense).gross)


async def list_expenses(
    session: AsyncSession, ctx: ServiceContext, filters: ExpenseFilter, *,
    after: Start | None = None, limit: int = 50,
) -> list[tuple[Expense, Document, datetime]]:  # fmt: skip
    """Expenses with document and change time; newest change first."""
    changed = func.greatest(Expense.updated_at, Document.updated_at).label("changed_at")
    query = (
        select(Expense, Document, changed)
        .join(Document, (Document.entity_id == Expense.id) & (Document.doc_type == EXPENSE_DOC))
        .where(Expense.org_id == ctx.org_id)
    )
    if filters.project_id is not None:
        require(ctx, READ, filters.project_id)
        query = query.where(Expense.project_id == filters.project_id)
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Expense.project_id.in_(projects))
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    if filters.cost_code_id is not None:
        query = query.where(Expense.cost_code_id == filters.cost_code_id)
    if filters.party_id is not None:
        query = query.where(Expense.party_id == filters.party_id)
    if filters.date_from is not None:
        query = query.where(Expense.expense_date >= filters.date_from)
    if filters.date_to is not None:
        query = query.where(Expense.expense_date <= filters.date_to)
    if filters.updated_after is not None:
        query = query.where(changed > filters.updated_after)
    query = query.outerjoin(Party, Party.id == Expense.party_id).outerjoin(
        CostCode, CostCode.id == Expense.cost_code_id
    )
    # The amount shown comes from calc; here the same rounding only finds and orders the rows.
    gross = Expense.net + func.round(Expense.net * Expense.vat_rate, 2)
    columns = {
        "expense_date": ListColumn(Expense.expense_date, "date"),
        "number_series": ListColumn(Document.number),
        "description": ListColumn(Expense.description),
        "cost_code_id": ListColumn(CostCode.name),
        "party_id": ListColumn(Party.name),
        "gross": ListColumn(gross, "money"),
        "status": status_column(Document.status),
    }
    query = list_page(
        query, filters, columns, changed=changed, key=Expense.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip
    return [(e, d, at) for e, d, at in (await session.execute(query)).all()]


# --- finance providers -------------------------------------------------------------------


async def _expense_targets(
    session: AsyncSession, ctx: ServiceContext, *conditions: ColumnElement[bool]
) -> list[PaymentTarget]:
    rows = await session.execute(
        select(Expense, Document)
        .join(Document, (Document.entity_id == Expense.id) & (Document.doc_type == EXPENSE_DOC))
        .where(Expense.org_id == ctx.org_id, Expense.party_id.is_not(None), *conditions)
        .order_by(Expense.expense_date, Expense.id)
    )
    return [
        PaymentTarget(
            kind=PaymentKind.EXPENSE,
            id=e.id,
            contract_id=None,
            project_id=e.project_id,
            party_id=e.party_id,
            due=expense_total(e).gross,
            live=d.status == documents.Status.APPROVED,
            expense_no=d.number,
        )
        for e, d in rows.all()
        if e.party_id is not None
    ]


async def payment_targets(
    session: AsyncSession, ctx: ServiceContext, *, keys: Sequence[tuple[str, uuid.UUID]]
) -> dict[tuple[str, uuid.UUID], PaymentTarget]:
    """Provider `finance.payment_targets`: expenses naming a firm (due = VAT-included amount;
    payable once approved). Unknown, firm-less or other-org ids are left out."""
    ids = [i for k, i in keys if k == PaymentKind.EXPENSE]
    if not ids:
        return {}
    return {(t.kind, t.id): t for t in await _expense_targets(session, ctx, Expense.id.in_(ids))}


async def open_targets(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID, party_id: uuid.UUID
) -> list[PaymentTarget]:
    """Provider `finance.open_targets`: approved expenses of the firm in the project."""
    return await _expense_targets(
        session, ctx, Expense.project_id == project_id, Expense.party_id == party_id,
        Document.status == documents.Status.APPROVED,
    )  # fmt: skip


# --- project cost summary ----------------------------------------------------------------


async def _expense_sources(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> list[CostSource]:
    """Approved expenses: commitment = actual = net; payable only when they name a firm."""
    rows = await session.execute(
        select(Expense, Document)
        .join(Document, (Document.entity_id == Expense.id) & (Document.doc_type == EXPENSE_DOC))
        .where(
            Expense.org_id == ctx.org_id,
            Expense.project_id == project_id,
            Document.status == documents.Status.APPROVED,
        )
        .order_by(Expense.expense_date, Expense.id)
    )
    return [
        CostSource(
            kind=str(PaymentKind.EXPENSE), id=e.id, number=d.number, party_id=e.party_id,
            lines=((e.cost_code_id, SourceLine(money_net, money_net)),),
            payment_keys=((str(PaymentKind.EXPENSE), e.id),) if e.party_id else (),
        )
        for e, d in rows.all()
        for money_net in (expense_total(e).net,)
    ]  # fmt: skip


@dataclass(frozen=True, slots=True)
class SourceTotals:
    source: CostSource
    commitment: Decimal
    actual: Decimal
    paid: Decimal


@dataclass(frozen=True, slots=True)
class ProjectCost:
    project_id: uuid.UUID
    budget_id: uuid.UUID | None
    own: dict[uuid.UUID, CostFigures]  # per cost code, its own amounts only
    rolled: dict[uuid.UUID, CostFigures]  # per cost code with descendants
    unassigned: CostFigures | None  # commitments without cost code
    totals: CostFigures
    sources: list[SourceTotals]
    mismatches: list[Mismatch[uuid.UUID]]  # budget and commitment on different levels


async def project_cost(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID,
    budget_id: uuid.UUID | None = None,
) -> ProjectCost:  # fmt: skip
    """Budget / commitment / actual / forecast / variance per cost code (VAT excluded) and
    paid (VAT included) of the project; formulas in calc.cost. `budget_id`: as if this budget
    of the project were the approved one."""
    require(ctx, READ, project_id)
    await _same_org(session, ctx, Project, project_id)
    budget_id = budget_id or await _current_id(session, ctx.org_id, project_id)
    budget = (
        {x.cost_code_id: x.amount for x in await budget_lines(session, budget_id)}
        if budget_id
        else {}
    )
    sources: list[CostSource] = await _expense_sources(session, ctx, project_id)
    for answer in await gather(session, ctx, "cost.sources", project_id=project_id):
        sources.extend(answer)
    keys = [k for src in sources for k in src.payment_keys]
    paid: dict[tuple[str, uuid.UUID], Decimal] = {}
    for answer in await gather(session, ctx, "cost.paid", keys=keys):
        paid.update(answer)

    lines: dict[uuid.UUID | None, list[SourceLine]] = {}
    code_paid: dict[uuid.UUID | None, Decimal] = {}
    totals: list[SourceTotals] = []
    for src in sources:
        src_paid = sum((paid.get(k, ZERO) for k in src.payment_keys), ZERO)
        shares = split(src_paid, [line.commitment for _, line in src.lines])
        for (code, line), share in zip(src.lines, shares, strict=True):
            lines.setdefault(code, []).append(line)
            code_paid[code] = code_paid.get(code, ZERO) + share
        totals.append(SourceTotals(
            src, budget_total(x.commitment for _, x in src.lines),
            budget_total(x.actual for _, x in src.lines), budget_total([src_paid]),
        ))  # fmt: skip

    codes = set(budget) | {c for c in lines if c is not None}
    own = {
        c: cost_figures(budget.get(c, ZERO), lines.get(c, []), code_paid.get(c, ZERO))
        for c in codes
    }
    unassigned = (
        cost_figures(ZERO, lines[None], code_paid.get(None, ZERO)) if None in lines else None
    )
    parents = await _parents(session, ctx.org_id)
    rolled = rollup_figures(own, parents)
    total = sum(own.values(), unassigned or CostFigures())
    return ProjectCost(project_id, budget_id, own, rolled, unassigned, total, totals,
                       mismatches(own, parents))  # fmt: skip


async def overview(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> list[Metric]:
    """Provider `core.project_overview`; nothing without an approved budget to compare with."""
    if not ctx.can(READ, project_id):
        return []
    cost = await project_cost(session, ctx, project_id)
    if cost.budget_id is None:
        return []
    total = cost.totals
    return [
        money(ctx, project_id, "cost.figure.budget", total.budget),
        money(ctx, project_id, "cost.figure.forecast", total.forecast),
        money(ctx, project_id, "cost.figure.variance", total.variance, alert=total.variance < 0),
    ]

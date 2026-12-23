"""cost HTTP endpoints under /api/v1/cost/ (mounted from the manifest).

Approve / return / cancel / comments / history of budgets are the shared /api/v1/documents
endpoints."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, File, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.cost import CostFigures
from buildowl.core.api.common import (
    MAX_PAGE,
    XLSX_ROUTE,
    ApiError,
    IdempotencyDep,
    Page,
    XlsxColumns,
    list_out,
    page_start,
    require_aware,
    xlsx_response,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.config import max_upload_bytes
from buildowl.core.context import ServiceContext
from buildowl.core.models import CostCode, Document
from buildowl.modules.cost import export, list_export, service, xlsx_import
from buildowl.modules.cost.models import Budget, Expense
from buildowl.modules.cost.schemas import (
    BudgetCreate,
    BudgetDetailOut,
    BudgetFilter,
    BudgetLineOut,
    BudgetListFilter,
    BudgetOut,
    BudgetUpdate,
    CodeRef,
    CostFiguresOut,
    CostRowOut,
    CostSourceOut,
    ExpenseCreate,
    ExpenseDetailOut,
    ExpenseFilter,
    ExpenseOut,
    ExpenseUpdate,
    MismatchOut,
    ProjectCostOut,
    ProjectCostQuery,
    RolledUpOut,
)

router = APIRouter(prefix="/api/v1/cost", tags=["cost"])


def _budget_out(b: Budget, doc: Document, total: Decimal) -> BudgetOut:
    return BudgetOut(
        id=b.id,
        project_id=b.project_id,
        revision_of=b.revision_of,
        description=b.description,
        document_id=doc.id,
        number_series=doc.number,
        status=doc.status,
        total=total,
        changed_at=max(b.updated_at, doc.updated_at),
    )


async def _detail(
    session: AsyncSession, ctx: ServiceContext, st: service.BudgetState
) -> BudgetDetailOut:
    own = {line.cost_code_id: line.amount for line in st.lines}
    return BudgetDetailOut(
        budget=_budget_out(st.budget, st.document, st.total),
        document=await document_out(session, ctx, st.document),
        lines=[BudgetLineOut.model_validate(x, from_attributes=True) for x in st.lines],
        rollup=[
            RolledUpOut(cost_code_id=code, own=own.get(code, Decimal("0.00")), total=total)
            for code, total in st.rollup.items()
        ],
    )


@router.get("/budgets")
async def list_budgets(
    session: SessionDep, ctx: ContextDep, filters: Annotated[BudgetFilter, Query()]
) -> list[BudgetOut]:
    return [_budget_out(b, d, t) for b, d, t in await service.list_budgets(session, ctx, filters)]


@router.post("/budgets", status_code=status.HTTP_201_CREATED)
async def create_budget(
    data: BudgetCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> BudgetDetailOut:
    budget = await service.create_budget(session, ctx, data)
    st = await service.get_budget(session, ctx, budget.id)
    return await idem.remember(201, await _detail(session, ctx, st))


@router.post("/budgets/read-xlsx")
async def read_budget_xlsx(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep,
    file: Annotated[UploadFile, File()],
) -> xlsx_import.BudgetSheet:  # fmt: skip
    """The budget lines found in an Excel file; nothing is saved."""
    data = await file.read(max_upload_bytes() + 1)
    if len(data) > max_upload_bytes():
        raise ApiError(status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large")
    return await xlsx_import.read_budget(session, ctx, project_id, data)


@router.get("/budget")
async def current_budget(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> BudgetDetailOut | None:
    """The project's current (last approved) budget; null when none is approved yet."""
    st = await service.current_budget(session, ctx, project_id)
    return await _detail(session, ctx, st) if st else None


@router.get("/budgets/{budget_id}")
async def get_budget(budget_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> BudgetDetailOut:
    return await _detail(session, ctx, await service.get_budget(session, ctx, budget_id))


@router.patch("/budgets/{budget_id}")
async def update_budget(
    budget_id: uuid.UUID, data: BudgetUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> BudgetDetailOut:  # fmt: skip
    await service.update_budget(session, ctx, budget_id, data)
    st = await service.get_budget(session, ctx, budget_id)
    return await idem.remember(200, await _detail(session, ctx, st))


@router.post("/budgets/{budget_id}/submit")
async def submit_budget(
    budget_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_budget(session, ctx, budget_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


# --- expenses ----------------------------------------------------------------------------


def _expense_out(e: Expense, doc: Document, changed_at: datetime) -> ExpenseOut:
    amount = service.expense_total(e)
    return ExpenseOut(
        id=e.id,
        project_id=e.project_id,
        expense_date=e.expense_date,
        cost_code_id=e.cost_code_id,
        party_id=e.party_id,
        description=e.description,
        net=amount.net,
        vat_rate=e.vat_rate,
        vat=amount.vat,
        gross=amount.gross,
        reference=e.reference,
        document_id=doc.id,
        number_series=doc.number,
        status=doc.status,
        changed_at=changed_at,
    )


async def _expense_detail(
    session: AsyncSession, ctx: ServiceContext, expense_id: uuid.UUID
) -> ExpenseDetailOut:
    expense, doc = await service.get_expense(session, ctx, expense_id)
    return ExpenseDetailOut(
        expense=_expense_out(expense, doc, max(expense.updated_at, doc.updated_at)),
        document=await document_out(session, ctx, doc),
    )


@router.get("/expenses")
async def list_expenses(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[ExpenseFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[ExpenseOut]:
    require_aware(filters.updated_after)
    after = page_start(cursor, filters)
    rows = await service.list_expenses(session, ctx, filters, after=after, limit=limit + 1)
    items = [_expense_out(e, d, at) for e, d, at in rows[:limit]]
    return list_out(items, filters, after, more=len(rows) > limit)


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
async def create_expense(
    data: ExpenseCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> ExpenseDetailOut:
    expense = await service.create_expense(session, ctx, data)
    return await idem.remember(201, await _expense_detail(session, ctx, expense.id))


@router.get("/expenses/{expense_id}")
async def get_expense(
    expense_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> ExpenseDetailOut:
    return await _expense_detail(session, ctx, expense_id)


@router.patch("/expenses/{expense_id}")
async def update_expense(
    expense_id: uuid.UUID, data: ExpenseUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ExpenseDetailOut:  # fmt: skip
    await service.update_expense(session, ctx, expense_id, data)
    return await idem.remember(200, await _expense_detail(session, ctx, expense_id))


@router.post("/expenses/{expense_id}/submit")
async def submit_expense(
    expense_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_expense(session, ctx, expense_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


# --- project cost summary ----------------------------------------------------------------


def _figures(f: CostFigures) -> CostFiguresOut:
    return CostFiguresOut.model_validate(f, from_attributes=True)


async def _codes(session: AsyncSession, ids: list[uuid.UUID]) -> list[CostCode]:
    if not ids:
        return []
    return list(await session.scalars(select(CostCode).where(CostCode.id.in_(ids))))


def _mismatches(cost: service.ProjectCost, codes: Sequence[CostCode]) -> list[MismatchOut]:
    ref = {c.id: CodeRef(code=c.code, name=c.name) for c in codes}
    found = [
        MismatchOut(
            code=ref[m.code].code, name=ref[m.code].name, commitment=m.commitment,
            overlap=m.overlap,
            budget_codes=sorted((ref[c] for c in m.budget_codes), key=lambda r: r.code),
        )
        for m in cost.mismatches
    ]  # fmt: skip
    return sorted(found, key=lambda m: m.code)


@router.get("/budgets/{budget_id}/mismatches")
async def budget_mismatches(
    budget_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> list[MismatchOut]:
    """What the summary would warn about once this budget is the approved one."""
    st = await service.get_budget(session, ctx, budget_id)
    cost = await service.project_cost(session, ctx, st.budget.project_id, budget_id)
    return _mismatches(cost, await _codes(session, list(cost.rolled)))


@router.get("/summary")
async def project_cost(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> ProjectCostOut:
    cost = await service.project_cost(session, ctx, project_id)
    codes = [c for c, _ in export.tree_order(await _codes(session, list(cost.rolled)))]
    return ProjectCostOut(
        project_id=project_id,
        budget_id=cost.budget_id,
        rows=[
            CostRowOut(
                cost_code_id=c.id, parent_id=c.parent_id, code=c.code, name=c.name,
                own=_figures(cost.own.get(c.id, CostFigures())), total=_figures(cost.rolled[c.id]),
            )
            for c in codes
        ],
        unassigned=_figures(cost.unassigned) if cost.unassigned else None,
        totals=_figures(cost.totals),
        sources=[
            CostSourceOut.model_validate({
                "kind": st.source.kind, "id": st.source.id, "number": st.source.number,
                "party_id": st.source.party_id,
                "cost_code_ids": list(dict.fromkeys(c for c, _ in st.source.lines)),
                "commitment": st.commitment, "actual": st.actual, "paid": st.paid,
            })
            for st in cost.sources
        ],
        mismatches=_mismatches(cost, codes),
    )  # fmt: skip


async def project_cost_tool(
    session: AsyncSession, ctx: ServiceContext, query: ProjectCostQuery
) -> ProjectCostOut:
    """Assistant tool `cost.project_cost` (D-133)."""
    return await project_cost(query.project_id, session, ctx)


@router.get("/summary.xlsx", **XLSX_ROUTE)
async def project_cost_xlsx(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep,
    lang: Literal["tr", "en"] = "tr",
) -> Response:  # fmt: skip
    cost = await service.project_cost(session, ctx, project_id)
    data = export.to_xlsx(cost, await _codes(session, list(cost.rolled)), locale=lang)
    return xlsx_response("proje-maliyeti.xlsx", data)


# --- list export (the web list view: columns, text filter, sort) ----------------------


@router.get("/export/budgets.xlsx", **XLSX_ROUTE)
async def export_budgets(
    session: SessionDep, ctx: ContextDep, filters: Annotated[BudgetListFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.budgets_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("butceler.xlsx", data)


@router.get("/export/expenses.xlsx", **XLSX_ROUTE)
async def export_expenses(
    session: SessionDep, ctx: ContextDep, filters: Annotated[ExpenseFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.expenses_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("giderler.xlsx", data)

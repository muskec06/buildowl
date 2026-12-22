"""Budget and expense lists as Excel, as the web list shows them (core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import FETCH, Spec, limited, list_xlsx, names
from buildowl.core.models import CostCode, Party
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.xlsx import Row
from buildowl.modules.cost import service
from buildowl.modules.cost.schemas import BudgetListFilter, ExpenseFilter

BUDGET_COLUMNS: Spec = {
    "number_series": ("list.document_no", "text"),
    "description": ("request.field.description", "text"),
    "revision_of": ("budget.field.kind", "text"),
    "total": ("budget.field.total", "money"),
    "status": ("list.status", "text"),
}
EXPENSE_COLUMNS: Spec = {
    "expense_date": ("expense.field.expense_date", "date"),
    "number_series": ("list.document_no", "text"),
    "description": ("request.field.description", "text"),
    "cost_code_id": ("request.line.cost_code", "text"),
    "party_id": ("quote.field.party", "text"),
    "gross": ("expense.field.gross", "money"),
    "status": ("list.status", "text"),
}


async def budgets_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: BudgetListFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    rows: list[Row] = [
        {
            "number_series": d.number,
            "description": b.description,
            "revision_of": translate(
                "budget.kind.revision" if b.revision_of else "budget.kind.first", lang
            ),
            "total": total,
            "status": translate(f"status.{d.status}", lang),
        }
        for b, d, total in await service.list_budgets(session, ctx, filters)
    ]
    return await list_xlsx(
        "budget.list.title", BUDGET_COLUMNS, rows, columns=columns, lang=lang, view=filters,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip


async def expenses_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: ExpenseFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_expenses(session, ctx, filters, limit=FETCH))
    parties = await names(session, Party, {e.party_id for e, _, _ in found})
    codes = await names(session, CostCode, {e.cost_code_id for e, _, _ in found})
    rows: list[Row] = [
        {
            "expense_date": e.expense_date,
            "number_series": d.number,
            "description": e.description,
            "cost_code_id": codes.get(e.cost_code_id),
            "party_id": parties.get(e.party_id),
            "gross": service.expense_total(e).gross,
            "status": translate(f"status.{d.status}", lang),
        }
        for e, d, _ in found
    ]
    return await list_xlsx(
        "expense.list.title", EXPENSE_COLUMNS, rows, columns=columns, lang=lang,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip

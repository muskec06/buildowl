"""cost request/response models. Everything here needs cost.read (site staff have none)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from buildowl.calc.cost import budget_amount
from buildowl.core.api.documents import DocumentOut
from buildowl.core.listing import ListView


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("numbers must be strings or Decimal, not float")
    return value


Amount = Annotated[Decimal, BeforeValidator(_no_float), AfterValidator(budget_amount)]
Rate = Annotated[
    Decimal, BeforeValidator(_no_float), Field(max_digits=9, decimal_places=6, ge=0, le=1)
]
Positive = Annotated[Amount, Field(gt=0)]
Status = Literal["draft", "pending", "approved", "cancelled"]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class BudgetLineIn(_Input):
    cost_code_id: uuid.UUID
    amount: Amount
    note: Annotated[str, Field(max_length=300)] | None = None


Lines = Annotated[list[BudgetLineIn], Field(min_length=1, max_length=500)]


class BudgetCreate(_Input):
    """A new budget; `revision_of` names the current approved budget it replaces."""

    project_id: uuid.UUID
    revision_of: uuid.UUID | None = None
    description: Annotated[str, Field(max_length=2000)] | None = None
    lines: Lines


class BudgetUpdate(_Input):
    """PATCH a draft; `lines` replaces every line."""

    description: Annotated[str, Field(max_length=2000)] | None = None
    lines: Lines | None = None


class BudgetLineOut(BaseModel):
    id: uuid.UUID
    cost_code_id: uuid.UUID
    amount: Decimal
    note: str | None


class RolledUpOut(BaseModel):
    """A cost code with its own budget and the sum including its descendants."""

    cost_code_id: uuid.UUID
    own: Decimal
    total: Decimal


class BudgetOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    revision_of: uuid.UUID | None
    description: str | None
    document_id: uuid.UUID
    number_series: str | None
    status: str
    total: Decimal
    changed_at: datetime


class BudgetDetailOut(BaseModel):
    budget: BudgetOut
    document: DocumentOut
    lines: list[BudgetLineOut]
    rollup: list[RolledUpOut]


class BudgetFilter(BaseModel):
    project_id: uuid.UUID | None = None
    status: Status | None = None


class BudgetListFilter(BudgetFilter, ListView):
    """The list as the web shows it, for its Excel export."""


# --- expenses ----------------------------------------------------------------------------


class ExpenseCreate(_Input):
    """`net` VAT excluded. Without `party_id` the expense is cost only (not payable here)."""

    project_id: uuid.UUID
    expense_date: date
    cost_code_id: uuid.UUID
    party_id: uuid.UUID | None = None
    description: Annotated[str, Field(min_length=1, max_length=300)]
    net: Positive
    vat_rate: Rate
    reference: Annotated[str, Field(max_length=64)] | None = None


class ExpenseUpdate(_Input):
    """PATCH a draft; null keeps a required field."""

    expense_date: date | None = None
    cost_code_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    description: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    net: Positive | None = None
    vat_rate: Rate | None = None
    reference: Annotated[str, Field(max_length=64)] | None = None


class ExpenseOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    expense_date: date
    cost_code_id: uuid.UUID
    party_id: uuid.UUID | None
    description: str
    net: Decimal
    vat_rate: Decimal
    vat: Decimal
    gross: Decimal
    reference: str | None
    document_id: uuid.UUID
    number_series: str | None
    status: str
    changed_at: datetime


class ExpenseDetailOut(BaseModel):
    expense: ExpenseOut
    document: DocumentOut


class ExpenseFilter(ListView):
    project_id: uuid.UUID | None = None
    status: Status | None = None
    cost_code_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    updated_after: datetime | None = None


# --- project cost summary ----------------------------------------------------------------


class CostFiguresOut(BaseModel):
    """VAT excluded, except `paid` (VAT included)."""

    budget: Decimal
    commitment: Decimal
    actual: Decimal
    remaining: Decimal
    uncommitted: Decimal
    forecast: Decimal
    variance: Decimal
    paid: Decimal


class CostRowOut(BaseModel):
    cost_code_id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str
    own: CostFiguresOut
    total: CostFiguresOut  # with descendants


class CostSourceOut(BaseModel):
    kind: Literal["contract", "purchase_order", "expense"]
    id: uuid.UUID
    number: str | None
    party_id: uuid.UUID | None
    cost_code_ids: list[uuid.UUID | None]
    commitment: Decimal
    actual: Decimal
    paid: Decimal


class CodeRef(BaseModel):
    code: str
    name: str


class MismatchOut(CodeRef):
    """Commitments on a code without budget while `budget_codes` (above or below it) hold unspent
    budget: the forecast may count up to `overlap` twice. A hint; no figure changes."""

    commitment: Decimal
    overlap: Decimal
    budget_codes: list[CodeRef]


class ProjectCostOut(BaseModel):
    """Rows in cost code order (tree: `parent_id`); `unassigned`: commitments without a cost
    code (contract without unit)."""

    project_id: uuid.UUID
    budget_id: uuid.UUID | None
    rows: list[CostRowOut]
    unassigned: CostFiguresOut | None
    totals: CostFiguresOut
    sources: list[CostSourceOut]
    mismatches: list[MismatchOut]


class ProjectCostQuery(BaseModel):
    """Assistant tool input (`cost.project_cost`)."""

    project_id: uuid.UUID

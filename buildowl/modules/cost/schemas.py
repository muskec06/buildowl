"""cost request/response models. Everything here needs cost.read (site staff have none)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from buildowl.calc.cost import budget_amount
from buildowl.core.api.documents import DocumentOut


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("numbers must be strings or Decimal, not float")
    return value


Amount = Annotated[Decimal, BeforeValidator(_no_float), AfterValidator(budget_amount)]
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

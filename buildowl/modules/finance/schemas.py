"""finance pydantic schemas (API input/output). Money is Decimal, never float."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from buildowl.calc import PaymentMethod
from buildowl.core.permissions import AMOUNT


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("amounts must be strings or Decimal, not float")
    return value


Positive = Annotated[
    Decimal, BeforeValidator(_no_float), Field(max_digits=18, decimal_places=2, gt=0)
]
AmountOut = Annotated[Decimal | None, AMOUNT]
TargetKind = Literal["claim", "advance"]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class AllocationIn(_Input):
    """`target_id`: a claim id (kind claim) or a contract id (kind advance)."""

    kind: TargetKind
    target_id: uuid.UUID
    amount: Positive


def _unique_targets(allocations: list[AllocationIn] | None) -> None:
    keys = [(a.kind, a.target_id) for a in allocations or []]
    if len(set(keys)) != len(keys):
        raise ValueError("a target appears twice in the allocations")


class PaymentCreate(_Input):
    project_id: uuid.UUID
    party_id: uuid.UUID
    payment_date: date
    amount: Positive
    method: PaymentMethod
    reference: Annotated[str, Field(max_length=64)] | None = None
    description: str | None = None
    allocations: list[AllocationIn] = []

    @model_validator(mode="after")
    def _check(self) -> PaymentCreate:
        _unique_targets(self.allocations)
        return self


class PaymentUpdate(_Input):
    """Draft change: fields sent are applied; `allocations`, when sent, replace all of them."""

    party_id: uuid.UUID | None = None
    payment_date: date | None = None
    amount: Positive | None = None
    method: PaymentMethod | None = None
    reference: Annotated[str, Field(max_length=64)] | None = None
    description: str | None = None
    allocations: list[AllocationIn] | None = None

    @model_validator(mode="after")
    def _check(self) -> PaymentUpdate:
        for name in ("party_id", "payment_date", "amount", "method", "allocations"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        _unique_targets(self.allocations)
        return self


class PaymentFilter(BaseModel):
    project_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    status: Literal["draft", "pending", "approved", "cancelled"] | None = None
    date_from: date | None = None
    date_to: date | None = None
    updated_after: datetime | None = None


class AllocationOut(BaseModel):
    """`open`: still owed on the target after every live allocation, this one included;
    `exceeds_debt`: that is negative (warning allocation_exceeds_debt)."""

    kind: TargetKind
    target_id: uuid.UUID
    contract_id: uuid.UUID
    amount: AmountOut
    due: AmountOut
    open: AmountOut
    exceeds_debt: bool


class PaymentOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    party_id: uuid.UUID
    payment_date: date
    amount: AmountOut
    method: PaymentMethod
    reference: str | None
    description: str | None
    allocated: AmountOut
    unallocated: AmountOut
    document_id: uuid.UUID
    number_series: str | None  # document number, e.g. ODM-2026-0001
    status: str
    changed_at: datetime

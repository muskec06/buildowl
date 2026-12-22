"""finance pydantic schemas (API input/output). Money is Decimal, never float."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from buildowl.calc import ChequeDirection, ChequeStatus, PaymentKind, PaymentMethod
from buildowl.core.listing import ListView
from buildowl.core.permissions import AMOUNT


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("amounts must be strings or Decimal, not float")
    return value


Positive = Annotated[
    Decimal, BeforeValidator(_no_float), Field(max_digits=18, decimal_places=2, gt=0)
]
AmountOut = Annotated[Decimal | None, AMOUNT]
TargetKind = Literal["claim", "advance", "retention", "purchase_order", "expense"]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class AllocationIn(_Input):
    """`target_id`: a claim id (kind claim), a contract id (kind advance), a retention release
    id (kind retention), a purchase order
    id (kind purchase_order) or an expense id (kind expense)."""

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


class PaymentFilter(ListView):
    project_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    contract_id: uuid.UUID | None = None  # payments with an allocation to this contract
    status: Literal["draft", "pending", "approved", "cancelled"] | None = None
    date_from: date | None = None
    date_to: date | None = None
    updated_after: datetime | None = None


class AllocationOut(BaseModel):
    """`open`: still owed on the target after every live allocation, this one included;
    `exceeds_debt`: that is negative (warning allocation_exceeds_debt)."""

    kind: TargetKind
    target_id: uuid.UUID
    contract_id: uuid.UUID | None
    amount: AmountOut
    due: AmountOut
    open: AmountOut
    exceeds_debt: bool
    contract_no: str | None = None  # labels; None when the owner module is off
    period_end: date | None = None
    claim_no: str | None = None
    order_no: str | None = None
    expense_no: str | None = None


class TargetOut(BaseModel):
    """A payable target for the payment form: `allocated` by other live payments, `open`
    what stays owed after them."""

    kind: TargetKind
    target_id: uuid.UUID
    contract_id: uuid.UUID | None
    contract_no: str
    period_end: date | None
    claim_no: str | None
    order_no: str | None = None
    expense_no: str | None = None
    due: AmountOut
    allocated: AmountOut
    open: AmountOut


class TargetQuery(BaseModel):
    project_id: uuid.UUID
    party_id: uuid.UUID
    payment_id: uuid.UUID | None = None  # the payment being edited (its own share left out)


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


# --- cheques ---------------------------------------------------------------------------


class ChequeCreate(_Input):
    """`payment_id`: the payment (method cheque, same party and amount) this cheque settles."""

    direction: ChequeDirection
    project_id: uuid.UUID | None = None
    bank: Annotated[str, Field(min_length=1, max_length=120)]
    cheque_no: Annotated[str, Field(min_length=1, max_length=32)]
    drawer: Annotated[str, Field(min_length=1, max_length=300)]
    party_id: uuid.UUID
    due_date: date
    amount: Positive
    payment_id: uuid.UUID | None = None
    note: str | None = None


class ChequeMove(_Input):
    """A status change. `on`: the day it happened (default: today, org time zone).
    Endorsing needs `party_id` (who receives it) and may name the `payment_id` it settles."""

    status: ChequeStatus
    on: date | None = None
    party_id: uuid.UUID | None = None
    payment_id: uuid.UUID | None = None
    note: str | None = None


class ChequeFilter(ListView):
    project_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    direction: ChequeDirection | None = None
    status: ChequeStatus | None = None
    due_from: date | None = None
    due_to: date | None = None
    overdue: bool | None = None
    updated_after: datetime | None = None


class ChequeEventOut(BaseModel):
    from_status: ChequeStatus | None
    to_status: ChequeStatus
    on: date
    party_id: uuid.UUID | None
    actor_id: uuid.UUID | None
    note: str | None
    recorded_at: datetime


class ChequeOut(BaseModel):
    id: uuid.UUID
    direction: ChequeDirection
    project_id: uuid.UUID | None
    bank: str
    cheque_no: str
    drawer: str
    party_id: uuid.UUID
    due_date: date
    amount: AmountOut
    status: ChequeStatus
    payment_id: uuid.UUID | None
    note: str | None
    overdue: bool
    next_statuses: list[ChequeStatus]
    changed_at: datetime


# --- cash flow -------------------------------------------------------------------------


class CashFlowQuery(BaseModel):
    project_id: uuid.UUID
    date_from: date | None = None
    date_to: date | None = None


class CashSourceOut(BaseModel):
    """Outflow by what it settles; `other` = not allocated to anything."""

    source: PaymentKind
    paid: AmountOut
    scheduled: AmountOut
    total: AmountOut


class CashMonthOut(BaseModel):
    month: date  # last day of the month
    paid: AmountOut
    scheduled: AmountOut
    total: AmountOut
    cumulative: AmountOut
    sources: list[CashSourceOut]


class CashFlowOut(BaseModel):
    project_id: uuid.UUID
    opening: AmountOut
    months: list[CashMonthOut]
    paid: AmountOut
    scheduled: AmountOut
    total: AmountOut
    open_debt: AmountOut
    sources: list[CashSourceOut]

"""Payment allocation (PROJECT.md section 5 "Payment", section 6 warnings)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from buildowl.calc.contract import PaymentKind
from buildowl.calc.money import ZERO, money


class PaymentMethod(StrEnum):
    CASH = "cash"
    TRANSFER = "transfer"
    CHEQUE = "cheque"


# What a payment may be allocated to.
ALLOCATABLE = (
    PaymentKind.CLAIM,
    PaymentKind.ADVANCE,
    PaymentKind.RETENTION,
    PaymentKind.PURCHASE_ORDER,
    PaymentKind.EXPENSE,
)


@dataclass(frozen=True, slots=True)
class PaymentTarget:
    """Something a payment can settle, as its owner module reports it.

    `due`: VAT-included amount owed (claim: payable; advance: the contract's advance;
    retention: the approved release amount;
    purchase order / expense: its VAT-included total). `live`: payable now (not cancelled;
    an order or expense only once approved). `contract_id`: the contract the target belongs
    to (None: order, expense)."""

    kind: PaymentKind
    id: uuid.UUID
    contract_id: uuid.UUID | None
    project_id: uuid.UUID
    party_id: uuid.UUID
    due: Decimal
    live: bool = True
    # labels for pickers (no calc meaning): contract number, claim period and number
    contract_no: str = ""
    period_end: date | None = None
    claim_no: str | None = None
    order_no: str | None = None  # purchase order document number
    expense_no: str | None = None  # expense document number


def allocated_total(amounts: Iterable[Decimal]) -> Decimal:
    return sum((money(a) for a in amounts), ZERO)


def unallocated(amount: Decimal, allocations: Iterable[Decimal]) -> Decimal:
    """Part of the payment not allocated yet (never negative for a valid payment)."""
    return money(amount) - allocated_total(allocations)


def target_open(due: Decimal, allocated: Iterable[Decimal]) -> Decimal:
    """What is still owed on a target after the given allocations (negative = overpaid)."""
    return money(due) - allocated_total(allocated)

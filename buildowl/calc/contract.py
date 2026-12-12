"""Contract summary and duration status (PROJECT.md section 6)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from buildowl.calc.claim import ClaimResult
from buildowl.calc.money import ZERO, money, ratio


class PaymentKind(StrEnum):
    ADVANCE = "advance"
    CLAIM = "claim"
    BARTER = "barter"
    OTHER = "other"
    PURCHASE_ORDER = "purchase_order"  # an approved purchase order (procurement)
    EXPENSE = "expense"  # an approved expense without contract or order (cost)
    RETENTION = "retention"  # an approved retention release of a contract (contract)


class DurationStatus(StrEnum):
    ONGOING = "ongoing"
    COMPLETED = "completed"
    OVERDUE = "overdue"


@dataclass(frozen=True, slots=True)
class ContractTerms:
    amount: Decimal
    extra_work: Decimal = ZERO
    advance: Decimal = ZERO
    barter_amount: Decimal = ZERO
    end_date: date | None = None


@dataclass(frozen=True, slots=True)
class Payment:
    kind: PaymentKind
    amount: Decimal


@dataclass(frozen=True, slots=True)
class ContractSummary:
    current_amount: Decimal
    total_gross: Decimal
    remaining: Decimal
    completion: Decimal
    total_retention: Decimal
    total_overhead: Decimal
    total_stamp: Decimal
    total_other: Decimal
    other_deductions: Decimal
    advance_paid: Decimal
    advance_offset: Decimal
    remaining_advance: Decimal
    barter_deducted: Decimal
    remaining_barter: Decimal
    total_payable: Decimal
    claim_payments: Decimal
    remaining_debt: Decimal
    duration_status: DurationStatus | None


def _sum(values: Iterable[Decimal]) -> Decimal:
    return sum(values, ZERO)


def duration_status(
    end_date: date | None, remaining: Decimal, today: date
) -> DurationStatus | None:
    if end_date is None:
        return None
    if end_date < today:
        return DurationStatus.OVERDUE if remaining > 0 else DurationStatus.COMPLETED
    return DurationStatus.ONGOING


def summarize_contract(
    terms: ContractTerms,
    claims: Sequence[ClaimResult],
    payments: Sequence[Payment],
    today: date,
) -> ContractSummary:
    current = money(terms.amount) + money(terms.extra_work)
    total_gross = _sum(c.gross for c in claims)
    remaining = current - total_gross
    total_stamp = _sum(c.stamp for c in claims)
    total_other = _sum(c.other for c in claims)
    advance_paid = _sum(money(p.amount) for p in payments if p.kind is PaymentKind.ADVANCE)
    advance_offset = _sum(c.advance_offset for c in claims)
    barter_deducted = _sum(c.barter for c in claims)
    total_payable = _sum(c.payable for c in claims)
    claim_payments = _sum(money(p.amount) for p in payments if p.kind is PaymentKind.CLAIM)
    return ContractSummary(
        current_amount=current,
        total_gross=total_gross,
        remaining=remaining,
        completion=ratio(total_gross, current) if current > 0 else Decimal(0),
        total_retention=_sum(c.retention for c in claims),
        total_overhead=_sum(c.overhead for c in claims),
        total_stamp=total_stamp,
        total_other=total_other,
        other_deductions=total_stamp + total_other,
        advance_paid=advance_paid,
        advance_offset=advance_offset,
        remaining_advance=advance_paid - advance_offset,
        barter_deducted=barter_deducted,
        remaining_barter=money(terms.barter_amount) - barter_deducted,
        total_payable=total_payable,
        claim_payments=claim_payments,
        remaining_debt=total_payable - claim_payments,
        duration_status=duration_status(terms.end_date, remaining, today),
    )


SUMMED_FIELDS = (
    "current_amount", "total_gross", "remaining", "total_retention", "total_overhead",
    "total_stamp", "total_other", "other_deductions", "advance_paid", "advance_offset",
    "remaining_advance", "barter_deducted", "remaining_barter", "total_payable",
    "claim_payments", "remaining_debt",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class SummaryTotals:
    """Sum of several contract summaries (project, unit or party level)."""

    contracts: int
    current_amount: Decimal
    total_gross: Decimal
    remaining: Decimal
    completion: Decimal
    total_retention: Decimal
    total_overhead: Decimal
    total_stamp: Decimal
    total_other: Decimal
    other_deductions: Decimal
    advance_paid: Decimal
    advance_offset: Decimal
    remaining_advance: Decimal
    barter_deducted: Decimal
    remaining_barter: Decimal
    total_payable: Decimal
    claim_payments: Decimal
    remaining_debt: Decimal
    overdue: int


def total_summaries(summaries: Sequence[ContractSummary]) -> SummaryTotals:
    """Field-wise sums; completion = Σ gross / Σ current amount (Excel's total row)."""
    sums = {f: _sum(getattr(s, f) for s in summaries) for f in SUMMED_FIELDS}
    current, gross = sums["current_amount"], sums["total_gross"]
    return SummaryTotals(
        contracts=len(summaries),
        completion=ratio(gross, current) if current > 0 else Decimal(0),
        overdue=sum(1 for s in summaries if s.duration_status is DurationStatus.OVERDUE),
        **sums,
    )

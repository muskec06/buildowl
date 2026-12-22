"""End of a contract: extra work, retention release and the final account (D-127).

    current amount      = amount + extra work on the contract + Σ approved extra work orders
    releasable          = Σ retention of approved claims − Σ live retention releases
    final account       = the contract summary on the account date, plus
        retention_held  = Σ retention − Σ approved releases
        release_debt    = Σ approved releases − Σ retention payments
        balance         = remaining claim debt + release debt (what is still owed)
Notes are codes (UI text from i18n): advance not offset, barter left, claims over amount,
nothing billed. Money: Decimal, 2 places, ROUND_HALF_UP (calc.money)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from buildowl.calc.contract import ContractSummary
from buildowl.calc.money import ZERO, money


class FinalNote(StrEnum):
    ADVANCE_OPEN = "advance_open"
    BARTER_OPEN = "barter_open"
    CLAIMS_EXCEED_CONTRACT = "claims_exceed_contract"
    NOTHING_BILLED = "nothing_billed"


def total_extra_work(base: Decimal, orders: Iterable[Decimal]) -> Decimal:
    """Extra work of a contract: its own field plus its approved extra work orders."""
    return money(base) + sum((money(o) for o in orders), ZERO)


def releasable(retention: Iterable[Decimal], releases: Iterable[Decimal]) -> Decimal:
    """Retention still held that a new release may return (never negative)."""
    return max(retention_balance(retention, releases), ZERO)


def retention_balance(retention: Iterable[Decimal], releases: Iterable[Decimal]) -> Decimal:
    """Retention withheld minus releases; negative = more returned than withheld."""
    return sum((money(r) for r in retention), ZERO) - sum((money(r) for r in releases), ZERO)


@dataclass(frozen=True, slots=True)
class FinalAccount:
    current_amount: Decimal
    total_gross: Decimal
    unbilled: Decimal
    total_retention: Decimal
    retention_released: Decimal
    retention_held: Decimal
    remaining_advance: Decimal
    remaining_barter: Decimal
    total_payable: Decimal
    claim_payments: Decimal
    remaining_debt: Decimal
    release_payments: Decimal
    release_debt: Decimal
    balance: Decimal
    notes: tuple[FinalNote, ...]


def final_account(
    summary: ContractSummary, released: Decimal, release_payments: Decimal
) -> FinalAccount:
    released = money(released)
    paid = money(release_payments)
    notes: list[FinalNote] = []
    if summary.total_gross == 0:
        notes.append(FinalNote.NOTHING_BILLED)
    if summary.total_gross > summary.current_amount:
        notes.append(FinalNote.CLAIMS_EXCEED_CONTRACT)
    if summary.remaining_advance != 0:
        notes.append(FinalNote.ADVANCE_OPEN)
    if summary.remaining_barter != 0:
        notes.append(FinalNote.BARTER_OPEN)
    release_debt = released - paid
    return FinalAccount(
        current_amount=summary.current_amount,
        total_gross=summary.total_gross,
        unbilled=summary.remaining,
        total_retention=summary.total_retention,
        retention_released=released,
        retention_held=summary.total_retention - released,
        remaining_advance=summary.remaining_advance,
        remaining_barter=summary.remaining_barter,
        total_payable=summary.total_payable,
        claim_payments=summary.claim_payments,
        remaining_debt=summary.remaining_debt,
        release_payments=paid,
        release_debt=release_debt,
        balance=summary.remaining_debt + release_debt,
        notes=tuple(notes),
    )

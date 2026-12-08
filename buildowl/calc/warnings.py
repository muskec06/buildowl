"""Consistency warnings (PROJECT.md section 6). Codes only; UI text comes from i18n."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from buildowl.calc.contract import ContractSummary, ContractTerms
from buildowl.calc.money import money


class WarningCode(StrEnum):
    CLAIMS_EXCEED_CONTRACT = "claims_exceed_contract"
    ADVANCE_PAID_EXCEEDS_CONTRACT_ADVANCE = "advance_paid_exceeds_contract_advance"
    ADVANCE_OFFSET_EXCEEDS_PAID = "advance_offset_exceeds_paid"
    BARTER_EXCEEDS_AMOUNT = "barter_exceeds_amount"
    ALLOCATION_EXCEEDS_DEBT = "allocation_exceeds_debt"
    CHEQUE_OVERDUE = "cheque_overdue"


def contract_warnings(terms: ContractTerms, summary: ContractSummary) -> list[WarningCode]:
    """All contract-level warnings, in Excel's priority order (Excel shows only the first)."""
    result: list[WarningCode] = []
    if summary.total_gross > summary.current_amount:
        result.append(WarningCode.CLAIMS_EXCEED_CONTRACT)
    if summary.advance_paid > money(terms.advance):
        result.append(WarningCode.ADVANCE_PAID_EXCEEDS_CONTRACT_ADVANCE)
    if summary.advance_offset > summary.advance_paid:
        result.append(WarningCode.ADVANCE_OFFSET_EXCEEDS_PAID)
    if summary.barter_deducted > money(terms.barter_amount):
        result.append(WarningCode.BARTER_EXCEEDS_AMOUNT)
    return result


def allocation_exceeds_debt(allocated: Decimal, debt: Decimal) -> bool:
    return money(allocated) > money(debt)


def cheque_overdue(due_date: date, today: date, *, settled: bool) -> bool:
    return not settled and due_date < today

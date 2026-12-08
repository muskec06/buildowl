from datetime import date
from decimal import Decimal

import pytest

from buildowl.calc import (
    ClaimRates,
    ContractTerms,
    DurationStatus,
    Payment,
    PaymentKind,
    WarningCode,
    allocation_exceeds_debt,
    calculate_claim,
    cheque_overdue,
    contract_warnings,
    duration_status,
    summarize_contract,
)

D = Decimal
TODAY = date(2026, 12, 8)


def test_summary() -> None:
    terms = ContractTerms(
        amount=D("10000.00"),
        extra_work=D("1000.00"),
        advance=D("1000.00"),
        barter_amount=D("500.00"),
        end_date=date(2027, 1, 1),
    )
    rates = ClaimRates(advance=D("0.1"))
    claims = [
        calculate_claim(D("2000.00"), rates, barter=D("100.00"), other=D("10.00")),
        calculate_claim(D("3000.00"), rates),
    ]
    payments = [
        Payment(PaymentKind.ADVANCE, D("1000.00")),
        Payment(PaymentKind.CLAIM, D("2000.00")),
        Payment(PaymentKind.OTHER, D("99.00")),
    ]
    s = summarize_contract(terms, claims, payments, TODAY)
    assert s.current_amount == D("11000.00")
    assert s.total_gross == D("5000.00")
    assert s.remaining == D("6000.00")
    assert s.completion == D("5000") / D("11000")
    assert s.advance_paid == D("1000.00")
    assert s.advance_offset == D("500.00")
    assert s.remaining_advance == D("500.00")
    assert s.remaining_barter == D("400.00")
    assert s.other_deductions == s.total_stamp + D("10.00")
    assert s.remaining_debt == sum(c.payable for c in claims) - D("2000.00")
    assert s.duration_status is DurationStatus.ONGOING
    assert contract_warnings(terms, s) == []


def test_zero_contract_completion() -> None:
    s = summarize_contract(ContractTerms(amount=D("0")), [], [], TODAY)
    assert s.completion == 0
    assert s.duration_status is None


@pytest.mark.parametrize(
    ("end", "remaining", "expected"),
    [
        (date(2026, 12, 7), D("1"), DurationStatus.OVERDUE),
        (date(2026, 12, 7), D("0"), DurationStatus.COMPLETED),
        (date(2026, 12, 8), D("1"), DurationStatus.ONGOING),  # today is not past
    ],
)
def test_duration_status(end: date, remaining: Decimal, expected: DurationStatus) -> None:
    assert duration_status(end, remaining, TODAY) is expected


def test_all_contract_warnings() -> None:
    terms = ContractTerms(amount=D("100.00"), advance=D("10.00"), barter_amount=D("5.00"))
    claims = [calculate_claim(D("200.00"), ClaimRates(advance=D("0.5")), barter=D("6.00"))]
    s = summarize_contract(terms, claims, [Payment(PaymentKind.ADVANCE, D("20.00"))], TODAY)
    assert contract_warnings(terms, s) == [
        WarningCode.CLAIMS_EXCEED_CONTRACT,
        WarningCode.ADVANCE_PAID_EXCEEDS_CONTRACT_ADVANCE,
        WarningCode.ADVANCE_OFFSET_EXCEEDS_PAID,
        WarningCode.BARTER_EXCEEDS_AMOUNT,
    ]


def test_allocation_and_cheque_warnings() -> None:
    assert allocation_exceeds_debt(D("10.01"), D("10.00"))
    assert not allocation_exceeds_debt(D("10.00"), D("10.00"))
    assert cheque_overdue(date(2026, 12, 7), TODAY, settled=False)
    assert not cheque_overdue(date(2026, 12, 7), TODAY, settled=True)
    assert not cheque_overdue(TODAY, TODAY, settled=False)

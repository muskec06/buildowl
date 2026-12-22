from datetime import date
from decimal import Decimal

from buildowl.calc import ClaimRates, ContractTerms, Payment, PaymentKind, calculate_claim
from buildowl.calc import summarize_contract as summarize
from buildowl.calc.closeout import (
    FinalNote,
    final_account,
    releasable,
    retention_balance,
    total_extra_work,
)

D = Decimal


def test_extra_work_and_releasable() -> None:
    assert total_extra_work(D("1000"), [D("250.5"), D("-50")]) == D("1200.50")
    assert releasable([D("500.00"), D("250.00")], [D("300.00")]) == D("450.00")
    assert releasable([D("100.00")], [D("100.00"), D("1")]) == D("0")


def test_final_account_by_hand() -> None:
    # Contract 100 000 + 20 000 extra work, advance 10 000 (rate 10 / 120 → 1/12).
    rates = ClaimRates(retention=D("0.05"), overhead=D("0"), stamp=D("0"), vat=D("0.20"),
                       withholding=D("0"), advance=D("10000") / D("120000"))  # fmt: skip
    claims = [calculate_claim(D("60000"), rates), calculate_claim(D("60000"), rates)]
    terms = ContractTerms(amount=D("100000"), extra_work=D("20000"), advance=D("10000"))
    payments = [Payment(PaymentKind.ADVANCE, D("10000")), Payment(PaymentKind.CLAIM, D("100000"))]
    summary = summarize(terms, claims, payments, date(2027, 1, 1))
    # Each claim: retention 3 000, advance offset 5 000, net 52 000, VAT 12 000 → 64 000.
    assert summary.total_retention == D("6000.00") and summary.total_payable == D("128000.00")
    final = final_account(summary, released=D("6000.00"), release_payments=D("2000.00"))
    assert final.unbilled == D("0.00") and final.remaining_advance == D("0.00")
    assert final.retention_held == D("0.00")
    assert final.remaining_debt == D("28000.00")  # 128 000 − 100 000
    assert final.release_debt == D("4000.00")
    assert final.balance == D("32000.00")
    assert final.notes == ()


def test_final_account_notes() -> None:
    terms = ContractTerms(amount=D("1000"), advance=D("100"), barter_amount=D("50"))
    summary = summarize(terms, [], [Payment(PaymentKind.ADVANCE, D("100"))], date(2027, 1, 1))
    final = final_account(summary, D("0"), D("0"))
    assert final.notes == (FinalNote.NOTHING_BILLED, FinalNote.ADVANCE_OPEN, FinalNote.BARTER_OPEN)
    assert final.unbilled == D("1000.00")


def test_retention_balance_shows_what_releasable_hides() -> None:
    held, released = [Decimal("100.00"), Decimal("50.00")], [Decimal("150.01")]
    assert retention_balance(held, released) == Decimal("-0.01")
    assert releasable(held, released) == Decimal("0")

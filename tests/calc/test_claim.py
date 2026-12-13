from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from buildowl.calc import ClaimOverrides, ClaimRates, advance_rate, calculate_claim

D = Decimal


def test_claim_with_default_rates() -> None:
    r = calculate_claim(D("100000.00"), ClaimRates(advance=D("0.1")), barter=D("1000.00"))
    assert r.retention == D("5000.00")
    assert r.overhead == D("500.00")
    assert r.advance_offset == D("10000.00")
    assert r.stamp == D("948.00")
    assert r.total_deductions == D("17448.00")
    assert r.net == D("82552.00")
    assert r.vat == D("20000.00")
    assert r.withholding == D("0.00")
    assert r.payable == D("102552.00")


def test_withholding_uses_effective_vat() -> None:
    rates = ClaimRates(withholding=D("0.4"))
    r = calculate_claim(D("1000.00"), rates, overrides=ClaimOverrides(vat=D("150.00")))
    assert r.vat == D("150.00")
    assert r.withholding == D("60.00")
    assert r.payable == r.net + D("150.00") - D("60.00")


def test_manual_value_overrides_calculated() -> None:
    r = calculate_claim(D("1000.00"), ClaimRates(), overrides=ClaimOverrides(retention=D("0.00")))
    assert r.retention == D("0.00")
    assert r.overhead == D("5.00")


def test_advance_rate_uses_contract_amount() -> None:
    assert advance_rate(D("6100"), D("0")) == 0
    assert advance_rate(D("1000"), D("10000")) == D("0.1")


money_st = st.decimals(min_value=0, max_value=10**11, places=2, allow_nan=False)
rate_st = st.decimals(min_value=0, max_value=1, places=5, allow_nan=False)


@given(
    gross=money_st,
    retention=rate_st,
    overhead=rate_st,
    advance=rate_st,
    stamp=rate_st,
    vat=rate_st,
    withholding=rate_st,
    barter=money_st,
    other=money_st,
)
def test_claim_invariants(
    gross: Decimal,
    retention: Decimal,
    overhead: Decimal,
    advance: Decimal,
    stamp: Decimal,
    vat: Decimal,
    withholding: Decimal,
    barter: Decimal,
    other: Decimal,
) -> None:
    rates = ClaimRates(retention, overhead, advance, stamp, vat, withholding)
    r = calculate_claim(gross, rates, barter=barter, other=other)
    parts = (r.retention, r.overhead, r.advance_offset, r.barter, r.stamp, r.other)
    assert sum(parts) == r.total_deductions
    assert r.total_deductions + r.net == r.gross
    assert r.payable == r.net + r.vat - r.withholding
    for value in (*parts, r.net, r.vat, r.withholding, r.payable):
        assert value == value.quantize(D("0.01"))


def test_explanation_steps_add_up_to_payable() -> None:
    from buildowl.calc import explain_claim, explained_total

    rates = ClaimRates(advance=Decimal("0.10"), withholding=Decimal("0.5"))
    result = calculate_claim(Decimal("100000.00"), rates, barter=Decimal("2500.00"),
                             overrides=ClaimOverrides(stamp=Decimal("900.00")))  # fmt: skip
    lines = explain_claim(result, rates)
    by_key = {line.key: line for line in lines}
    assert lines[0].key == "gross" and lines[-1].key == "payable"
    assert explained_total(lines) == result.payable
    assert (by_key["retention"].rate, by_key["retention"].source) == (Decimal("0.05"), "rate")
    assert (by_key["stamp"].rate, by_key["stamp"].source) == (None, "entered")  # manual value
    assert (by_key["withholding"].base, by_key["barter"].source) == ("vat", "entered")
    assert by_key["net"].sign == 0 and by_key["net"].amount == result.net

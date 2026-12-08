from decimal import Decimal

import pytest

from buildowl.calc.money import money, percent_of, ratio, round_money, to_decimal


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.005", "0.01"),
        ("0.004999", "0.00"),
        ("2.675", "2.68"),  # float would give 2.67
        ("-0.005", "-0.01"),  # half away from zero, like Excel ROUND
        ("1.125", "1.13"),
        ("1.135", "1.14"),
    ],
)
def test_round_half_up(value: str, expected: str) -> None:
    assert round_money(Decimal(value)) == Decimal(expected)


@pytest.mark.parametrize("bad", [1.5, True, None])
def test_floats_and_non_numbers_rejected(bad: object) -> None:
    with pytest.raises(TypeError):
        to_decimal(bad)  # type: ignore[arg-type]


def test_non_finite_rejected() -> None:
    with pytest.raises(ValueError):
        to_decimal(Decimal("NaN"))


def test_money_requires_two_places() -> None:
    assert money("10") == Decimal("10.00")
    assert money(Decimal("10.10")) == Decimal("10.10")
    with pytest.raises(ValueError):
        money("10.001")


def test_percent_of_rounds_exact_product() -> None:
    assert percent_of(Decimal("100.10"), Decimal("0.005")) == Decimal("0.50")  # 0.5005
    assert percent_of(Decimal("1000.00"), Decimal("0.00948")) == Decimal("9.48")


def test_ratio_zero_denominator() -> None:
    assert ratio(5, 0) == 0
    assert ratio(Decimal(1), Decimal(4)) == Decimal("0.25")

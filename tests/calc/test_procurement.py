from __future__ import annotations

from decimal import Decimal as D

import pytest

from buildowl.calc import (
    cheapest,
    delivery_fits,
    exceeds_request,
    line_amount,
    open_quantity,
    quantity_total,
    quote_total,
)
from buildowl.calc.procurement import LineAmount, quantity, unit_price


def test_line_amount_rounds_net_then_vat_half_up() -> None:
    # 2.5 × 10.0050 = 25.0125 -> 25.01 ; VAT 20 % of 25.01 = 5.002 -> 5.00
    assert line_amount(D("2.5"), D("10.0050"), D("0.20")) == LineAmount(
        D("25.01"), D("5.00"), D("25.01") + D("5.00")
    )
    # 3 × 0.0050 = 0.015 -> 0.02 (half up) ; 1 % VAT of 0.02 = 0.0002 -> 0.00
    assert line_amount(D(3), D("0.0050"), D("0.01")).net == D("0.02")
    assert line_amount(D("1.125"), D("40"), D("0.18")) == LineAmount(
        D("45.00"), D("8.10"), D("53.10")
    )


def test_total_adds_rounded_lines() -> None:
    lines = [line_amount(D(1), D("0.005"), D("0.20")), line_amount(D(1), D("0.005"), D("0.20"))]
    assert quote_total(lines) == LineAmount(D("0.02"), D("0.00"), D("0.02"))  # not round(0.010)
    assert quote_total([]) == LineAmount(D("0.00"), D("0.00"), D("0.00"))


def test_cheapest_ties_and_missing() -> None:
    assert cheapest({"a": D("10.00"), "b": D("9.99"), "c": None}) == {"b"}
    assert cheapest({"a": D("5"), "b": D("5.00")}) == {"a", "b"}
    assert cheapest({"a": None}) == frozenset()


def test_input_rules() -> None:
    assert quantity("1.125") == D("1.125")
    with pytest.raises(ValueError):
        quantity("1.0001")
    with pytest.raises(ValueError):
        quantity(0)
    assert unit_price("0.0001") == D("0.0001")
    with pytest.raises(ValueError):
        unit_price("1.00001")
    with pytest.raises(ValueError):
        unit_price(-1)
    with pytest.raises(TypeError):
        quantity(1.5)  # type: ignore[arg-type]


def test_delivery_quantities() -> None:
    ordered = D("10.000")
    assert open_quantity(ordered, [D("2.5"), D("3")]) == D("4.500")
    assert delivery_fits(ordered, [D("6")], D("4"))
    assert not delivery_fits(ordered, [D("6")], D("4.001"))
    assert quantity_total([]) == 0
    assert exceeds_request(D("5"), [D("3"), D("2.001")])
    assert not exceeds_request(D("5"), [D("3"), D("2")])

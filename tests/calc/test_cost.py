from decimal import Decimal

import pytest

from buildowl.calc.cost import budget_amount, budget_total, rollup


def test_budget_amount() -> None:
    assert budget_amount("1500.5") == Decimal("1500.50")
    assert budget_amount(0) == Decimal("0.00")
    with pytest.raises(ValueError):
        budget_amount("1.005")
    with pytest.raises(ValueError):
        budget_amount("-1")


def test_budget_total() -> None:
    assert budget_total([Decimal("0.10"), Decimal("0.20")]) == Decimal("0.30")
    assert budget_total([]) == Decimal("0.00")


def test_rollup() -> None:
    parents = {"root": None, "a": "root", "a1": "a", "b": "root", "other": None}
    got = rollup({"a1": Decimal("10.00"), "a": Decimal("5.00"), "b": Decimal("2.50")}, parents)
    assert got == {"a1": Decimal("10.00"), "a": Decimal("15.00"), "b": Decimal("2.50"),
                   "root": Decimal("17.50")}  # fmt: skip
    with pytest.raises(ValueError):
        rollup({"x": Decimal(1)}, {"x": "y", "y": "x"})

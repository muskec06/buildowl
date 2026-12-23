from decimal import Decimal

import pytest

from buildowl.calc.cost import (
    CostFigures,
    SourceLine,
    budget_amount,
    budget_total,
    cost_figures,
    expense_amount,
    mismatches,
    remaining_commitment,
    rollup,
    rollup_figures,
    split,
)

D = Decimal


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


def test_expense_amount() -> None:
    got = expense_amount("1000.05", "0.20")
    assert (got.net, got.vat, got.gross) == (Decimal("1000.05"), Decimal("200.01"),
                                             Decimal("1200.06"))  # fmt: skip
    assert expense_amount("10", "0").gross == Decimal("10.00")


def test_remaining_commitment() -> None:
    assert remaining_commitment(D("100"), D("30")) == D("70.00")
    assert remaining_commitment(D("100"), D("130")) == D("0.00")


def test_cost_figures() -> None:
    # contract 1000 claimed 300; order 500 delivered 600 (more than ordered is actual)
    got = cost_figures(D("2000"), [SourceLine(D("1000"), D("300")),
                                   SourceLine(D("500"), D("600"))], D("120"))  # fmt: skip
    assert got == CostFigures(
        budget=D("2000.00"),
        commitment=D("1500.00"),
        actual=D("900.00"),
        remaining=D("700.00"),
        uncommitted=D("500.00"),
        forecast=D("2100.00"),
        variance=D("-100.00"),
        paid=D("120.00"),
    )
    over = cost_figures(D("100"), [SourceLine(D("150"), D("0"))], D(0))
    assert (over.uncommitted, over.forecast, over.variance) == (D("0.00"), D("150.00"),
                                                               D("-50.00"))  # fmt: skip
    empty = cost_figures(D("80"), [], D(0))
    assert (empty.forecast, empty.variance) == (D("80.00"), D("0.00"))


def test_rollup_figures_adds_children() -> None:
    a = cost_figures(D("100"), [SourceLine(D("150"), D("0"))], D(0))  # variance -50
    b = cost_figures(D("100"), [], D(0))  # variance 0, uncommitted 100
    got = rollup_figures({"a": a, "b": b}, {"r": None, "a": "r", "b": "r"})
    assert got["r"].variance == D("-50.00") and got["r"].uncommitted == D("100.00")
    assert got["a"] == a


def test_mismatches() -> None:
    parents = {"r": None, "a": "r", "b": "r", "x": None}

    def line(amount: str) -> list[SourceLine]:
        return [SourceLine(D(amount), D(0))]

    # Contract on the parent, budget on the sub-codes: the whole contract is counted twice.
    own = {
        "r": cost_figures(D(0), line("120"), D(0)),
        "a": cost_figures(D("100"), [], D(0)),
        "b": cost_figures(D("50"), line("10"), D(0)),
        "x": cost_figures(D("500"), [], D(0)),  # not related
    }
    [got] = mismatches(own, parents)
    assert (got.code, got.commitment, got.overlap) == ("r", D("120.00"), D("120.00"))
    assert got.budget_codes == ("a", "b")
    # The reverse; the same budget is not matched twice.
    own = {
        "r": cost_figures(D("100"), [], D(0)),
        "a": cost_figures(D(0), line("80"), D(0)),
        "b": cost_figures(D(0), line("80"), D(0)),
    }
    assert [(m.code, m.overlap) for m in mismatches(own, parents)] == [
        ("a", D("80.00")),
        ("b", D("20.00")),
    ]
    # Same code, a real overrun, siblings, or nothing left of the budget: no hint.
    own = {
        "a": cost_figures(D("100"), line("150"), D(0)),
        "b": cost_figures(D(0), line("40"), D(0)),
        "r": cost_figures(D("30"), line("30"), D(0)),
    }
    assert mismatches(own, parents) == []


def test_split() -> None:
    assert split(D("100"), [D(1), D(1), D(1)]) == [D("33.34"), D("33.33"), D("33.33")]
    assert split(D("10"), [D(0), D(0)]) == [D("5.00"), D("5.00")]
    assert sum(split(D("1234.57"), [D("3"), D("7"), D("11.5")])) == D("1234.57")
    assert split(D("5"), []) == []

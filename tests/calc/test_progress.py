from decimal import Decimal as D

import pytest

from buildowl.calc.progress import (
    WeightedItem,
    completion,
    entered_percent,
    entered_quantity,
    physical_progress,
)


def test_completion_from_quantity_rounds_half_up_and_caps() -> None:
    assert completion(quantity=D("1"), planned=D("3")) == D("33.33")
    assert completion(quantity=D("2"), planned=D("3")) == D("66.67")
    assert completion(quantity=D("0.005"), planned=D("1")) == D("0.50")
    assert completion(quantity=D("120"), planned=D("100")) == D("100.00")
    assert completion(quantity=D("0"), planned=D("10")) == D("0.00")


def test_completion_from_percent() -> None:
    assert completion(pct=D("42.5")) == D("42.50")
    with pytest.raises(ValueError):
        completion(pct=D("100.01"))
    with pytest.raises(ValueError):
        completion(pct=D("12.345"))


def test_completion_needs_exactly_one_value_and_a_plan() -> None:
    with pytest.raises(ValueError):
        completion()
    with pytest.raises(ValueError):
        completion(quantity=D("1"), pct=D("1"))
    with pytest.raises(ValueError):
        completion(quantity=D("1"), planned=None)
    with pytest.raises(ValueError):
        completion(quantity=D("1"), planned=D("0"))


def test_entered_values_are_never_rounded_silently() -> None:
    assert entered_quantity("12.5") == D("12.500")
    assert entered_percent(7) == D("7.00")
    with pytest.raises(ValueError):
        entered_quantity("1.0005")
    with pytest.raises(ValueError):
        entered_quantity("-1")
    with pytest.raises(TypeError):
        entered_percent(1.5)  # type: ignore[arg-type]


def test_physical_progress_weighted() -> None:
    items = [
        WeightedItem(D("0.6"), D("50")),
        WeightedItem(D("0.3"), D("100")),
        WeightedItem(D("0.1"), D("0")),
        WeightedItem(None, D("100")),  # no weight: ignored when others have one
    ]
    assert physical_progress(items) == D("60.00")
    # weights need not add up to 1
    assert physical_progress([WeightedItem(D("2"), D("10")), WeightedItem(D("1"), D("40"))]) == D(
        "20.00"
    )


def test_physical_progress_equal_weights_and_empty() -> None:
    assert physical_progress([]) == D("0.00")
    items = [WeightedItem(None, D("100")), WeightedItem(None, D("0")), WeightedItem(None, D("0"))]
    assert physical_progress(items) == D("33.33")

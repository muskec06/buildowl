from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest

from buildowl.calc.supplier import (
    OrderDelivery,
    average,
    criterion_averages,
    days_late,
    delivery_record,
    evaluation_average,
    overall_average,
    score,
)

TODAY = date(2026, 12, 11)


def test_scores_and_averages() -> None:
    assert score(5) == 5
    for bad in (0, 6, True, 4.5):
        with pytest.raises(ValueError):
            score(bad)
    assert average([]) is None
    assert average([4, 5, 5]) == D("4.67")  # 4.666… half up
    assert average([1, 2]) == D("1.50")
    assert evaluation_average({"quality": 4, "time": 3}) == D("3.50")
    evals = [{"quality": 5, "time": 2, "price": 4}, {"quality": 4, "time": 4}]
    assert criterion_averages(evals, ["quality", "time", "price", "communication"]) == {
        "quality": D("4.50"), "time": D("3.00"), "price": D("4.00"), "communication": None,
    }  # fmt: skip
    # (11/3 + 4) / 2 = 3.8333… -> 3.83 (rounded once, not 3.67 + 4.00)
    assert overall_average(evals) == D("3.83")
    assert overall_average([]) is None


def test_delivery_timeliness() -> None:
    def order(due: date | None, last: date | None, complete: bool) -> OrderDelivery:
        return OrderDelivery("o", None, due, last, complete)

    assert days_late(order(None, None, False), TODAY) is None
    assert days_late(order(date(2026, 12, 1), date(2026, 12, 4), True), TODAY) == 3
    assert days_late(order(date(2026, 12, 5), date(2026, 12, 4), True), TODAY) == 0
    assert days_late(order(date(2026, 12, 20), None, False), TODAY) == 0  # not yet due
    assert days_late(order(date(2026, 12, 1), date(2026, 12, 2), False), TODAY) == 10  # still open
    rec = delivery_record(
        [order(date(2026, 12, 1), date(2026, 12, 4), True), order(date(2026, 12, 1), None, False),
         order(date(2026, 12, 20), None, False), order(None, None, True)],
        TODAY,
    )  # fmt: skip
    assert (rec.orders, rec.late, rec.on_time, rec.average_delay) == (3, 2, 1, D("6.50"))

from datetime import date
from decimal import Decimal

import pytest

from buildowl.calc.curve import Basis, CurveTask, period_ends, planned_curve
from buildowl.calc.schedule import Calendar

MON = date(2027, 1, 4)


def test_period_ends() -> None:
    assert period_ends(MON, date(2027, 1, 6), Basis.DAY) == [
        MON,
        date(2027, 1, 5),
        date(2027, 1, 6),
    ]
    assert period_ends(date(2027, 1, 6), date(2027, 1, 20), Basis.WEEK) == [
        date(2027, 1, 10), date(2027, 1, 17), date(2027, 1, 20),
    ]  # fmt: skip
    assert period_ends(date(2027, 1, 15), date(2027, 3, 31), Basis.MONTH) == [
        date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31),
    ]  # fmt: skip
    assert period_ends(MON, MON, Basis.WEEK) == [MON]
    assert period_ends(MON, date(2027, 1, 1), Basis.DAY) == []
    with pytest.raises(ValueError):
        period_ends(MON, date(2040, 1, 1), Basis.DAY)


def test_planned_curve_by_duration() -> None:
    # A: Mon 4 – Fri 8 (5 days), B: Mon 11 – Tue 12 (2 days), M: milestone on Tue 12.
    # Weights by duration: A 5, B 2, M 0 → total 7.
    cal = Calendar(MON)
    tasks = [
        CurveTask(MON, date(2027, 1, 8), 5),
        CurveTask(date(2027, 1, 11), date(2027, 1, 12), 2),
        CurveTask(date(2027, 1, 12), date(2027, 1, 12), 0),
    ]
    days = [date(2027, 1, 3), MON, date(2027, 1, 6), date(2027, 1, 10), date(2027, 1, 11),
            date(2027, 1, 12)]  # fmt: skip
    assert planned_curve(tasks, cal, days) == [
        Decimal("0.00"),
        Decimal("14.29"),  # 1/7
        Decimal("42.86"),  # 3/7
        Decimal("71.43"),  # 5/7 (weekend adds nothing)
        Decimal("85.71"),  # 6/7
        Decimal("100.00"),
    ]


def test_planned_curve_by_weight_and_holidays() -> None:
    # Wed 6 is a holiday: A spans Mon 4 – Thu 7 = 3 work days, weight 0.75; B weight 0.25
    # on Fri 8; C has no weight and does not count.
    cal = Calendar(MON, holidays=[date(2027, 1, 6)])
    tasks = [
        CurveTask(MON, date(2027, 1, 7), 3, Decimal("0.75")),
        CurveTask(date(2027, 1, 8), date(2027, 1, 8), 1, Decimal("0.25")),
        CurveTask(MON, date(2027, 1, 20), 12),
    ]
    days = [date(2027, 1, 5), date(2027, 1, 6), date(2027, 1, 7), date(2027, 1, 8)]
    assert planned_curve(tasks, cal, days) == [
        Decimal("50.00"),  # 2/3 × 75
        Decimal("50.00"),
        Decimal("75.00"),
        Decimal("100.00"),
    ]
    assert planned_curve([CurveTask(MON, MON, 0)], cal, [MON]) == [Decimal("0.00")]

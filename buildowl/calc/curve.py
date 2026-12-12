"""Planned progress (S) curve of a schedule (PROJECT.md section 6, D-125).

Each activity's weight is spread evenly over its work days: on the evening of day D an
activity from `start` to `finish` is done by  work days(start..min(D, finish)) / work days
(start..finish); a milestone (no work day in its span) jumps to done on its finish day.

Weights: the activity weight when at least one activity has a positive weight (the others
count 0), otherwise the duration in work days (milestones 0). The curve is
    planned % (D) = Σ weight × done(D) / Σ weight × 100,
2 places ROUND_HALF_UP; it is 0 when no activity carries weight.
"""

from __future__ import annotations

import calendar as months
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from buildowl.calc.money import to_decimal
from buildowl.calc.progress import HUNDRED, ZERO_PCT, percent
from buildowl.calc.schedule import Calendar

MAX_POINTS = 2000


class Basis(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


@dataclass(frozen=True, slots=True)
class CurveTask:
    start: date
    finish: date
    duration: int  # work days (the fallback weight)
    weight: Decimal | None = None


def period_ends(first: date, last: date, basis: Basis) -> list[date]:
    """Closing day of every period from `first` to `last`: each day, each Sunday or each
    month end; the last point is always `last`."""
    if last < first:
        return []
    days: list[date] = []
    day = first
    while day < last:
        if basis is Basis.DAY:
            end = day
        elif basis is Basis.WEEK:
            end = day + timedelta(days=6 - day.weekday())
        else:
            end = day.replace(day=months.monthrange(day.year, day.month)[1])
        if end >= last:
            break
        days.append(end)
        if len(days) >= MAX_POINTS:
            raise ValueError("too many points for this basis")
        day = end + timedelta(days=1)
    days.append(last)
    return days


def _weights(tasks: Sequence[CurveTask]) -> list[Decimal]:
    explicit = [to_decimal(t.weight) if t.weight is not None and t.weight > 0 else Decimal(0)
                for t in tasks]  # fmt: skip
    if any(explicit):
        return explicit
    return [Decimal(max(t.duration, 0)) for t in tasks]


def planned_curve(
    tasks: Sequence[CurveTask], calendar: Calendar, days: Sequence[date]
) -> list[Decimal]:
    """Cumulative planned % on the evening of each day."""
    weights = _weights(tasks)
    total = sum(weights, Decimal(0))
    if total == 0:
        return [ZERO_PCT for _ in days]
    spans = [calendar.workdays(t.start, t.finish) for t in tasks]
    result: list[Decimal] = []
    for day in days:
        done = Decimal(0)
        for task, weight, span in zip(tasks, weights, spans, strict=True):
            if weight == 0 or day < task.start:
                continue
            if day >= task.finish:
                done += weight
            elif span > 0:
                done += weight * calendar.workdays(task.start, day) / span
        result.append(percent(min(HUNDRED, done * HUNDRED / total)))
    return result

"""Schedule arithmetic: a work-day calendar and the critical path method (D-124).

Durations and lags count work days. Days are numbered by work-day index: 0 is the first work
day on or after the project start. Internally a task occupies the work days [s, s + d): it
starts on day s and finishes (works the whole day) on s + d - 1. A milestone (d = 0) sits at
the boundary s: it is dated the day before (the end of that day), or day 0 at the very start;
a milestone constrained "not before" a day falls at the end of that day.

Links (lag may be negative, a lead):
    FS  successor starts the work day after the predecessor finishes, + lag
        (after a start milestone: on day 0)
    SS  successor starts when the predecessor starts, + lag
    FF  successor finishes when the predecessor finishes, + lag
An activity also starts no earlier than its own constraint, and never before index 0.

Forward pass gives early start / finish; the backward pass from the project finish (the
latest early finish) gives late start / finish. Total float = late start − early start in
work days; float 0 is critical. A dependency cycle raises CycleError.
"""

from __future__ import annotations

import bisect
from collections import defaultdict, deque
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

SATURDAY, SUNDAY = 5, 6


class LinkType(StrEnum):
    FS = "FS"
    SS = "SS"
    FF = "FF"


class CycleError(ValueError):
    """The dependencies contain a cycle (the ids on it are in `nodes`)."""

    def __init__(self, nodes: Sequence[Hashable]) -> None:
        super().__init__(f"dependency cycle through {list(nodes)!r}")
        self.nodes = list(nodes)


class Calendar:
    """Work days from `start`: weekends (Saturday and Sunday unless Saturday works) and the
    given holidays are off."""

    def __init__(
        self, start: date, *, holidays: Iterable[date] = (), work_saturday: bool = False
    ) -> None:
        self.start = start
        self.holidays = frozenset(holidays)
        self.weekend = frozenset({SUNDAY} if work_saturday else {SATURDAY, SUNDAY})
        self._days: list[date] = []
        self._cursor = start

    def is_workday(self, day: date) -> bool:
        return day.weekday() not in self.weekend and day not in self.holidays

    def _extend(self, until_index: int | None = None, until_day: date | None = None) -> None:
        # A calendar with no work day at all cannot exist (weekend is at most 2 days a week
        # and holidays are finite), so the loop ends.
        while (until_index is not None and len(self._days) <= until_index) or (
            until_day is not None and (not self._days or self._days[-1] < until_day)
        ):
            if self.is_workday(self._cursor):
                self._days.append(self._cursor)
            self._cursor += timedelta(days=1)

    def day(self, index: int) -> date:
        """The work day with this index (index >= 0)."""
        if index < 0:
            raise ValueError("work-day index before the project start")
        self._extend(until_index=index)
        return self._days[index]

    def index(self, day: date) -> int:
        """Index of the first work day on or after `day` (0 for days before the start)."""
        if day <= self.start:
            return 0
        self._extend(until_day=day)
        return bisect.bisect_left(self._days, day)

    def workdays(self, first: date, last: date) -> int:
        """Work days from `first` to `last`, both included (0 if last < first)."""
        if last < first:
            return 0
        count, day = 0, first
        while day <= last:
            count += self.is_workday(day)
            day += timedelta(days=1)
        return count


@dataclass(frozen=True, slots=True)
class Task[K: Hashable]:
    id: K
    duration: int  # work days, >= 0
    not_before: date | None = None


@dataclass(frozen=True, slots=True)
class Link[K: Hashable]:
    predecessor: K
    successor: K
    type: LinkType = LinkType.FS
    lag: int = 0  # work days, negative = lead


@dataclass(frozen=True, slots=True)
class Timing:
    early_start: date
    early_finish: date
    late_start: date
    late_finish: date
    total_float: int  # work days
    critical: bool


def topological_order[K: Hashable](ids: Sequence[K], links: Iterable[Link[K]]) -> list[K]:
    """Ids with every predecessor before its successors (input order kept among equals)."""
    succ: defaultdict[K, list[K]] = defaultdict(list)
    incoming = dict.fromkeys(ids, 0)
    for link in links:
        succ[link.predecessor].append(link.successor)
        incoming[link.successor] += 1
    queue = deque(k for k in ids if incoming[k] == 0)
    order: list[K] = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for nxt in succ[node]:
            incoming[nxt] -= 1
            if incoming[nxt] == 0:
                queue.append(nxt)
    if len(order) != len(ids):
        raise CycleError([k for k in ids if incoming[k] > 0])
    return order


def _start_date(calendar: Calendar, start: int, duration: int) -> date:
    return calendar.day(start if duration > 0 else max(start - 1, 0))


def _finish_date(calendar: Calendar, finish: int) -> date:
    return calendar.day(max(finish - 1, 0))


def schedule[K: Hashable](
    tasks: Sequence[Task[K]], links: Sequence[Link[K]], calendar: Calendar
) -> dict[K, Timing]:
    """Early / late dates, float and the critical flag of every task."""
    by_id = {t.id: t for t in tasks}
    for link in links:
        if link.predecessor not in by_id or link.successor not in by_id:
            raise KeyError(f"link to an unknown activity: {link!r}")
        if link.predecessor == link.successor:
            raise CycleError([link.predecessor])
    order = topological_order([t.id for t in tasks], links)
    preds: defaultdict[K, list[Link[K]]] = defaultdict(list)
    succs: defaultdict[K, list[Link[K]]] = defaultdict(list)
    for link in links:
        preds[link.successor].append(link)
        succs[link.predecessor].append(link)

    # Boundaries: a task occupies work days [start, finish); finish = start + duration.
    es: dict[K, int] = {}
    ef: dict[K, int] = {}
    for k in order:
        task = by_id[k]
        start = 0
        if task.not_before is not None:  # a milestone falls at the end of its day
            start = calendar.index(task.not_before) + (1 if task.duration == 0 else 0)
        for link in preds[k]:
            p = link.predecessor
            if link.type is LinkType.FS:
                bound = ef[p] + link.lag
            elif link.type is LinkType.SS:
                bound = es[p] + link.lag
            else:  # FF
                bound = ef[p] + link.lag - task.duration
            start = max(start, bound)
        es[k] = max(start, 0)
        ef[k] = es[k] + task.duration

    end = max(ef.values(), default=0)
    ls: dict[K, int] = {}
    lf: dict[K, int] = {}
    for k in reversed(order):
        task = by_id[k]
        finish = end
        for link in succs[k]:
            s = link.successor
            if link.type is LinkType.FS:
                bound = ls[s] - link.lag
            elif link.type is LinkType.SS:
                bound = ls[s] - link.lag + task.duration
            else:  # FF
                bound = lf[s] - link.lag
            finish = min(finish, bound)
        lf[k] = max(finish, ef[k])  # a constraint can only push late dates later
        ls[k] = lf[k] - task.duration

    result: dict[K, Timing] = {}
    for k in order:
        d = by_id[k].duration
        slack = ls[k] - es[k]
        result[k] = Timing(
            early_start=_start_date(calendar, es[k], d),
            early_finish=_finish_date(calendar, ef[k]),
            late_start=_start_date(calendar, ls[k], d),
            late_finish=_finish_date(calendar, lf[k]),
            total_float=slack,
            critical=slack == 0,
        )
    return result

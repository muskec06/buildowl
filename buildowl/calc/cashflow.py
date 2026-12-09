"""Monthly cash out-flow of a project (VAT included). Pure: the caller decides which facts
are items (finance: payments and our cheques) and whether each one is paid or scheduled."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from buildowl.calc.money import ZERO, money


class CashKind(StrEnum):
    PAID = "paid"  # money has left (payment made, cheque cashed)
    SCHEDULED = "scheduled"  # committed, leaves on the date (cheque not cashed yet)


@dataclass(frozen=True, slots=True)
class CashItem:
    on: date
    amount: Decimal
    kind: CashKind


@dataclass(frozen=True, slots=True)
class CashMonth:
    month: date  # last day of the month
    paid: Decimal
    scheduled: Decimal
    total: Decimal
    cumulative: Decimal  # opening + every month up to and including this one


@dataclass(frozen=True, slots=True)
class CashFlow:
    opening: Decimal  # items before the window
    months: list[CashMonth]
    paid: Decimal
    scheduled: Decimal
    total: Decimal
    open_debt: Decimal  # approved claims not yet covered by approved payments


def month_end(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def _next_month(d: date) -> date:
    return month_end(date(d.year + d.month // 12, d.month % 12 + 1, 1))


def cash_flow(
    items: Iterable[CashItem], *, start: date | None = None, end: date | None = None,
    open_debt: Decimal = ZERO,
) -> CashFlow:  # fmt: skip
    """Month by month (no gaps) from `start` (or the first item) to `end` (or the last);
    items after `end` are left out, items before `start` form the opening balance."""
    rows = sorted(items, key=lambda i: i.on)
    opening = sum((money(i.amount) for i in rows if start and i.on < start), ZERO)
    inside = [i for i in rows if (not start or i.on >= start) and (not end or i.on <= end)]
    first = start or (inside[0].on if inside else None)
    last = end or (inside[-1].on if inside else None)
    months: list[CashMonth] = []
    running = opening
    if first is not None and last is not None and first <= last:
        m = month_end(first)
        while m <= month_end(last):
            here = [i for i in inside if month_end(i.on) == m]
            paid = sum((money(i.amount) for i in here if i.kind is CashKind.PAID), ZERO)
            scheduled = sum((money(i.amount) for i in here if i.kind is CashKind.SCHEDULED), ZERO)
            running += paid + scheduled
            months.append(CashMonth(m, paid, scheduled, paid + scheduled, running))
            m = _next_month(m)
    paid = sum((x.paid for x in months), ZERO)
    scheduled = sum((x.scheduled for x in months), ZERO)
    return CashFlow(opening, months, paid, scheduled, paid + scheduled, money(open_debt))

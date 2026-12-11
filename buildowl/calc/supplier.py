"""Supplier evaluation: criterion scores 1–5, averages (2 places, ROUND_HALF_UP) and delivery
timeliness of purchase orders (days late against the order's delivery due date)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

MIN_SCORE = 1
MAX_SCORE = 5
TWO_PLACES = Decimal("0.01")


def score(value: object) -> int:
    """A criterion score: an integer 1–5 (bool and float refused)."""
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_SCORE <= value <= MAX_SCORE:
        raise ValueError(f"score must be an integer {MIN_SCORE}-{MAX_SCORE}: {value!r}")
    return value


def average(values: Iterable[int | Decimal]) -> Decimal | None:
    """Mean to 2 places (ROUND_HALF_UP); None when there is nothing to average."""
    items = [Decimal(v) for v in values]
    if not items:
        return None
    return (sum(items, Decimal(0)) / len(items)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def evaluation_average(scores: Mapping[str, int]) -> Decimal | None:
    """One evaluation's overall score: the mean of its criterion scores."""
    return average(scores.values())


def criterion_averages(
    evaluations: Sequence[Mapping[str, int]], criteria: Sequence[str]
) -> dict[str, Decimal | None]:
    """Per criterion, the mean over the evaluations that scored it."""
    return {c: average(e[c] for e in evaluations if c in e) for c in criteria}


def overall_average(evaluations: Sequence[Mapping[str, int]]) -> Decimal | None:
    """The firm's score: mean of the evaluations' own (unrounded) means, then rounded once."""
    means: list[Decimal] = [
        sum((Decimal(v) for v in e.values()), Decimal(0)) / len(e) for e in evaluations if e
    ]
    if not means:
        return None
    total: Decimal = sum(means, Decimal(0))
    return (total / len(means)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class OrderDelivery:
    """One purchase order as procurement reports it to supplier (no other module's rows).

    `due`: delivery due date; `last_delivered`: date of the latest delivery (None: nothing yet);
    `complete`: every line fully delivered."""

    order_id: str
    order_no: str | None
    due: date | None
    last_delivered: date | None
    complete: bool


def days_late(o: OrderDelivery, today: date) -> int | None:
    """Days past the due date: completed orders by their last delivery, open ones by today.
    None without a due date; 0 when on time (or not yet due)."""
    if o.due is None:
        return None
    end = o.last_delivered if o.complete and o.last_delivered else today
    if not o.complete and end <= o.due:
        return 0
    return max((end - o.due).days, 0)


@dataclass(frozen=True, slots=True)
class DeliveryRecord:
    orders: int  # orders with a due date
    late: int
    on_time: int
    average_delay: Decimal | None  # mean days late over the late orders


def delivery_record(orders: Iterable[OrderDelivery], today: date) -> DeliveryRecord:
    delays = [d for d in (days_late(o, today) for o in orders) if d is not None]
    late = [d for d in delays if d > 0]
    return DeliveryRecord(len(delays), len(late), len(delays) - len(late), average(late))

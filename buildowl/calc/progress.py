"""Physical progress of work items (PROJECT.md section 6).

A progress entry states a work item's cumulative state on a day, either as the quantity done
so far (in the work item's unit) or directly as a percentage. Percentages have 2 places,
ROUND_HALF_UP, and lie in 0–100:

    completion % = min(100, done quantity / planned quantity × 100)   or the entered %
    physical progress % = Σ (weight × completion %) / Σ weight

Only leaf work items with a positive weight count; when no leaf has a weight, every leaf
counts equally (D-121). A leaf without an entry is 0 %.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from buildowl.calc.money import to_decimal

ZERO_PCT = Decimal("0.00")
HUNDRED = Decimal("100")
_PCT = Decimal("0.01")
_QTY = Decimal("0.001")


def percent(value: Decimal | int | str) -> Decimal:
    """A percentage rounded to 2 places (ROUND_HALF_UP)."""
    return to_decimal(value).quantize(_PCT, rounding=ROUND_HALF_UP)


def entered_percent(value: Decimal | int | str) -> Decimal:
    """An entered percentage: 0–100 with at most 2 places (never rounded silently)."""
    result = to_decimal(value)
    if result != percent(result):
        raise ValueError(f"percentage has more than 2 decimal places: {value}")
    if not ZERO_PCT <= result <= HUNDRED:
        raise ValueError("percentage must be between 0 and 100")
    return percent(result)


def entered_quantity(value: Decimal | int | str) -> Decimal:
    """An entered cumulative quantity: not negative, at most 3 places."""
    result = to_decimal(value)
    if result != result.quantize(_QTY, rounding=ROUND_HALF_UP):
        raise ValueError(f"quantity has more than 3 decimal places: {value}")
    if result < 0:
        raise ValueError("quantity cannot be negative")
    return result.quantize(_QTY)


def completion(
    *, quantity: Decimal | None = None, planned: Decimal | None = None,
    pct: Decimal | None = None,
) -> Decimal:  # fmt: skip
    """Completion % of one entry: the entered % or quantity / planned (capped at 100)."""
    if (quantity is None) == (pct is None):
        raise ValueError("give either a quantity or a percentage")
    if pct is not None:
        return entered_percent(pct)
    assert quantity is not None
    if planned is None or planned <= 0:
        raise ValueError("a quantity needs a positive planned quantity")
    done = entered_quantity(quantity)
    return percent(min(HUNDRED, done * HUNDRED / to_decimal(planned)))


@dataclass(frozen=True, slots=True)
class WeightedItem:
    weight: Decimal | None
    completion: Decimal  # percent, 0–100


def physical_progress(items: Iterable[WeightedItem]) -> Decimal:
    """Σ (weight × completion %) / Σ weight over leaves; equal weights when none has one."""
    rows = list(items)
    weighted = [(r.weight, r.completion) for r in rows if r.weight is not None and r.weight > 0]
    if weighted:
        total = sum((to_decimal(w) for w, _ in weighted), Decimal(0))
        done = sum((to_decimal(w) * c for w, c in weighted), Decimal(0))
        return percent(done / total)
    if not rows:
        return ZERO_PCT
    return percent(sum((r.completion for r in rows), Decimal(0)) / len(rows))

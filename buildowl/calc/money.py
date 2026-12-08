"""Money and rate primitives. Money is Decimal with 2 places, ROUND_HALF_UP; floats are refused."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")

type Numeric = Decimal | int | str


def to_decimal(value: Numeric) -> Decimal:
    """Convert an exact input to Decimal. Floats (and bools) are rejected to avoid binary error."""
    # Runtime guard for untyped callers (Excel import, JSON): annotations do not stop floats.
    if isinstance(value, bool) or not isinstance(value, Decimal | int | str):  # pyright: ignore[reportUnnecessaryIsInstance]
        raise TypeError(f"exact numeric value required, got {type(value).__name__}")
    result = Decimal(value)
    if not result.is_finite():
        raise ValueError(f"finite value required, got {value!r}")
    return result


def round_money(value: Numeric) -> Decimal:
    """Round to 2 places with ROUND_HALF_UP (Excel ROUND semantics for positive and negative)."""
    return to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def money(value: Numeric) -> Decimal:
    """An amount entered by a user: must already have at most 2 decimal places."""
    result = to_decimal(value)
    if result != result.quantize(CENT, rounding=ROUND_HALF_UP):
        raise ValueError(f"money has more than 2 decimal places: {value!r}")
    return result.quantize(CENT)


def percent_of(amount: Numeric, rate: Numeric) -> Decimal:
    """round(amount × rate, 2) computed exactly before rounding."""
    return round_money(to_decimal(amount) * to_decimal(rate))


def ratio(numerator: Numeric, denominator: Numeric) -> Decimal:
    """numerator / denominator, or 0 when the denominator is 0 (Excel IFERROR(...;0))."""
    den = to_decimal(denominator)
    if den == 0:
        return Decimal(0)
    return to_decimal(numerator) / den

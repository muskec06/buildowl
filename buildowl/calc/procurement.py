"""Purchase request / quote amounts and quote comparison.

A quote line is quantity (from the request line, up to 3 places) × unit price (VAT excluded,
up to 4 places); its net is rounded to cents, VAT is round(net × rate), gross = net + VAT.
Totals add the rounded line values, so a printed quote adds up line by line.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from buildowl.calc.money import ZERO, percent_of, round_money, to_decimal

QUANTITY_PLACES = 3
PRICE_PLACES = 4


def _places(value: Decimal, places: int, what: str) -> Decimal:
    if value != value.quantize(Decimal(1).scaleb(-places)):
        raise ValueError(f"{what} has more than {places} decimal places: {value}")
    return value


def quantity(value: Decimal | int | str) -> Decimal:
    """A request quantity: positive, at most 3 decimal places."""
    result = _places(to_decimal(value), QUANTITY_PLACES, "quantity")
    if result <= 0:
        raise ValueError("quantity must be positive")
    return result


def unit_price(value: Decimal | int | str) -> Decimal:
    """A quoted unit price (VAT excluded): not negative, at most 4 decimal places."""
    result = _places(to_decimal(value), PRICE_PLACES, "unit price")
    if result < 0:
        raise ValueError("unit price cannot be negative")
    return result


@dataclass(frozen=True, slots=True)
class LineAmount:
    net: Decimal
    vat: Decimal
    gross: Decimal


ZERO_AMOUNT = LineAmount(ZERO, ZERO, ZERO)


def line_amount(qty: Decimal, price: Decimal, vat_rate: Decimal) -> LineAmount:
    net = round_money(qty * price)
    vat = percent_of(net, vat_rate)
    return LineAmount(net=net, vat=vat, gross=net + vat)


def quote_total(lines: Iterable[LineAmount]) -> LineAmount:
    net = vat = ZERO
    for line in lines:
        net += line.net
        vat += line.vat
    return LineAmount(net=net, vat=vat, gross=net + vat)


def cheapest[K: Hashable](values: Mapping[K, Decimal | None]) -> frozenset[K]:
    """Keys holding the lowest value (ties all win); None means "not offered"."""
    offered = {k: v for k, v in values.items() if v is not None}
    if not offered:
        return frozenset()
    low = min(offered.values())
    return frozenset(k for k, v in offered.items() if v == low)


def quantity_total(quantities: Iterable[Decimal]) -> Decimal:
    """Sum of quantities (3 places each, so no rounding)."""
    total = Decimal(0)
    for value in quantities:
        total += value
    return total


def open_quantity(ordered: Decimal, delivered: Iterable[Decimal]) -> Decimal:
    """What is still to be delivered for an order line; never below zero by the rules."""
    return ordered - quantity_total(delivered)


def delivery_fits(ordered: Decimal, delivered: Iterable[Decimal], new: Decimal) -> bool:
    """A delivery is refused when the line would receive more than was ordered."""
    return new <= open_quantity(ordered, delivered)


def exceeds_request(requested: Decimal, ordered: Iterable[Decimal]) -> bool:
    """Warning (not refusal): live orders of a request line add up to more than requested."""
    return quantity_total(ordered) > requested

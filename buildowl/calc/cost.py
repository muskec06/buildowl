"""Project cost: budget amounts and roll-up along the cost code tree.

Budget amounts are VAT excluded, 2 places (money). A cost code's rolled-up amount is its own
amount plus every descendant's; codes without amounts still appear when a descendant has one.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping
from decimal import Decimal

from buildowl.calc.money import ZERO, money, to_decimal
from buildowl.calc.procurement import LineAmount, line_amount


def budget_amount(value: Decimal | int | str) -> Decimal:
    """A budget line amount: not negative, at most 2 decimal places (never rounded silently)."""
    result = to_decimal(value)
    if result != money(result):
        raise ValueError(f"amount has more than 2 decimal places: {value}")
    if result < 0:
        raise ValueError("budget amount cannot be negative")
    return money(result)


def budget_total(amounts: Iterable[Decimal]) -> Decimal:
    return money(sum(amounts, ZERO))


def rollup[K: Hashable](
    amounts: Mapping[K, Decimal], parents: Mapping[K, K | None]
) -> dict[K, Decimal]:
    """Each code's own amount plus its descendants'. Every key of `amounts` must be in
    `parents`; ancestors are followed to the root (a cycle raises ValueError)."""
    result: dict[K, Decimal] = {}
    for code, amount in amounts.items():
        seen: set[K] = set()
        node: K | None = code
        while node is not None:
            if node in seen:
                raise ValueError(f"cost code cycle at {node!r}")
            seen.add(node)
            result[node] = money(result.get(node, ZERO) + amount)
            node = parents[node]
    return result


def expense_amount(net: Decimal | int | str, vat_rate: Decimal | int | str) -> LineAmount:
    """An expense entered with its VAT-excluded amount: VAT = round(net × rate), gross = net +
    VAT (same rounding as a priced line, calc.procurement.line_amount)."""
    return line_amount(Decimal(1), budget_amount(net), to_decimal(vat_rate))

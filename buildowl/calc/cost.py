"""Project cost: budget amounts, roll-up along the cost code tree and the cost summary.

Budget amounts are VAT excluded, 2 places (money). A cost code's rolled-up amount is its own
amount plus every descendant's; codes without amounts still appear when a descendant has one.

Cost summary (PROJECT.md section 6; VAT excluded, `paid` VAT included):
    commitment = Σ current contract amount + Σ approved order (net) + Σ approved expense
    actual     = Σ approved claim gross + Σ delivered order value (net) + Σ approved expense
    remaining  = Σ per source line max(0, commitment − actual)
    uncommitted = max(0, budget − commitment)          (per cost code, own amounts)
    forecast   = actual + remaining + uncommitted ;  variance = budget − forecast
A parent cost code adds up its children's figures (never re-derived from sums).
"""

from __future__ import annotations

import uuid
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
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


def _chain[K: Hashable](code: K, parents: Mapping[K, K | None]) -> list[K]:
    """`code` and its ancestors up to the root (a cycle raises ValueError)."""
    chain: list[K] = []
    node: K | None = code
    while node is not None:
        if node in chain:
            raise ValueError(f"cost code cycle at {node!r}")
        chain.append(node)
        node = parents[node]
    return chain


def rollup[K: Hashable](
    amounts: Mapping[K, Decimal], parents: Mapping[K, K | None]
) -> dict[K, Decimal]:
    """Each code's own amount plus its descendants'. Every key of `amounts` must be in
    `parents`; ancestors are followed to the root (a cycle raises ValueError)."""
    result: dict[K, Decimal] = {}
    for code, amount in amounts.items():
        for node in _chain(code, parents):
            result[node] = money(result.get(node, ZERO) + amount)
    return result


def expense_amount(net: Decimal | int | str, vat_rate: Decimal | int | str) -> LineAmount:
    """An expense entered with its VAT-excluded amount: VAT = round(net × rate), gross = net +
    VAT (same rounding as a priced line, calc.procurement.line_amount)."""
    return line_amount(Decimal(1), budget_amount(net), to_decimal(vat_rate))


def remaining_commitment(commitment: Decimal, actual: Decimal) -> Decimal:
    """What a commitment still costs: never negative (a claim beyond the contract is actual)."""
    return max(ZERO, money(commitment) - money(actual))


@dataclass(frozen=True, slots=True)
class CostFigures:
    budget: Decimal = ZERO
    commitment: Decimal = ZERO
    actual: Decimal = ZERO
    remaining: Decimal = ZERO
    uncommitted: Decimal = ZERO
    forecast: Decimal = ZERO
    variance: Decimal = ZERO
    paid: Decimal = ZERO  # VAT included

    def __add__(self, other: CostFigures) -> CostFigures:
        return CostFigures(
            **{f.name: getattr(self, f.name) + getattr(other, f.name) for f in fields(self)}
        )


@dataclass(frozen=True, slots=True)
class SourceLine:
    """One cost code's part of a commitment (contract, order, expense)."""

    commitment: Decimal
    actual: Decimal


@dataclass(frozen=True, slots=True)
class CostSource:
    """A commitment as its owner module reports it (provider `cost.sources`): a contract,
    purchase order or expense with its lines per cost code (None: no cost code) and the
    payment targets (kind, id) whose payments count as its `paid`. Paid is shared over the
    lines in proportion to their commitment (`split`)."""

    kind: str  # contract | purchase_order | expense
    id: uuid.UUID
    number: str | None
    party_id: uuid.UUID | None
    lines: tuple[tuple[uuid.UUID | None, SourceLine], ...]
    payment_keys: tuple[tuple[str, uuid.UUID], ...]


def cost_figures(budget: Decimal, lines: Iterable[SourceLine], paid: Decimal) -> CostFigures:
    """One cost code's own figures from its budget and the source lines booked on it."""
    budget = money(budget)
    commitment = actual = remaining = ZERO
    for line in lines:
        commitment += money(line.commitment)
        actual += money(line.actual)
        remaining += remaining_commitment(line.commitment, line.actual)
    uncommitted = max(ZERO, budget - commitment)
    forecast = actual + remaining + uncommitted
    return CostFigures(budget, commitment, actual, remaining, uncommitted, forecast,
                       budget - forecast, money(paid))  # fmt: skip


def rollup_figures[K: Hashable](
    own: Mapping[K, CostFigures], parents: Mapping[K, K | None]
) -> dict[K, CostFigures]:
    """Each code's own figures plus its descendants' (see `rollup`)."""
    result: dict[K, CostFigures] = {}
    for code, figures in own.items():
        for node in _chain(code, parents):
            result[node] = result.get(node, CostFigures()) + figures
    return result


@dataclass(frozen=True, slots=True)
class Mismatch[K: Hashable]:
    """Commitments on a code without budget while related codes hold unspent budget."""

    code: K
    commitment: Decimal
    budget_codes: tuple[K, ...]  # ancestors or descendants with uncommitted budget
    overlap: Decimal  # how much the forecast may count twice


def mismatches[K: Hashable](
    own: Mapping[K, CostFigures], parents: Mapping[K, K | None]
) -> list[Mismatch[K]]:
    """A contract booked on a parent code and its budget on the sub-codes (or the reverse) add
    up in the forecast: once as commitment, once as uncommitted budget. This only points at
    such codes, in the order of `own`; no figure changes. Uncommitted budget is matched with
    one commitment only, so the overlaps add up."""
    left = {c: f.uncommitted for c, f in own.items() if f.uncommitted > 0}
    found: list[Mismatch[K]] = []
    for code, figures in own.items():
        if figures.budget > 0 or figures.commitment <= 0:
            continue
        above = _chain(code, parents)[1:]
        related = [c for c in left if c in above or code in _chain(c, parents)[1:]]
        need = figures.commitment
        used: list[K] = []
        for c in related:
            part = min(need, left[c])
            if part <= 0:
                continue
            used.append(c)
            left[c] -= part
            need -= part
        if used:
            found.append(Mismatch(code, figures.commitment, tuple(used),
                                  money(figures.commitment - need)))  # fmt: skip
    return found


def split(amount: Decimal, weights: Sequence[Decimal]) -> list[Decimal]:
    """`amount` shared in proportion to `weights`, in cents, adding up exactly (the largest
    remainders get the leftover cents; ties go to the earlier weight). All-zero weights:
    equal shares."""
    amount = money(amount)
    if not weights:
        return []
    total = sum(weights, ZERO)
    shares = [w / total for w in weights] if total else [Decimal(1) / len(weights)] * len(weights)
    cents = int(amount * 100)
    exact = [Decimal(cents) * s for s in shares]
    floors = [int(x) for x in exact]  # amount ≥ 0: truncation is floor
    left = cents - sum(floors)
    order = sorted(range(len(exact)), key=lambda i: (-(exact[i] - floors[i]), i))
    for i in order[:left]:
        floors[i] += 1
    return [Decimal(c) / 100 for c in floors]

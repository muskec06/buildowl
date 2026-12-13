"""Progress payment (hakediş) line: deductions, VAT, withholding, payable (PROJECT.md section 6)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from buildowl.calc.money import ZERO, money, percent_of, ratio, to_decimal

DEFAULT_RETENTION_RATE = Decimal("0.05")
DEFAULT_OVERHEAD_RATE = Decimal("0.005")
DEFAULT_VAT_RATE = Decimal("0.20")
DEFAULT_WITHHOLDING_RATE = Decimal("0")
DEFAULT_STAMP_RATE = Decimal("0.00948")


@dataclass(frozen=True, slots=True)
class ClaimRates:
    """Rates applied to a claim; defaults come from project parameters, contracts may override."""

    retention: Decimal = DEFAULT_RETENTION_RATE
    overhead: Decimal = DEFAULT_OVERHEAD_RATE
    advance: Decimal = Decimal(0)
    stamp: Decimal = DEFAULT_STAMP_RATE
    vat: Decimal = DEFAULT_VAT_RATE
    withholding: Decimal = DEFAULT_WITHHOLDING_RATE


def advance_rate(contract_advance: Decimal, contract_amount: Decimal) -> Decimal:
    """Advance offset rate = contract advance / contract amount (excluding extra work)."""
    return ratio(contract_advance, contract_amount)


@dataclass(frozen=True, slots=True)
class ClaimOverrides:
    """Manually entered values; a value given here replaces the calculated one."""

    retention: Decimal | None = None
    overhead: Decimal | None = None
    advance_offset: Decimal | None = None
    stamp: Decimal | None = None
    vat: Decimal | None = None
    withholding: Decimal | None = None


NO_OVERRIDES = ClaimOverrides()


@dataclass(frozen=True, slots=True)
class ClaimResult:
    gross: Decimal
    retention: Decimal
    overhead: Decimal
    advance_offset: Decimal
    barter: Decimal
    stamp: Decimal
    other: Decimal
    total_deductions: Decimal
    net: Decimal
    vat: Decimal
    withholding: Decimal
    payable: Decimal


def _pick(override: Decimal | None, calculated: Decimal) -> Decimal:
    return calculated if override is None else money(override)


def calculate_claim(
    gross: Decimal,
    rates: ClaimRates,
    *,
    barter: Decimal = ZERO,
    other: Decimal = ZERO,
    overrides: ClaimOverrides = NO_OVERRIDES,
) -> ClaimResult:
    """Calculate one claim line. Barter and other deductions are always entered amounts."""
    b = money(gross)
    retention = _pick(overrides.retention, percent_of(b, rates.retention))
    overhead = _pick(overrides.overhead, percent_of(b, rates.overhead))
    advance_offset = _pick(overrides.advance_offset, percent_of(b, rates.advance))
    stamp = _pick(overrides.stamp, percent_of(b, rates.stamp))
    barter_amount = money(barter)
    other_amount = money(other)
    total = retention + overhead + advance_offset + barter_amount + stamp + other_amount
    net = b - total
    vat = _pick(overrides.vat, percent_of(b, rates.vat))
    withholding = _pick(overrides.withholding, percent_of(vat, to_decimal(rates.withholding)))
    return ClaimResult(
        gross=b,
        retention=retention,
        overhead=overhead,
        advance_offset=advance_offset,
        barter=barter_amount,
        stamp=stamp,
        other=other_amount,
        total_deductions=total,
        net=net,
        vat=vat,
        withholding=withholding,
        payable=net + vat - withholding,
    )


@dataclass(frozen=True, slots=True)
class ExplainLine:
    """One step of a claim: `sign` +1 adds, -1 subtracts, 0 is a running total."""

    key: str  # ClaimResult field name
    sign: int
    amount: Decimal
    rate: Decimal | None = None  # applied rate when the amount follows it
    base: str | None = None  # "gross" | "vat": what the rate applies to
    source: str = "rate"  # "rate" | "entered" (manual or barter/other) | "total"


# (field, sign, rate attribute, base); rate None = always an entered amount
_STEPS: tuple[tuple[str, int, str | None, str | None], ...] = (
    ("gross", 1, None, None),
    ("retention", -1, "retention", "gross"),
    ("overhead", -1, "overhead", "gross"),
    ("advance_offset", -1, "advance", "gross"),
    ("barter", -1, None, None),
    ("stamp", -1, "stamp", "gross"),
    ("other", -1, None, None),
    ("total_deductions", 0, None, None),
    ("net", 0, None, None),
    ("vat", 1, "vat", "gross"),
    ("withholding", -1, "withholding", "vat"),
    ("payable", 0, None, None),
)


def explain_claim(result: ClaimResult, rates: ClaimRates) -> list[ExplainLine]:
    """The stored claim figures as steps from gross to payable. No figure is recomputed: a
    line shows its rate only when that rate reproduces the stored amount (otherwise it was
    entered by hand or the rate has changed since). The signed lines add up to `payable`."""
    lines: list[ExplainLine] = []
    for key, sign, rate_name, base in _STEPS:
        amount: Decimal = getattr(result, key)
        if sign == 0:
            lines.append(ExplainLine(key, 0, amount, source="total"))
        elif key == "gross":
            lines.append(ExplainLine(key, 1, amount, source="entered"))
        elif rate_name is None or base is None:
            lines.append(ExplainLine(key, sign, amount, source="entered"))
        else:
            rate = to_decimal(getattr(rates, rate_name))
            follows = percent_of(getattr(result, base), rate) == amount
            lines.append(
                ExplainLine(key, sign, amount, rate if follows else None,
                            base if follows else None, "rate" if follows else "entered")
            )  # fmt: skip
    return lines


def explained_total(lines: list[ExplainLine]) -> Decimal:
    """Sum of the signed lines (equals the claim's payable)."""
    return sum((line.sign * line.amount for line in lines), ZERO)

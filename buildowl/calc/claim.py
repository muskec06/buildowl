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

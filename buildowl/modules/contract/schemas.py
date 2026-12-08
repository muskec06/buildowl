"""contract pydantic schemas (service/API input and output). Money is Decimal, never float."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from buildowl.calc import DurationStatus, WarningCode


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("amounts must be strings or Decimal, not float")
    return value


Money = Annotated[Decimal, BeforeValidator(_no_float), Field(max_digits=18, decimal_places=2, ge=0)]
Rate = Annotated[
    Decimal, BeforeValidator(_no_float), Field(max_digits=9, decimal_places=6, ge=0, le=1)
]


class _Input(BaseModel):
    # Floats are refused (see _no_float): amounts arrive as strings or Decimal.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ContractCreate(_Input):
    project_id: uuid.UUID
    number: Annotated[str, Field(min_length=1, max_length=32)]
    party_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    contract_date: date | None = None
    site_handover_date: date | None = None
    end_date: date | None = None
    amount: Money
    extra_work: Money = Decimal(0)
    advance: Money = Decimal(0)
    barter_amount: Money = Decimal(0)
    special_terms: str | None = None
    retention_rate: Rate | None = None
    overhead_rate: Rate | None = None
    vat_rate: Rate | None = None
    withholding_rate: Rate | None = None
    stamp_rate: Rate | None = None


class ClaimCreate(_Input):
    period_end: date
    claim_no: Annotated[str, Field(max_length=32)] | None = None
    gross: Money
    barter: Money = Decimal(0)
    other: Money = Decimal(0)
    other_note: str | None = None
    note: str | None = None
    retention_manual: Money | None = None
    overhead_manual: Money | None = None
    advance_offset_manual: Money | None = None
    stamp_manual: Money | None = None
    vat_manual: Money | None = None
    withholding_manual: Money | None = None


class ContractSummaryOut(BaseModel):
    contract_id: uuid.UUID
    current_amount: Decimal
    total_gross: Decimal
    remaining: Decimal
    completion: Decimal
    total_retention: Decimal
    total_overhead: Decimal
    total_stamp: Decimal
    total_other: Decimal
    other_deductions: Decimal
    advance_paid: Decimal
    advance_offset: Decimal
    remaining_advance: Decimal
    barter_deducted: Decimal
    remaining_barter: Decimal
    total_payable: Decimal
    claim_payments: Decimal
    remaining_debt: Decimal
    duration_status: DurationStatus | None
    warnings: list[WarningCode]

"""contract pydantic schemas (service/API input and output). Money is Decimal, never float."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from buildowl.calc import DurationStatus, WarningCode
from buildowl.core.permissions import AMOUNT


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("amounts must be strings or Decimal, not float")
    return value


Money = Annotated[Decimal, BeforeValidator(_no_float), Field(max_digits=18, decimal_places=2, ge=0)]
Rate = Annotated[
    Decimal, BeforeValidator(_no_float), Field(max_digits=9, decimal_places=6, ge=0, le=1)
]


AmountOut = Annotated[Decimal | None, AMOUNT]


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


class ContractUpdate(_Input):
    """Draft change: only the fields sent are applied (project cannot change)."""

    number: Annotated[str, Field(min_length=1, max_length=32)] | None = None
    party_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    contract_date: date | None = None
    site_handover_date: date | None = None
    end_date: date | None = None
    amount: Money | None = None
    extra_work: Money | None = None
    advance: Money | None = None
    barter_amount: Money | None = None
    special_terms: str | None = None
    retention_rate: Rate | None = None
    overhead_rate: Rate | None = None
    vat_rate: Rate | None = None
    withholding_rate: Rate | None = None
    stamp_rate: Rate | None = None

    @model_validator(mode="after")
    def _required_not_null(self) -> ContractUpdate:
        for name in ("number", "party_id", "amount", "extra_work", "advance", "barter_amount"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ContractFilter(BaseModel):
    project_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    status: Literal["draft", "pending", "approved", "cancelled"] | None = None
    updated_after: datetime | None = None


class ContractOut(BaseModel):
    """A contract row; money is None without core.amounts.read."""

    id: uuid.UUID
    project_id: uuid.UUID
    number: str
    party_id: uuid.UUID
    unit_id: uuid.UUID | None
    contract_date: date | None
    site_handover_date: date | None
    end_date: date | None
    amount: AmountOut
    extra_work: AmountOut
    advance: AmountOut
    barter_amount: AmountOut
    special_terms: str | None
    retention_rate: Decimal | None
    overhead_rate: Decimal | None
    vat_rate: Decimal | None
    withholding_rate: Decimal | None
    stamp_rate: Decimal | None
    document_id: uuid.UUID
    number_series: str | None  # document number, e.g. SOZ-2026-0001
    status: str
    changed_at: datetime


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
    """Money fields are None when the caller lacks core.amounts.read (masked)."""

    contract_id: uuid.UUID
    current_amount: AmountOut
    total_gross: AmountOut
    remaining: AmountOut
    completion: Decimal
    total_retention: AmountOut
    total_overhead: AmountOut
    total_stamp: AmountOut
    total_other: AmountOut
    other_deductions: AmountOut
    advance_paid: AmountOut
    advance_offset: AmountOut
    remaining_advance: AmountOut
    barter_deducted: AmountOut
    remaining_barter: AmountOut
    total_payable: AmountOut
    claim_payments: AmountOut
    remaining_debt: AmountOut
    duration_status: DurationStatus | None
    warnings: list[WarningCode]


class ClaimWarning(StrEnum):
    """Claim-order warnings (module level; contract warnings come from calc)."""

    PERIOD_DUPLICATE = "claim_period_duplicate"
    PERIOD_BEFORE_LAST = "claim_period_before_last"


class ClaimUpdate(_Input):
    """Draft change: fields sent are applied; `*_manual` null clears the override."""

    period_end: date | None = None
    claim_no: Annotated[str, Field(max_length=32)] | None = None
    gross: Money | None = None
    barter: Money | None = None
    other: Money | None = None
    other_note: str | None = None
    note: str | None = None
    retention_manual: Money | None = None
    overhead_manual: Money | None = None
    advance_offset_manual: Money | None = None
    stamp_manual: Money | None = None
    vat_manual: Money | None = None
    withholding_manual: Money | None = None

    @model_validator(mode="after")
    def _required_not_null(self) -> ClaimUpdate:
        for name in ("period_end", "gross", "barter", "other"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ClaimFilter(BaseModel):
    contract_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    period_from: date | None = None
    period_to: date | None = None
    status: Literal["draft", "pending", "approved", "cancelled"] | None = None
    updated_after: datetime | None = None


class ClaimCalcOut(BaseModel):
    """Calculated claim line (calc); money is None without core.amounts.read."""

    gross: AmountOut
    retention: AmountOut
    overhead: AmountOut
    advance_offset: AmountOut
    barter: AmountOut
    stamp: AmountOut
    other: AmountOut
    total_deductions: AmountOut
    net: AmountOut
    vat: AmountOut
    withholding: AmountOut
    payable: AmountOut


class ClaimOut(ClaimCalcOut):
    id: uuid.UUID
    project_id: uuid.UUID
    contract_id: uuid.UUID
    contract_number: str
    party_id: uuid.UUID
    period_end: date
    claim_no: str | None
    other_note: str | None
    note: str | None
    retention_manual: AmountOut
    overhead_manual: AmountOut
    advance_offset_manual: AmountOut
    stamp_manual: AmountOut
    vat_manual: AmountOut
    withholding_manual: AmountOut
    document_id: uuid.UUID
    number_series: str | None
    status: str
    changed_at: datetime


class ClaimPreviewOut(BaseModel):
    result: ClaimCalcOut
    warnings: list[str]

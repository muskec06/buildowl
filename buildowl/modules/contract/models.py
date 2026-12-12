"""contract tables: OrgScoped + Base; table names start with `contract_`."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped

MONEY = Numeric(18, 2)
RATE = Numeric(9, 6)


class Contract(OrgScoped, Base):
    """Rates are optional overrides; empty means the project/org parameter applies."""

    __tablename__ = "contract_contract"
    __table_args__ = (
        UniqueConstraint("project_id", "number"),
        CheckConstraint("amount >= 0", name="amount_non_negative"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    number: Mapped[str] = mapped_column(String(32))
    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT")
    )
    contract_date: Mapped[date | None]
    site_handover_date: Mapped[date | None]
    end_date: Mapped[date | None]
    amount: Mapped[Decimal] = mapped_column(MONEY)
    extra_work: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0), server_default=text("0"))
    advance: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0), server_default=text("0"))
    barter_amount: Mapped[Decimal] = mapped_column(
        MONEY, default=Decimal(0), server_default=text("0")
    )
    special_terms: Mapped[str | None] = mapped_column(Text)
    retention_rate: Mapped[Decimal | None] = mapped_column(RATE)
    overhead_rate: Mapped[Decimal | None] = mapped_column(RATE)
    vat_rate: Mapped[Decimal | None] = mapped_column(RATE)
    withholding_rate: Mapped[Decimal | None] = mapped_column(RATE)
    stamp_rate: Mapped[Decimal | None] = mapped_column(RATE)


class Claim(OrgScoped, Base):
    """Progress payment line. `*_manual` are user-entered values that replace the calculated
    ones; the other amount columns are calc results stored at save time."""

    __tablename__ = "contract_claim"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contract_contract.id", ondelete="RESTRICT"), index=True
    )
    period_end: Mapped[date]
    claim_no: Mapped[str | None] = mapped_column(String(32))
    gross: Mapped[Decimal] = mapped_column(MONEY)
    barter: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0), server_default=text("0"))
    other: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0), server_default=text("0"))
    other_note: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)

    retention_manual: Mapped[Decimal | None] = mapped_column(MONEY)
    overhead_manual: Mapped[Decimal | None] = mapped_column(MONEY)
    advance_offset_manual: Mapped[Decimal | None] = mapped_column(MONEY)
    stamp_manual: Mapped[Decimal | None] = mapped_column(MONEY)
    vat_manual: Mapped[Decimal | None] = mapped_column(MONEY)
    withholding_manual: Mapped[Decimal | None] = mapped_column(MONEY)

    retention: Mapped[Decimal] = mapped_column(MONEY)
    overhead: Mapped[Decimal] = mapped_column(MONEY)
    advance_offset: Mapped[Decimal] = mapped_column(MONEY)
    stamp: Mapped[Decimal] = mapped_column(MONEY)
    total_deductions: Mapped[Decimal] = mapped_column(MONEY)
    net: Mapped[Decimal] = mapped_column(MONEY)
    vat: Mapped[Decimal] = mapped_column(MONEY)
    withholding: Mapped[Decimal] = mapped_column(MONEY)
    payable: Mapped[Decimal] = mapped_column(MONEY)


class ExtraWork(OrgScoped, Base):
    """Extra work order (document `contract.extra_work`): once approved, `amount` adds to the
    contract's current amount (negative = work removed). The contract row never changes."""

    __tablename__ = "contract_extra_work"
    __table_args__ = (CheckConstraint("amount <> 0", name="amount_not_zero"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contract_contract.id", ondelete="RESTRICT"), index=True
    )
    order_date: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(MONEY)
    description: Mapped[str] = mapped_column(Text)


class RetentionRelease(OrgScoped, Base):
    """Return of withheld retention (document `contract.retention_release`); once approved it
    is a payment target (finance) for `amount`."""

    __tablename__ = "contract_retention_release"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contract_contract.id", ondelete="RESTRICT"), index=True
    )
    release_date: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(MONEY)
    note: Mapped[str | None] = mapped_column(Text)


class FinalAccount(OrgScoped, Base):
    """Final account (document `contract.final_account`): the contract's figures on the
    account date (calc.closeout, stored when drafted and again on submit). An approved final
    account closes the contract: no more claims or extra work."""

    __tablename__ = "contract_final_account"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contract_contract.id", ondelete="RESTRICT"), index=True
    )
    account_date: Mapped[date]
    note: Mapped[str | None] = mapped_column(Text)
    current_amount: Mapped[Decimal] = mapped_column(MONEY)
    total_gross: Mapped[Decimal] = mapped_column(MONEY)
    unbilled: Mapped[Decimal] = mapped_column(MONEY)
    total_retention: Mapped[Decimal] = mapped_column(MONEY)
    retention_released: Mapped[Decimal] = mapped_column(MONEY)
    retention_held: Mapped[Decimal] = mapped_column(MONEY)
    remaining_advance: Mapped[Decimal] = mapped_column(MONEY)
    remaining_barter: Mapped[Decimal] = mapped_column(MONEY)
    total_payable: Mapped[Decimal] = mapped_column(MONEY)
    claim_payments: Mapped[Decimal] = mapped_column(MONEY)
    remaining_debt: Mapped[Decimal] = mapped_column(MONEY)
    release_payments: Mapped[Decimal] = mapped_column(MONEY)
    release_debt: Mapped[Decimal] = mapped_column(MONEY)
    balance: Mapped[Decimal] = mapped_column(MONEY)
    notes: Mapped[str] = mapped_column(String(200), default="", server_default="")

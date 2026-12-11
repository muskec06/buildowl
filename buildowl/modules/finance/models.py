"""finance tables: OrgScoped + Base; table names start with `finance_`."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped

MONEY = Numeric(18, 2)


class Payment(OrgScoped, Base):
    """A payment to a party (VAT included). Its document carries number and status."""

    __tablename__ = "finance_payment"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    payment_date: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(MONEY)
    method: Mapped[str] = mapped_column(String(16))
    reference: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)


class Allocation(OrgScoped, Base):
    """Part of a payment settling a target of another module (claim, contract advance).

    `target_id` / `contract_id` point into the owner module: no foreign key across modules;
    finance vetoes cancelling a target that live allocations still settle (D-103)."""

    __tablename__ = "finance_allocation"
    __table_args__ = (
        UniqueConstraint("payment_id", "kind", "target_id"),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint(
            "kind = 'purchase_order' OR contract_id IS NOT NULL", name="contract_unless_order"
        ),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("finance_payment.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16))
    target_id: Mapped[uuid.UUID] = mapped_column(index=True)
    contract_id: Mapped[uuid.UUID | None] = mapped_column(index=True)  # None: purchase order
    amount: Mapped[Decimal] = mapped_column(MONEY)


class Cheque(OrgScoped, Base):
    """A cheque we issued or received. `party_id`: counterparty (payee of ours, drawer's
    side of a received one, or whom it was endorsed to). `payment_id`: the payment it
    settles (method cheque), at most one cheque per payment. Status changes go through
    the service (calc state machine) and are kept in finance_cheque_event."""

    __tablename__ = "finance_cheque"
    __table_args__ = (
        UniqueConstraint("payment_id"),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint(
            "kind = 'purchase_order' OR contract_id IS NOT NULL", name="contract_unless_order"
        ),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    direction: Mapped[str] = mapped_column(String(16))
    bank: Mapped[str] = mapped_column(String(120))
    cheque_no: Mapped[str] = mapped_column(String(32))
    drawer: Mapped[str] = mapped_column(String(300))  # keşideci
    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    due_date: Mapped[date] = mapped_column(index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    status: Mapped[str] = mapped_column(String(16), index=True)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("finance_payment.id", ondelete="RESTRICT")
    )
    note: Mapped[str | None] = mapped_column(Text)


class ChequeEvent(OrgScoped, Base):
    """One status change of a cheque: when it happened (`on`, local day) and who recorded it."""

    __tablename__ = "finance_cheque_event"

    cheque_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("finance_cheque.id", ondelete="CASCADE"), index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(16))
    to_status: Mapped[str] = mapped_column(String(16))
    on: Mapped[date]
    party_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT")
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_user.id", ondelete="SET NULL")
    )
    note: Mapped[str | None] = mapped_column(Text)

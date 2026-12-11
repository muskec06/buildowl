"""cost tables: OrgScoped + Base; table names start with `cost_`."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped


class Budget(OrgScoped, Base):
    """A project budget (VAT excluded); its document carries number and approval.

    A revision is a new budget pointing at the one it replaces; the current budget of a
    project is its last approved one."""

    __tablename__ = "cost_budget"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    revision_of: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cost_budget.id", ondelete="RESTRICT")
    )
    description: Mapped[str | None] = mapped_column(Text)


class BudgetLine(OrgScoped, Base):
    __tablename__ = "cost_budget_line"
    __table_args__ = (
        UniqueConstraint("budget_id", "cost_code_id"),
        CheckConstraint("amount >= 0", name="amount_not_negative"),
    )

    budget_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cost_budget.id", ondelete="CASCADE"), index=True
    )
    cost_code_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    note: Mapped[str | None] = mapped_column(String(300))


class Expense(OrgScoped, Base):
    """A cost without contract or order (small purchase, fee, invoice); approval document.

    `net` is VAT excluded; the VAT-included amount (calc.cost.expense_amount) is what a
    payment settles when the expense names a firm."""

    __tablename__ = "cost_expense"
    __table_args__ = (
        CheckConstraint("net > 0", name="net_positive"),
        CheckConstraint("vat_rate >= 0 AND vat_rate <= 1", name="vat_rate_range"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    expense_date: Mapped[date]
    cost_code_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT"), index=True
    )
    party_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    description: Mapped[str] = mapped_column(String(300))
    net: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    vat_rate: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    reference: Mapped[str | None] = mapped_column(String(64))  # invoice / receipt number

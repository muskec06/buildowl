"""cost tables: OrgScoped + Base; table names start with `cost_`."""

from __future__ import annotations

import uuid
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

"""schedule tables: OrgScoped + Base; table names start with `schedule_`."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped


class SchedulePlan(OrgScoped, Base):
    """A project's work calendar: start day, whether Saturday works, holidays; and when the
    baseline was last saved."""

    __tablename__ = "schedule_plan"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), unique=True
    )
    start_date: Mapped[date] = mapped_column(Date)
    work_saturday: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    holidays: Mapped[list[date]] = mapped_column(
        ARRAY(Date), default=list, server_default=text("'{}'")
    )
    baseline_saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Activity(OrgScoped, Base):
    """An activity of the plan. `planned_*`, `total_float` and `critical` are computed from
    durations and links (calc.schedule) after every change; `baseline_*` is the saved copy;
    `actual_*` is what happened."""

    __tablename__ = "schedule_activity"
    __table_args__ = (
        UniqueConstraint("project_id", "code"),
        CheckConstraint("duration >= 0", name="duration_not_negative"),
        CheckConstraint(
            "actual_start IS NULL OR actual_finish IS NULL OR actual_start <= actual_finish",
            name="actual_order",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(300))
    work_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT"), index=True
    )
    duration: Mapped[int] = mapped_column(SmallInteger)
    weight: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    not_before: Mapped[date | None] = mapped_column(Date)
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    planned_start: Mapped[date | None] = mapped_column(Date)
    planned_finish: Mapped[date | None] = mapped_column(Date)
    total_float: Mapped[int | None] = mapped_column(SmallInteger)
    critical: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    baseline_start: Mapped[date | None] = mapped_column(Date)
    baseline_finish: Mapped[date | None] = mapped_column(Date)
    actual_start: Mapped[date | None] = mapped_column(Date)
    actual_finish: Mapped[date | None] = mapped_column(Date)


class Dependency(OrgScoped, Base):
    """predecessor → successor link: FS / SS / FF with a lag in work days (negative = lead)."""

    __tablename__ = "schedule_dependency"
    __table_args__ = (
        UniqueConstraint("predecessor_id", "successor_id"),
        CheckConstraint("predecessor_id <> successor_id", name="not_self"),
        CheckConstraint("kind IN ('FS','SS','FF')", name="kind_known"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    predecessor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("schedule_activity.id", ondelete="CASCADE"), index=True
    )
    successor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("schedule_activity.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(2), default="FS", server_default="FS")
    lag: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))

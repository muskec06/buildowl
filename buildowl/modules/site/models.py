"""site tables: OrgScoped + Base; table names start with `site_`."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped


class SitePhoto(OrgScoped, Base):
    """A site photo: the image is a core attachment (entity `site.photo`), this row carries
    where/what/when for the gallery.

    `source_sha256` is the hash of the bytes the client sent (the stored file is stamped with
    EXIF, so its hash differs): a retried upload finds the photo it already made."""

    __tablename__ = "site_photo"
    __table_args__ = (
        UniqueConstraint("project_id", "source_sha256"),
        Index("ix_site_photo_project_taken", "project_id", "taken_at"),
        Index("ix_site_photo_tags", "tags", postgresql_using="gin"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT")
    )
    # Deferred: deleting a photo removes the attachment first (its owner check needs the
    # photo), then the photo, in one transaction.
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_attachment.id", deferrable=True, initially="DEFERRED"), unique=True
    )
    source_sha256: Mapped[str] = mapped_column(String(64))
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_location.id", ondelete="RESTRICT")
    )
    work_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT")
    )
    cost_code_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT")
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), default=list, server_default=text("'{}'")
    )
    note: Mapped[str | None] = mapped_column(String(500))


WEATHER = ("sunny", "cloudy", "rainy", "snowy", "windy", "foggy")


class DailyReport(OrgScoped, Base):
    """A site manager's report of one day; its document (site.daily_report) carries number
    and approval. A project has at most one live (not cancelled) report per day."""

    __tablename__ = "site_daily_report"
    __table_args__ = (
        Index("ix_site_daily_report_project_date", "project_id", "report_date"),
        CheckConstraint(
            "weather IS NULL OR weather IN ('sunny','cloudy','rainy','snowy','windy','foggy')",
            name="weather_known",
        ),
        CheckConstraint(
            "temp_min IS NULL OR temp_max IS NULL OR temp_min <= temp_max", name="temp_order"
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT")
    )
    report_date: Mapped[date] = mapped_column(Date)
    weather: Mapped[str | None] = mapped_column(String(16))
    temp_min: Mapped[int | None] = mapped_column(SmallInteger)
    temp_max: Mapped[int | None] = mapped_column(SmallInteger)
    work_done: Mapped[str | None] = mapped_column(Text)
    obstacles: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)


class DailyCrew(OrgScoped, Base):
    """People on site that day: a trade (and the subcontractor, if any) with a head count."""

    __tablename__ = "site_daily_crew"
    __table_args__ = (CheckConstraint("headcount > 0", name="headcount_positive"),)

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("site_daily_report.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    trade: Mapped[str] = mapped_column(String(100))
    party_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT")
    )
    headcount: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(String(200))


class DailyEquipment(OrgScoped, Base):
    """Machines on site that day."""

    __tablename__ = "site_daily_equipment"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("site_daily_report.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    name: Mapped[str] = mapped_column(String(100))
    quantity: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(String(200))


class ProgressEntry(OrgScoped, Base):
    """A work item's cumulative state on the report's day: quantity done so far or a
    percentage (exactly one). It counts once the report is approved (D-121)."""

    __tablename__ = "site_progress_entry"
    __table_args__ = (
        UniqueConstraint("report_id", "work_item_id"),
        CheckConstraint("(quantity IS NULL) <> (percent IS NULL)", name="quantity_or_percent"),
        CheckConstraint("quantity IS NULL OR quantity >= 0", name="quantity_not_negative"),
        CheckConstraint("percent IS NULL OR percent BETWEEN 0 AND 100", name="percent_range"),
    )

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("site_daily_report.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    work_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 3))
    percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    reason: Mapped[str | None] = mapped_column(String(300))


PUNCH_STATUSES = ("open", "resolved", "closed")


class PunchItem(OrgScoped, Base):
    """A defect or unfinished job on site (punch list) with the firm responsible for it.

    Status: open → resolved (the firm says it is fixed) → closed (checked); a resolved item
    can be sent back and a closed one reopened. `seq` numbers items per project (EI-0001)."""

    __tablename__ = "site_punch_item"
    __table_args__ = (
        UniqueConstraint("project_id", "seq"),
        Index("ix_site_punch_item_project_status", "project_id", "status"),
        CheckConstraint("status IN ('open','resolved','closed')", name="status_known"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT")
    )
    seq: Mapped[int] = mapped_column()
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_location.id", ondelete="RESTRICT")
    )
    work_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT")
    )
    party_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PunchEvent(OrgScoped, Base):
    """One step of a punch item's history: created or moved between statuses, with a note."""

    __tablename__ = "site_punch_event"

    punch_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("site_punch_item.id", ondelete="CASCADE"), index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(16))
    to_status: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(String(500))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class PunchPhoto(OrgScoped, Base):
    """A site photo attached to a punch item; `stage` is the status it documents (the defect
    when open, the fix when resolved). A linked photo cannot be deleted."""

    __tablename__ = "site_punch_photo"
    __table_args__ = (UniqueConstraint("punch_item_id", "photo_id"),)

    punch_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("site_punch_item.id", ondelete="CASCADE"), index=True
    )
    photo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("site_photo.id", ondelete="RESTRICT"), index=True
    )
    stage: Mapped[str] = mapped_column(String(16))

"""site tables: OrgScoped + Base; table names start with `site_`."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, Uuid, text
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

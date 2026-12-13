"""assistant tables: OrgScoped + Base; table names start with `assistant_`."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped


class AssistantUsage(OrgScoped, Base):
    """Questions and tokens per user and local day (the daily limits read this)."""

    __tablename__ = "assistant_usage"
    __table_args__ = (UniqueConstraint("org_id", "user_id", "day"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    questions: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))

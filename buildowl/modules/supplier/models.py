"""supplier tables: OrgScoped + Base; table names start with `supplier_`.

They extend the core company card (`core_party`) without changing it."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import ARRAY, JSON, ForeignKey, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped


class SupplierProfile(OrgScoped, Base):
    """Supplier/subcontractor details of a company card (1─1)."""

    __tablename__ = "supplier_profile"

    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), unique=True
    )
    tax_office: Mapped[str | None] = mapped_column(String(120))
    iban: Mapped[str | None] = mapped_column(String(34))
    payment_terms: Mapped[str | None] = mapped_column(String(200))
    categories: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), default=list, server_default=text("'{}'")
    )


class SupplierContact(OrgScoped, Base):
    """A person to call at the firm."""

    __tablename__ = "supplier_contact"

    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    title: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(320))
    note: Mapped[str | None] = mapped_column(Text)


class SupplierDocument(OrgScoped, Base):
    """A firm document the company keeps track of (tax certificate, insurance ...) with its
    validity; the file itself is attached separately."""

    __tablename__ = "supplier_document"

    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    kind: Mapped[str] = mapped_column(String(32))
    reference: Mapped[str | None] = mapped_column(String(64))
    issued_on: Mapped[date | None]
    valid_until: Mapped[date | None]
    note: Mapped[str | None] = mapped_column(Text)


class SupplierEvaluation(OrgScoped, Base):
    """A firm's performance in a project: criterion scores 1–5 (`scores`: code -> score), an
    optional document it is about (order, contract ...), a note and who evaluated."""

    __tablename__ = "supplier_evaluation"

    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_document.id", ondelete="RESTRICT")
    )
    evaluated_on: Mapped[date]
    scores: Mapped[dict[str, Any]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    note: Mapped[str | None] = mapped_column(Text)
    evaluator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_user.id", ondelete="SET NULL")
    )

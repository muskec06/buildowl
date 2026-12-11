"""procurement tables: OrgScoped + Base; table names start with `procurement_`."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, OrgScoped

QUANTITY = Numeric(18, 3)
PRICE = Numeric(18, 4)
RATE = Numeric(9, 6)


class Request(OrgScoped, Base):
    """A purchase request of a project; its document carries number and approval."""

    __tablename__ = "procurement_request"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    request_date: Mapped[date]
    needed_by: Mapped[date | None]
    description: Mapped[str | None] = mapped_column(Text)


class RequestLine(OrgScoped, Base):
    __tablename__ = "procurement_request_line"
    __table_args__ = (
        UniqueConstraint("request_id", "position"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_request.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    description: Mapped[str] = mapped_column(String(300))
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit: Mapped[str] = mapped_column(String(16))
    cost_code_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT")
    )
    work_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT")
    )


class Quote(OrgScoped, Base):
    """A supplier's offer for an approved request (a record, not an approval document)."""

    __tablename__ = "procurement_quote"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_request.id", ondelete="RESTRICT"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    quote_date: Mapped[date]
    valid_until: Mapped[date | None]
    reference: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)


class QuoteLine(OrgScoped, Base):
    __tablename__ = "procurement_quote_line"
    __table_args__ = (
        UniqueConstraint("quote_id", "request_line_id"),
        CheckConstraint("unit_price >= 0", name="price_not_negative"),
        CheckConstraint("vat_rate >= 0 AND vat_rate <= 1", name="vat_rate_range"),
    )

    quote_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_quote.id", ondelete="CASCADE"), index=True
    )
    request_line_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_request_line.id", ondelete="RESTRICT"), index=True
    )
    unit_price: Mapped[Decimal] = mapped_column(PRICE)
    vat_rate: Mapped[Decimal] = mapped_column(RATE)


class Order(OrgScoped, Base):
    """A purchase order to a supplier; its document (SPR) carries number and approval.

    Made from a quote (lines and prices copied) or entered directly (no request)."""

    __tablename__ = "procurement_order"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    party_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_party.id", ondelete="RESTRICT"), index=True
    )
    request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("procurement_request.id", ondelete="RESTRICT"), index=True
    )
    quote_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("procurement_quote.id", ondelete="RESTRICT"), index=True
    )
    order_date: Mapped[date]
    delivery_due: Mapped[date | None]
    note: Mapped[str | None] = mapped_column(Text)


class OrderLine(OrgScoped, Base):
    __tablename__ = "procurement_order_line"
    __table_args__ = (
        UniqueConstraint("order_id", "position"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="price_not_negative"),
        CheckConstraint("vat_rate >= 0 AND vat_rate <= 1", name="vat_rate_range"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_order.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    request_line_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("procurement_request_line.id", ondelete="RESTRICT"), index=True
    )
    description: Mapped[str] = mapped_column(String(300))
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit: Mapped[str] = mapped_column(String(16))
    unit_price: Mapped[Decimal] = mapped_column(PRICE)
    vat_rate: Mapped[Decimal] = mapped_column(RATE)
    cost_code_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT")
    )
    work_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT")
    )


class Delivery(OrgScoped, Base):
    """Goods received against an approved order (a record): date, waybill, line quantities."""

    __tablename__ = "procurement_delivery"

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_order.id", ondelete="RESTRICT"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    delivered_on: Mapped[date]
    waybill_no: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)


class DeliveryLine(OrgScoped, Base):
    __tablename__ = "procurement_delivery_line"
    __table_args__ = (
        UniqueConstraint("delivery_id", "order_line_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    delivery_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_delivery.id", ondelete="CASCADE"), index=True
    )
    order_line_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("procurement_order_line.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)

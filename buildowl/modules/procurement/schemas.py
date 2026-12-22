"""procurement request/response models. Money and prices are hidden without
core.amounts.read (`AmountOut`, masked in the API)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)

from buildowl.calc.procurement import quantity, unit_price
from buildowl.core.api.documents import DocumentOut
from buildowl.core.listing import ListView
from buildowl.core.permissions import AMOUNT


def _no_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError("numbers must be strings or Decimal, not float")
    return value


AmountOut = Annotated[Decimal | None, AMOUNT]
Quantity = Annotated[Decimal, BeforeValidator(_no_float), AfterValidator(quantity)]
UnitPrice = Annotated[Decimal, BeforeValidator(_no_float), AfterValidator(unit_price)]
Rate = Annotated[
    Decimal, BeforeValidator(_no_float), Field(max_digits=9, decimal_places=6, ge=0, le=1)
]
Status = Literal["draft", "pending", "approved", "cancelled"]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


# --- requests ----------------------------------------------------------------------------


class RequestLineIn(_Input):
    description: Annotated[str, Field(min_length=1, max_length=300)]
    quantity: Quantity
    unit: Annotated[str, Field(min_length=1, max_length=16)]
    cost_code_id: uuid.UUID
    work_item_id: uuid.UUID | None = None


Lines = Annotated[list[RequestLineIn], Field(min_length=1, max_length=200)]


class RequestCreate(_Input):
    project_id: uuid.UUID
    request_date: date
    needed_by: date | None = None
    description: Annotated[str, Field(max_length=2000)] | None = None
    lines: Lines


class RequestUpdate(_Input):
    """PATCH a draft; `lines` replaces every line (positions follow the list order)."""

    request_date: date | None = None
    needed_by: date | None = None
    description: Annotated[str, Field(max_length=2000)] | None = None
    lines: Lines | None = None


class RequestLineOut(BaseModel):
    id: uuid.UUID
    position: int
    description: str
    quantity: Decimal
    unit: str
    cost_code_id: uuid.UUID
    work_item_id: uuid.UUID | None


class RequestOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    request_date: date
    needed_by: date | None
    description: str | None
    document_id: uuid.UUID
    number_series: str | None
    status: str
    line_count: int
    changed_at: datetime


class RequestDetailOut(BaseModel):
    request: RequestOut
    document: DocumentOut
    lines: list[RequestLineOut]


class RequestFilter(ListView):
    project_id: uuid.UUID | None = None
    status: Status | None = None
    date_from: date | None = None
    date_to: date | None = None
    updated_after: datetime | None = None


# --- quotes ------------------------------------------------------------------------------


class QuoteLineIn(_Input):
    request_line_id: uuid.UUID
    unit_price: UnitPrice
    vat_rate: Rate = Decimal("0.20")


QuoteLines = Annotated[list[QuoteLineIn], Field(min_length=1, max_length=200)]


class QuoteCreate(_Input):
    request_id: uuid.UUID
    party_id: uuid.UUID
    quote_date: date
    valid_until: date | None = None
    reference: Annotated[str, Field(max_length=64)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None
    lines: QuoteLines


class QuoteUpdate(_Input):
    """PATCH; `lines` replaces every quoted line."""

    party_id: uuid.UUID | None = None
    quote_date: date | None = None
    valid_until: date | None = None
    reference: Annotated[str, Field(max_length=64)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None
    lines: QuoteLines | None = None


class QuoteLineOut(BaseModel):
    request_line_id: uuid.UUID
    unit_price: AmountOut
    vat_rate: Decimal
    net: AmountOut
    vat: AmountOut
    gross: AmountOut


class QuoteOut(BaseModel):
    """`complete`: every request line is quoted."""

    id: uuid.UUID
    request_id: uuid.UUID
    project_id: uuid.UUID
    party_id: uuid.UUID
    quote_date: date
    valid_until: date | None
    reference: str | None
    note: str | None
    net: AmountOut
    vat: AmountOut
    gross: AmountOut
    complete: bool
    changed_at: datetime


class QuoteDetailOut(BaseModel):
    quote: QuoteOut
    lines: list[QuoteLineOut]


# --- comparison --------------------------------------------------------------------------


class ComparedQuote(BaseModel):
    """`cheapest`: lowest net total among complete quotes; `ordered`: a live order was made
    from it, so it is no longer changed or deleted."""

    quote_id: uuid.UUID
    party_id: uuid.UUID
    quote_date: date
    valid_until: date | None
    net: AmountOut
    gross: AmountOut
    complete: bool
    cheapest: bool
    ordered: bool


class Offer(BaseModel):
    """One quote's price for a request line; `cheapest`: lowest unit price for that line."""

    quote_id: uuid.UUID
    unit_price: AmountOut
    net: AmountOut
    cheapest: bool


class ComparedLine(BaseModel):
    """`offers` follow the order of `ComparisonOut.quotes`; None = not offered."""

    request_line_id: uuid.UUID
    position: int
    description: str
    quantity: Decimal
    unit: str
    offers: list[Offer | None]


class ComparisonOut(BaseModel):
    request_id: uuid.UUID
    quotes: list[ComparedQuote]
    lines: list[ComparedLine]


# --- orders ------------------------------------------------------------------------------


class OrderLineIn(_Input):
    """A directly entered order line (orders made from a quote copy the quote's lines)."""

    description: Annotated[str, Field(min_length=1, max_length=300)]
    quantity: Quantity
    unit: Annotated[str, Field(min_length=1, max_length=16)]
    unit_price: UnitPrice
    vat_rate: Rate = Decimal("0.20")
    cost_code_id: uuid.UUID
    work_item_id: uuid.UUID | None = None


OrderLines = Annotated[list[OrderLineIn], Field(min_length=1, max_length=200)]


class OrderCreate(_Input):
    """Either `quote_id` (project, firm, request and lines come from the quote) or
    `project_id` + `party_id` + `lines` (a direct order)."""

    quote_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    order_date: date
    delivery_due: date | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None
    lines: OrderLines | None = None

    @model_validator(mode="after")
    def _one_source(self) -> OrderCreate:
        direct = (self.project_id, self.party_id, self.lines)
        if self.quote_id is not None and any(v is not None for v in direct):
            raise ValueError("an order from a quote takes project, firm and lines from it")
        if self.quote_id is None and any(v is None for v in direct):
            raise ValueError("a direct order needs project_id, party_id and lines")
        return self


class OrderLineQuantity(_Input):
    id: uuid.UUID
    quantity: Quantity


class OrderUpdate(_Input):
    """PATCH a draft. Quantities of existing lines may change (`quantities`); a direct order
    may also replace all its lines (`lines`)."""

    order_date: date | None = None
    delivery_due: date | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None
    quantities: Annotated[list[OrderLineQuantity], Field(max_length=200)] | None = None
    lines: OrderLines | None = None


class OrderLineOut(BaseModel):
    """`exceeds_request`: live orders of this request line ask for more than was requested."""

    id: uuid.UUID
    position: int
    request_line_id: uuid.UUID | None
    description: str
    quantity: Decimal
    unit: str
    unit_price: AmountOut
    vat_rate: Decimal
    cost_code_id: uuid.UUID
    work_item_id: uuid.UUID | None
    net: AmountOut
    gross: AmountOut
    delivered: Decimal
    open: Decimal
    exceeds_request: bool


class OrderOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    party_id: uuid.UUID
    request_id: uuid.UUID | None
    quote_id: uuid.UUID | None
    order_date: date
    delivery_due: date | None
    note: str | None
    net: AmountOut
    vat: AmountOut
    gross: AmountOut
    document_id: uuid.UUID
    number_series: str | None
    status: str
    fully_delivered: bool
    changed_at: datetime


class OpenOrderOut(BaseModel):
    order: OrderOut
    overdue: bool  # delivery due before today and goods still open


class OpenOrdersOut(BaseModel):
    """Approved orders waiting for goods: `gross` is their VAT-included total."""

    count: int
    overdue: int
    gross: AmountOut
    items: list[OpenOrderOut]


class OrderDetailOut(BaseModel):
    order: OrderOut
    document: DocumentOut
    lines: list[OrderLineOut]


class OrderFilter(ListView):
    project_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    request_id: uuid.UUID | None = None
    status: Status | None = None
    updated_after: datetime | None = None


# --- deliveries --------------------------------------------------------------------------


class DeliveryLineIn(_Input):
    order_line_id: uuid.UUID
    quantity: Quantity


class DeliveryCreate(_Input):
    order_id: uuid.UUID
    delivered_on: date
    waybill_no: Annotated[str, Field(max_length=64)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None
    lines: Annotated[list[DeliveryLineIn], Field(min_length=1, max_length=200)]


class DeliveryLineOut(BaseModel):
    order_line_id: uuid.UUID
    quantity: Decimal


class DeliveryOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    project_id: uuid.UUID
    delivered_on: date
    waybill_no: str | None
    note: str | None
    lines: list[DeliveryLineOut]
    created_at: datetime


class OpenOrdersQuery(BaseModel):
    """Assistant tool input (`procurement.open_orders`)."""

    project_id: uuid.UUID
    limit: int = Field(default=20, ge=1, le=100)

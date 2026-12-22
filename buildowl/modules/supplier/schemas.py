"""supplier request/response models."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from buildowl.core.listing import ListView

DocumentKind = Literal[
    "tax_certificate",  # vergi levhası
    "signature_circular",  # imza sirküleri
    "trade_registry",  # ticaret sicil gazetesi
    "insurance",  # sigorta poliçesi
    "quality_certificate",  # kalite belgesi
    "other",
]
Validity = Literal["valid", "expiring", "expired", "open"]
Email = Annotated[str, Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Category = Annotated[str, Field(min_length=1, max_length=64)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProfileIn(_Input):
    """PUT: the whole profile (absent optional fields are cleared)."""

    tax_office: Annotated[str, Field(max_length=120)] | None = None
    iban: Annotated[str, Field(max_length=34)] | None = None
    payment_terms: Annotated[str, Field(max_length=200)] | None = None
    categories: list[Category] = Field(default_factory=list[str], max_length=20)

    @field_validator("iban")
    @classmethod
    def _iban(cls, value: str | None) -> str | None:
        if value is None:
            return None
        compact = value.replace(" ", "").upper()
        if not compact:
            return None
        if not (15 <= len(compact) <= 34 and compact[:2].isalpha() and compact[2:].isalnum()):
            raise ValueError("invalid IBAN")
        return compact

    @field_validator("categories")
    @classmethod
    def _categories(cls, values: list[str]) -> list[str]:
        seen: dict[str, str] = {}
        for v in values:
            seen.setdefault(v.casefold(), v)
        return sorted(seen.values(), key=str.casefold)


class ProfileOut(BaseModel):
    tax_office: str | None
    iban: str | None
    payment_terms: str | None
    categories: list[str]


class ContactIn(_Input):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    title: Annotated[str, Field(max_length=120)] | None = None
    phone: Annotated[str, Field(max_length=50)] | None = None
    email: Email | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None


class ContactOut(BaseModel):
    id: uuid.UUID
    name: str
    title: str | None
    phone: str | None
    email: str | None
    note: str | None


class SupplierDocumentIn(_Input):
    kind: DocumentKind
    reference: Annotated[str, Field(max_length=64)] | None = None
    issued_on: date | None = None
    valid_until: date | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None


class SupplierDocumentOut(BaseModel):
    id: uuid.UUID
    kind: DocumentKind
    reference: str | None
    issued_on: date | None
    valid_until: date | None
    note: str | None
    validity: Validity


class SupplierFilter(BaseModel):
    role: Annotated[str, Field(max_length=32)] | None = None
    category: Annotated[str, Field(max_length=64)] | None = None
    q: Annotated[str, Field(max_length=100)] | None = None
    documents: Literal["expired", "expiring"] | None = None  # firms with such a document


class SupplierListFilter(SupplierFilter, ListView):
    """The list as the web shows it, for its Excel export."""


class SupplierRow(BaseModel):
    party_id: uuid.UUID
    name: str
    roles: list[str]
    tax_no: str | None
    phone: str | None
    categories: list[str]
    expired_documents: int
    expiring_documents: int
    changed_at: datetime


class SupplierDetail(BaseModel):
    party_id: uuid.UUID
    name: str
    roles: list[str]
    tax_no: str | None
    phone: str | None
    email: str | None
    address: str | None
    note: str | None
    profile: ProfileOut
    contacts: list[ContactOut]
    documents: list[SupplierDocumentOut]


# --- evaluation --------------------------------------------------------------------------


class EvaluationIn(_Input):
    """`scores`: every configured criterion code -> an integer 1–5."""

    project_id: uuid.UUID
    evaluated_on: date
    scores: dict[Annotated[str, Field(max_length=32)], int] = Field(max_length=20)
    document_id: uuid.UUID | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None


class EvaluationOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    document_id: uuid.UUID | None
    evaluated_on: date
    scores: dict[str, int]
    average: Decimal | None
    note: str | None
    evaluator_id: uuid.UUID | None
    evaluator_name: str | None
    created_at: datetime


class DeliveryRecordOut(BaseModel):
    """Approved orders with a due date: how many were (or still are) late, mean delay in days."""

    orders: int
    late: int
    on_time: int
    average_delay: Decimal | None


class EvaluationSummary(BaseModel):
    """`criteria`: the organization's criterion codes (labels: i18n `supplier.criterion.<code>`);
    `delivery`: None when procurement is off."""

    criteria: list[str]
    count: int
    average: Decimal | None
    by_criterion: dict[str, Decimal | None]
    delivery: DeliveryRecordOut | None
    items: list[EvaluationOut]

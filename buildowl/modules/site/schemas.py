"""site pydantic schemas (API input/output)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

MAX_TAGS = 10
TAG_LENGTH = 32


def _lower_tr(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def normalize_tags(tags: list[str]) -> list[str]:
    """Trimmed, single-spaced, Turkish lower case, unique in first-seen order."""
    seen: list[str] = []
    for raw in tags:
        tag = _lower_tr(" ".join(raw.split()))
        if not tag:
            continue
        if len(tag) > TAG_LENGTH:
            raise ValueError(f"tag longer than {TAG_LENGTH} characters")
        if tag not in seen:
            seen.append(tag)
    if len(seen) > MAX_TAGS:
        raise ValueError(f"at most {MAX_TAGS} tags")
    return seen


Tags = Annotated[list[Annotated[str, Field(max_length=64)]], AfterValidator(normalize_tags)]
Note = Annotated[str, Field(max_length=500)]


def _aware(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        raise ValueError("timezone required")
    return value


class PhotoMeta(BaseModel):
    """Upload form fields (multipart, next to `file`); `taken_at` is used when the image has
    no EXIF capture time (the client resizes and so drops EXIF)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    project_id: uuid.UUID
    taken_at: Annotated[datetime | None, AfterValidator(_aware)] = None
    location_id: uuid.UUID | None = None
    work_item_id: uuid.UUID | None = None
    cost_code_id: uuid.UUID | None = None
    tags: Tags = []
    note: Note | None = None


class PhotoUpdate(BaseModel):
    """Only the fields sent change; null clears an optional link or the note."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    location_id: uuid.UUID | None = None
    work_item_id: uuid.UUID | None = None
    cost_code_id: uuid.UUID | None = None
    tags: Tags | None = None
    note: Note | None = None


class PhotoFilter(BaseModel):
    project_id: uuid.UUID
    date_from: date | None = None  # org-local calendar days, inclusive
    date_to: date | None = None
    location_id: uuid.UUID | None = None
    work_item_id: uuid.UUID | None = None
    cost_code_id: uuid.UUID | None = None
    tag: Annotated[str, Field(max_length=64)] | None = None
    uploaded_by: uuid.UUID | None = None


class PhotoOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    attachment_id: uuid.UUID | None
    filename: str | None
    has_thumbnail: bool
    width: int | None
    height: int | None
    latitude: Decimal | None
    longitude: Decimal | None
    taken_at: datetime
    uploaded_by: uuid.UUID | None
    uploader_name: str | None
    location_id: uuid.UUID | None
    work_item_id: uuid.UUID | None
    cost_code_id: uuid.UUID | None
    tags: list[str]
    note: str | None
    created_at: datetime
    updated_at: datetime
    can_edit: bool

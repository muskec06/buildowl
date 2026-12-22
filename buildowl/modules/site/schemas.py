"""site pydantic schemas (API input/output)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from buildowl.core.api.documents import DocumentOut
from buildowl.core.listing import ListView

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


# --- daily report ------------------------------------------------------------------------

Weather = Literal["sunny", "cloudy", "rainy", "snowy", "windy", "foggy"]
Status = Literal["draft", "pending", "approved", "cancelled"]
Temperature = Annotated[int, Field(ge=-60, le=60)]
LongText = Annotated[str, Field(max_length=4000)]
MAX_LINES = 50
MAX_PROGRESS = 200


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CrewIn(_Input):
    trade: Annotated[str, Field(min_length=1, max_length=100)]
    party_id: uuid.UUID | None = None
    headcount: Annotated[int, Field(ge=1, le=10000)]
    note: Annotated[str, Field(max_length=200)] | None = None


class EquipmentIn(_Input):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    quantity: Annotated[int, Field(ge=1, le=10000)]
    note: Annotated[str, Field(max_length=200)] | None = None


Quantity = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=3)]
Percent = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]


class ProgressIn(_Input):
    """A work item's cumulative state on the day: quantity done so far or a percentage."""

    work_item_id: uuid.UUID
    quantity: Quantity | None = None
    percent: Percent | None = None
    reason: Annotated[str, Field(max_length=300)] | None = None

    @model_validator(mode="after")
    def _one_value(self) -> ProgressIn:
        if (self.quantity is None) == (self.percent is None):
            raise ValueError("give either quantity or percent")
        return self


class _ReportFields(_Input):
    weather: Weather | None = None
    temp_min: Temperature | None = None
    temp_max: Temperature | None = None
    work_done: LongText | None = None
    obstacles: LongText | None = None
    note: LongText | None = None
    crew: Annotated[list[CrewIn], Field(max_length=MAX_LINES)] | None = None
    equipment: Annotated[list[EquipmentIn], Field(max_length=MAX_LINES)] | None = None
    progress: Annotated[list[ProgressIn], Field(max_length=MAX_PROGRESS)] | None = None

    @model_validator(mode="after")
    def _unique_items(self) -> _ReportFields:
        items = [p.work_item_id for p in self.progress or []]
        if len(items) != len(set(items)):
            raise ValueError("a work item appears twice in progress")
        return self

    @model_validator(mode="after")
    def _temps(self) -> _ReportFields:
        if (
            self.temp_min is not None
            and self.temp_max is not None
            and self.temp_min > self.temp_max
        ):
            raise ValueError("temp_min above temp_max")
        return self


class DailyReportCreate(_ReportFields):
    project_id: uuid.UUID
    report_date: date


class DailyReportUpdate(_ReportFields):
    """PATCH a draft: fields sent change (null clears); `crew` / `equipment` / `progress`
    replace the lines."""


class CrewOut(BaseModel):
    trade: str
    party_id: uuid.UUID | None
    headcount: int
    note: str | None


class EquipmentOut(BaseModel):
    name: str
    quantity: int
    note: str | None


class ProgressOut(BaseModel):
    """An entry with its work item; `previous_percent` is the approved state before the day
    (null: none); `backwards` marks an entry below it (needs a reason)."""

    work_item_id: uuid.UUID
    code: str
    name: str
    unit: str | None
    planned_quantity: Decimal | None
    quantity: Decimal | None
    percent: Decimal | None
    completion: Decimal
    previous_percent: Decimal | None
    backwards: bool
    reason: str | None


class ProgressItemOut(BaseModel):
    """A leaf work item's latest approved state (null fields: no entry yet)."""

    work_item_id: uuid.UUID
    code: str
    name: str
    unit: str | None
    planned_quantity: Decimal | None
    weight: Decimal | None
    quantity: Decimal | None
    completion: Decimal
    report_id: uuid.UUID | None
    report_date: date | None


class ProgressSummaryOut(BaseModel):
    project_id: uuid.UUID
    as_of: date | None
    physical_percent: Decimal
    reported_at: date | None
    items: list[ProgressItemOut]


class DailyReportOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    report_date: date
    weather: str | None
    temp_min: int | None
    temp_max: int | None
    work_done: str | None
    obstacles: str | None
    note: str | None
    headcount: int
    equipment_count: int
    document_id: uuid.UUID
    number_series: str | None
    status: str
    changed_at: datetime


class DailyReportDetailOut(BaseModel):
    report: DailyReportOut
    document: DocumentOut
    crew: list[CrewOut]
    equipment: list[EquipmentOut]
    progress: list[ProgressOut]
    photos: list[PhotoOut]


class DailyReportFilter(BaseModel):
    project_id: uuid.UUID
    date_from: date | None = None
    date_to: date | None = None
    status: Status | None = None


class ReportListFilter(DailyReportFilter, ListView):
    """The list as the web shows it, for its Excel export."""


# --- punch list --------------------------------------------------------------------------

PunchStatus = Literal["open", "resolved", "closed"]
PunchTitle = Annotated[str, Field(min_length=1, max_length=200)]
PunchNote = Annotated[str, Field(max_length=500)]
PhotoIds = Annotated[list[uuid.UUID], Field(max_length=10)]


class _PunchFields(_Input):
    description: LongText | None = None
    location_id: uuid.UUID | None = None
    work_item_id: uuid.UUID | None = None
    party_id: uuid.UUID | None = None
    due_date: date | None = None


class PunchCreate(_PunchFields):
    project_id: uuid.UUID
    title: PunchTitle
    photo_ids: PhotoIds = []


class PunchUpdate(_PunchFields):
    """PATCH an item that is not closed: fields sent change (null clears)."""

    title: PunchTitle | None = None


class PunchTransition(_Input):
    """Move to `to`; sending back or reopening needs a note. `photo_ids` document the step
    (e.g. the fix when resolving)."""

    to: PunchStatus
    note: PunchNote | None = None
    photo_ids: PhotoIds = []


class PunchPhotosIn(_Input):
    photo_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=10)]


class PunchFilter(BaseModel):
    project_id: uuid.UUID
    status: PunchStatus | None = None
    party_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    overdue: bool = False


class PunchListFilter(PunchFilter, ListView):
    """The list as the web shows it, for its Excel export."""


class PunchOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    code: str
    title: str
    description: str | None
    location_id: uuid.UUID | None
    work_item_id: uuid.UUID | None
    party_id: uuid.UUID | None
    party_name: str | None
    due_date: date | None
    status: str
    overdue: bool
    photo_count: int
    created_by: uuid.UUID | None
    creator_name: str | None
    created_at: datetime
    updated_at: datetime
    status_changed_at: datetime | None
    can_edit: bool
    transitions: list[str]


class PunchPhotoOut(BaseModel):
    stage: str
    photo: PhotoOut


class PunchEventOut(BaseModel):
    from_status: str | None
    to_status: str
    note: str | None
    actor_name: str | None
    at: datetime


class PunchDetailOut(BaseModel):
    item: PunchOut
    photos: list[PunchPhotoOut]
    events: list[PunchEventOut]


class ProgressQuery(BaseModel):
    """Assistant tool input (`site.progress`): latest approved state, or as of a date."""

    project_id: uuid.UUID
    as_of: date | None = None

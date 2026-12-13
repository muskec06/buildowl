"""schedule pydantic schemas (API input/output)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Code = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^\S(.*\S)?$")]
Name = Annotated[str, Field(min_length=1, max_length=300)]
Duration = Annotated[int, Field(ge=0, le=5000)]
Lag = Annotated[int, Field(ge=-1000, le=1000)]
Weight = Annotated[Decimal, Field(ge=0, max_digits=9, decimal_places=6)]
SortOrder = Annotated[int, Field(ge=0, le=100000)]
Kind = Literal["FS", "SS", "FF"]
MAX_HOLIDAYS = 400


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PlanIn(_Input):
    project_id: uuid.UUID
    start_date: date
    work_saturday: bool = False
    holidays: Annotated[list[date], Field(max_length=MAX_HOLIDAYS)] = []


class ActivityIn(_Input):
    project_id: uuid.UUID
    code: Code
    name: Name
    duration: Duration
    work_item_id: uuid.UUID | None = None
    weight: Weight | None = None
    not_before: date | None = None
    sort_order: SortOrder = 0
    actual_start: date | None = None
    actual_finish: date | None = None

    @model_validator(mode="after")
    def _actual_order(self) -> ActivityIn:
        check_actuals(self.actual_start, self.actual_finish)
        return self


class ActivityUpdate(_Input):
    """PATCH: fields sent change; null clears an optional field."""

    code: Code | None = None
    name: Name | None = None
    duration: Duration | None = None
    work_item_id: uuid.UUID | None = None
    weight: Weight | None = None
    not_before: date | None = None
    sort_order: SortOrder | None = None
    actual_start: date | None = None
    actual_finish: date | None = None


def check_actuals(start: date | None, finish: date | None) -> None:
    if finish is not None and start is None:
        raise ValueError("actual_finish needs actual_start")
    if start is not None and finish is not None and finish < start:
        raise ValueError("actual_finish before actual_start")


class DependencyIn(_Input):
    predecessor_id: uuid.UUID
    successor_id: uuid.UUID
    kind: Kind = "FS"
    lag: Lag = 0


class ActivityOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    work_item_id: uuid.UUID | None
    duration: int
    weight: Decimal | None
    not_before: date | None
    sort_order: int
    planned_start: date | None
    planned_finish: date | None
    total_float: int | None
    critical: bool
    baseline_start: date | None
    baseline_finish: date | None
    actual_start: date | None
    actual_finish: date | None


class DependencyOut(BaseModel):
    id: uuid.UUID
    predecessor_id: uuid.UUID
    successor_id: uuid.UUID
    kind: Kind
    lag: int


class PlanOut(BaseModel):
    project_id: uuid.UUID
    exists: bool
    start_date: date | None
    finish_date: date | None
    work_saturday: bool
    holidays: list[date]
    baseline_saved_at: datetime | None
    can_write: bool
    activities: list[ActivityOut]
    dependencies: list[DependencyOut]


Basis = Literal["day", "week", "month"]


class CurvePoint(BaseModel):
    date: date
    planned: Decimal
    baseline: Decimal | None
    actual: Decimal | None


class CurveOut(BaseModel):
    """Cumulative physical progress % per period end; `actual` up to today only."""

    project_id: uuid.UUID
    basis: Basis
    as_of: date
    points: list[CurvePoint]
    planned_now: Decimal | None
    baseline_now: Decimal | None
    actual_now: Decimal | None
    variance: Decimal | None  # actual − planned, percentage points
    threshold: Decimal
    behind: bool


class DelaysQuery(BaseModel):
    """Assistant tool input (`schedule.delays`); `today` defaults to the org's local date."""

    project_id: uuid.UUID
    today: date | None = None


class DelayOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    critical: bool
    planned_start: date | None
    planned_finish: date | None
    baseline_finish: date | None
    actual_start: date | None
    slip_days: int | None  # planned_finish - baseline_finish (calendar days); None: no baseline
    start_overdue: bool  # planned start passed, not started
    finish_overdue: bool  # planned finish passed, not finished


class DelaysOut(BaseModel):
    """Activities behind their baseline or their own dates, most slipped first."""

    project_id: uuid.UUID
    today: date
    finish_date: date | None
    baseline_finish: date | None
    project_slip_days: int | None
    activities: list[DelayOut]

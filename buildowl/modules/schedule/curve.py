"""Planned / baseline / actual progress curve of a project (D-125).

Planned and baseline come from the activities (calc.curve); actual comes from whichever
enabled module provides `schedule.actual_progress` (site: approved daily progress), so this
module never reads another module's tables. A project is behind when actual is more than the
threshold (parameter `schedule.delay_threshold`, percentage points, default 5) under plan."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import curve as calc
from buildowl.calc.progress import percent
from buildowl.calc.schedule import Calendar
from buildowl.core.context import Conflict, ServiceContext
from buildowl.core.orgtime import local_today
from buildowl.core.overview import Metric
from buildowl.core.parameters import get_parameters
from buildowl.core.providers import gather
from buildowl.modules.schedule.schemas import Basis, CurveOut, CurvePoint
from buildowl.modules.schedule.service import READ, get_plan

ACTUAL = "schedule.actual_progress"
THRESHOLD = "schedule.delay_threshold"
DEFAULT_THRESHOLD = Decimal("5")


class CurveTooLong(Conflict):
    code = "schedule_curve_too_long"


async def _threshold(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> Decimal:
    raw = (await get_parameters(session, ctx.org_id, project_id, THRESHOLD)).get(THRESHOLD)
    try:
        value = Decimal(raw) if raw is not None else DEFAULT_THRESHOLD
    except InvalidOperation:
        return DEFAULT_THRESHOLD
    return value if value >= 0 else DEFAULT_THRESHOLD


async def _actual(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, days: list[date]
) -> dict[date, Decimal] | None:
    answers = await gather(session, ctx, ACTUAL, project_id=project_id, days=days)
    return answers[0] if answers else None


async def project_curve(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, basis: Basis
) -> CurveOut:
    view = await get_plan(session, ctx, project_id)  # permission + project checks
    today = await local_today(session, ctx.org_id)
    threshold = await _threshold(session, ctx, project_id)
    plan, acts = view.plan, view.activities
    planned = [calc.CurveTask(a.planned_start, a.planned_finish, a.duration, a.weight)
               for a in acts if a.planned_start and a.planned_finish]  # fmt: skip
    baseline = [calc.CurveTask(a.baseline_start, a.baseline_finish, a.duration, a.weight)
                for a in acts if a.baseline_start and a.baseline_finish]  # fmt: skip
    empty = CurveOut(project_id=project_id, basis=basis, as_of=today, points=[], planned_now=None,
                     baseline_now=None, actual_now=None, variance=None, threshold=threshold,
                     behind=False)  # fmt: skip
    if plan is None or not planned:
        return empty
    calendar = Calendar(plan.start_date, holidays=plan.holidays, work_saturday=plan.work_saturday)
    first = min(t.start for t in planned + baseline)
    last = max(t.finish for t in planned + baseline)
    try:
        days = calc.period_ends(first, last, calc.Basis(basis))
    except ValueError as error:
        raise CurveTooLong(basis) from error
    probe = [*days, today]
    plan_values = dict(zip(probe, calc.planned_curve(planned, calendar, probe), strict=True))
    base_values = (dict(zip(probe, calc.planned_curve(baseline, calendar, probe), strict=True))
                   if baseline else None)  # fmt: skip
    actual = await _actual(session, ctx, project_id, [d for d in probe if d <= today])
    points = [
        CurvePoint(date=d, planned=plan_values[d],
                   baseline=base_values[d] if base_values else None,
                   actual=actual.get(d) if actual is not None and d <= today else None)
        for d in days
    ]  # fmt: skip
    planned_now = plan_values[today]
    actual_now = actual.get(today) if actual is not None else None
    variance = percent(actual_now - planned_now) if actual_now is not None else None
    return CurveOut(
        project_id=project_id, basis=basis, as_of=today, points=points, planned_now=planned_now,
        baseline_now=base_values[today] if base_values else None, actual_now=actual_now,
        variance=variance, behind=variance is not None and -variance > threshold,
        threshold=threshold,
    )  # fmt: skip


async def overview(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> list[Metric]:
    """Provider `core.project_overview`: planned and actual progress today."""
    if not ctx.can(READ, project_id):
        return []
    now = await project_curve(session, ctx, project_id, "month")
    if now.planned_now is None:
        return []
    return [
        Metric("schedule.overview.planned", "percent", now.planned_now),
        Metric("schedule.overview.actual", "percent", now.actual_now, now.behind),
    ]

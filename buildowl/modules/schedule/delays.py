"""Delays of a plan (assistant tool `schedule.delays`, D-133): activities whose computed dates
slipped past their baseline, or whose planned start / finish has passed without the work
starting / finishing. Calendar days; the plan computation itself stays in service."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.orgtime import local_today
from buildowl.modules.schedule.models import Activity
from buildowl.modules.schedule.schemas import DelayOut, DelaysOut, DelaysQuery
from buildowl.modules.schedule.service import get_plan


def _days(later: date | None, earlier: date | None) -> int | None:
    if later is None or earlier is None:
        return None
    return (later - earlier).days


def find_delays(activities: Sequence[Activity], today: date) -> list[DelayOut]:
    found: list[DelayOut] = []
    for a in activities:
        if a.actual_finish is not None:
            continue  # done: history, not a delay to act on
        slip = _days(a.planned_finish, a.baseline_finish)
        start_overdue = (
            a.actual_start is None and a.planned_start is not None and (a.planned_start < today)
        )
        finish_overdue = a.planned_finish is not None and a.planned_finish < today
        if not ((slip or 0) > 0 or start_overdue or finish_overdue):
            continue
        found.append(
            DelayOut(
                id=a.id, code=a.code, name=a.name, critical=a.critical,
                planned_start=a.planned_start, planned_finish=a.planned_finish,
                baseline_finish=a.baseline_finish, actual_start=a.actual_start,
                slip_days=slip, start_overdue=start_overdue, finish_overdue=finish_overdue,
            )
        )  # fmt: skip
    found.sort(key=lambda d: (-(d.slip_days or 0), not d.critical, d.code))
    return found


async def project_delays(
    session: AsyncSession, ctx: ServiceContext, query: DelaysQuery
) -> DelaysOut:
    view = await get_plan(session, ctx, query.project_id)
    today = query.today or await local_today(session, ctx.org_id)
    finishes = [a.planned_finish for a in view.activities if a.planned_finish is not None]
    baselines = [a.baseline_finish for a in view.activities if a.baseline_finish is not None]
    finish = max(finishes) if finishes else None
    baseline = max(baselines) if baselines else None
    return DelaysOut(
        project_id=query.project_id, today=today, finish_date=finish, baseline_finish=baseline,
        project_slip_days=_days(finish, baseline),
        activities=find_delays(view.activities, today),
    )  # fmt: skip

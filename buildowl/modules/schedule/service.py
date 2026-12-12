"""schedule service: other modules call only this; permission checks here.

Every write recomputes the whole project's planned dates (calc.schedule) under a lock on the
plan row, so `planned_*`, `total_float` and `critical` always match durations and links."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import cast

from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import schedule as calc
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.db import utcnow
from buildowl.core.models import Project, WorkItem
from buildowl.core.orgtime import local_today
from buildowl.core.structure import DuplicateCode, InvalidReference
from buildowl.modules.schedule.models import Activity, Dependency, SchedulePlan
from buildowl.modules.schedule.schemas import (
    ActivityIn,
    ActivityUpdate,
    DependencyIn,
    PlanIn,
    check_actuals,
)

READ = "schedule.read"
WRITE = "schedule.write"
MAX_ACTIVITIES = 3000
REQUIRED = ("code", "name", "duration", "sort_order")


class ScheduleCycle(Conflict):
    """The link would make an activity wait for itself."""

    code = "schedule_cycle"


class DuplicateDependency(Conflict):
    code = "schedule_duplicate_dependency"


class InvalidActualDates(Conflict):
    code = "schedule_actual_dates"


class TooManyActivities(Conflict):
    code = "schedule_too_many"


@dataclass(frozen=True)
class PlanView:
    project_id: uuid.UUID
    plan: SchedulePlan | None
    activities: Sequence[Activity]
    dependencies: Sequence[Dependency]


async def _project(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> None:
    project = await session.get(Project, project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")


async def _lock_plan(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> SchedulePlan:
    """The project's plan row, locked; created (start = org-local today) when missing."""
    require(ctx, WRITE, project_id)
    await _project(session, ctx, project_id)
    query = select(SchedulePlan).where(SchedulePlan.project_id == project_id)
    plan = await session.scalar(query.with_for_update())
    if plan is None:
        # Lock the project row so two first writes do not both create the plan.
        await session.scalar(select(Project.id).where(Project.id == project_id).with_for_update())
        plan = await session.scalar(query.with_for_update())
    if plan is None:
        plan = SchedulePlan(org_id=ctx.org_id, project_id=project_id,
                            start_date=await local_today(session, ctx.org_id),
                            work_saturday=False, holidays=[])  # fmt: skip
        with ctx.acting():
            session.add(plan)
            await session.flush()
    return plan


async def _activities(session: AsyncSession, project_id: uuid.UUID) -> list[Activity]:
    query = select(Activity).where(Activity.project_id == project_id)
    return list(await session.scalars(query.order_by(Activity.sort_order, Activity.code)))


async def _dependencies(session: AsyncSession, project_id: uuid.UUID) -> list[Dependency]:
    query = select(Dependency).where(Dependency.project_id == project_id)
    return list(await session.scalars(query.order_by(Dependency.id)))


def _links(dependencies: Sequence[Dependency]) -> list[calc.Link[uuid.UUID]]:
    return [calc.Link(d.predecessor_id, d.successor_id, calc.LinkType(d.kind), d.lag)
            for d in dependencies]  # fmt: skip


async def _recompute(session: AsyncSession, ctx: ServiceContext, plan: SchedulePlan) -> None:
    activities = await _activities(session, plan.project_id)
    if not activities:
        return
    calendar = calc.Calendar(plan.start_date, holidays=plan.holidays,
                             work_saturday=plan.work_saturday)  # fmt: skip
    tasks = [calc.Task(a.id, a.duration, a.not_before) for a in activities]
    timings = calc.schedule(tasks, _links(await _dependencies(session, plan.project_id)), calendar)
    with ctx.acting():
        for activity in activities:
            t = timings[activity.id]
            values = {"planned_start": t.early_start, "planned_finish": t.early_finish,
                      "total_float": t.total_float, "critical": t.critical}  # fmt: skip
            for name, value in values.items():
                if getattr(activity, name) != value:
                    setattr(activity, name, value)
        await session.flush()


async def get_plan(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> PlanView:
    require(ctx, READ, project_id)
    await _project(session, ctx, project_id)
    plan = await session.scalar(select(SchedulePlan).where(SchedulePlan.project_id == project_id))
    return PlanView(project_id, plan, await _activities(session, project_id),
                    await _dependencies(session, project_id))  # fmt: skip


async def set_plan(session: AsyncSession, ctx: ServiceContext, data: PlanIn) -> None:
    plan = await _lock_plan(session, ctx, data.project_id)
    with ctx.acting():
        plan.start_date = data.start_date
        plan.work_saturday = data.work_saturday
        plan.holidays = sorted(set(data.holidays))
        await session.flush()
    await _recompute(session, ctx, plan)


async def save_baseline(session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID) -> None:
    """Snapshot of planned dates; saving again overwrites it (each write is audited)."""
    plan = await _lock_plan(session, ctx, project_id)
    with ctx.acting():
        for activity in await _activities(session, project_id):
            activity.baseline_start = activity.planned_start
            activity.baseline_finish = activity.planned_finish
        plan.baseline_saved_at = utcnow()
        await session.flush()


async def _check_code(
    session: AsyncSession, project_id: uuid.UUID, code: str, exclude: uuid.UUID | None = None
) -> None:
    query = select(Activity.id).where(Activity.project_id == project_id, Activity.code == code)
    if exclude is not None:
        query = query.where(Activity.id != exclude)
    if await session.scalar(query.limit(1)) is not None:
        raise DuplicateCode(code)


async def _check_work_item(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, item_id: uuid.UUID | None
) -> None:
    if item_id is None:
        return
    item = await session.get(WorkItem, item_id)
    if item is None or item.org_id != ctx.org_id or item.project_id != project_id:
        raise InvalidReference(f"core_work_item {item_id}")


async def _activity(session: AsyncSession, ctx: ServiceContext, activity_id: uuid.UUID) -> Activity:
    activity = await session.get(Activity, activity_id)
    if activity is None:
        raise NotFound("activity not found")
    check_org(ctx, activity.org_id)
    require(ctx, READ, activity.project_id)
    return activity


async def create_activity(session: AsyncSession, ctx: ServiceContext, data: ActivityIn) -> Activity:
    plan = await _lock_plan(session, ctx, data.project_id)
    if len(await _activities(session, data.project_id)) >= MAX_ACTIVITIES:
        raise TooManyActivities(str(MAX_ACTIVITIES))
    await _check_code(session, data.project_id, data.code)
    await _check_work_item(session, ctx, data.project_id, data.work_item_id)
    activity = Activity(org_id=ctx.org_id, critical=False, **data.model_dump())
    with ctx.acting():
        session.add(activity)
        await session.flush()
    await _recompute(session, ctx, plan)
    await session.refresh(activity)
    return activity


def _changes(data: BaseModel) -> dict[str, object]:
    changes = data.model_dump(exclude_unset=True)
    for name in REQUIRED:  # null means "unchanged" for required fields
        if name in changes and changes[name] is None:
            del changes[name]
    return changes


async def update_activity(
    session: AsyncSession, ctx: ServiceContext, activity_id: uuid.UUID, data: ActivityUpdate
) -> Activity:
    activity = await _activity(session, ctx, activity_id)
    plan = await _lock_plan(session, ctx, activity.project_id)
    changes = _changes(data)
    code = changes.get("code")
    if isinstance(code, str):
        await _check_code(session, activity.project_id, code, activity.id)
    if "work_item_id" in changes:
        item_id = changes["work_item_id"]
        assert item_id is None or isinstance(item_id, uuid.UUID)
        await _check_work_item(session, ctx, activity.project_id, item_id)
    start = cast(date | None, changes.get("actual_start", activity.actual_start))
    finish = cast(date | None, changes.get("actual_finish", activity.actual_finish))
    try:
        check_actuals(start, finish)
    except ValueError as error:
        raise InvalidActualDates(str(error)) from error
    with ctx.acting():
        for name, value in changes.items():
            setattr(activity, name, value)
        await session.flush()
    await _recompute(session, ctx, plan)
    await session.refresh(activity)
    return activity


async def delete_activity(
    session: AsyncSession, ctx: ServiceContext, activity_id: uuid.UUID
) -> None:
    activity = await _activity(session, ctx, activity_id)
    plan = await _lock_plan(session, ctx, activity.project_id)
    links = await session.scalars(
        select(Dependency).where(
            or_(Dependency.predecessor_id == activity.id, Dependency.successor_id == activity.id)
        )
    )
    with ctx.acting():
        for link in links:  # row by row, so each removal is audited
            await session.delete(link)
        await session.delete(activity)
        await session.flush()
    await _recompute(session, ctx, plan)


async def add_dependency(
    session: AsyncSession, ctx: ServiceContext, data: DependencyIn
) -> Dependency:
    predecessor = await _activity(session, ctx, data.predecessor_id)
    successor = await _activity(session, ctx, data.successor_id)
    if predecessor.project_id != successor.project_id:
        raise InvalidReference("activities of different projects")
    if predecessor.id == successor.id:
        raise ScheduleCycle(predecessor.code)
    project_id = predecessor.project_id
    plan = await _lock_plan(session, ctx, project_id)
    existing = await _dependencies(session, project_id)
    if any(d.predecessor_id == predecessor.id and d.successor_id == successor.id
           for d in existing):  # fmt: skip
        raise DuplicateDependency(f"{predecessor.code} -> {successor.code}")
    link = calc.Link(predecessor.id, successor.id, calc.LinkType(data.kind), data.lag)
    try:
        calc.topological_order([a.id for a in await _activities(session, project_id)],
                               [*_links(existing), link])  # fmt: skip
    except calc.CycleError as error:
        raise ScheduleCycle(f"{predecessor.code} -> {successor.code}") from error
    dependency = Dependency(org_id=ctx.org_id, project_id=project_id, **data.model_dump())
    with ctx.acting():
        session.add(dependency)
        await session.flush()
    await _recompute(session, ctx, plan)
    return dependency


async def delete_dependency(
    session: AsyncSession, ctx: ServiceContext, dependency_id: uuid.UUID
) -> None:
    dependency = await session.get(Dependency, dependency_id)
    if dependency is None:
        raise NotFound("dependency not found")
    check_org(ctx, dependency.org_id)
    plan = await _lock_plan(session, ctx, dependency.project_id)
    with ctx.acting():
        await session.delete(dependency)
        await session.flush()
    await _recompute(session, ctx, plan)

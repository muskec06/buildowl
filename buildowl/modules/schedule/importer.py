"""Schedule import from MS Project XML: preview (dry run) and apply (D-126).

Rows are matched by code (the task's WBS), so importing the same file again updates instead
of duplicating. Work items: name and parent follow the file (quantity, weight and other
fields stay). Activities: name, duration, work item, baseline and order follow the file; a
task without predecessors keeps its start as "not before". Links into imported activities
are synced to the file; links of activities not in the file stay. Rows with an error are
skipped and reported; a dependency cycle refuses the whole import."""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import schedule as calc
from buildowl.core.context import Conflict, ServiceContext, require
from buildowl.core.models import WorkItem
from buildowl.core.permissions import STRUCTURE_WRITE
from buildowl.core.structure import WorkItemIn, WorkItemUpdate, create_work_item, update_work_item
from buildowl.modules.schedule.models import Activity, Dependency
from buildowl.modules.schedule.msproject import ProjectXmlError, XmlPlan, parse
from buildowl.modules.schedule.service import (
    WRITE,
    ScheduleCycle,
    _activities,  # pyright: ignore[reportPrivateUsage]
    _dependencies,  # pyright: ignore[reportPrivateUsage]
    _lock_plan,  # pyright: ignore[reportPrivateUsage]
    _project,  # pyright: ignore[reportPrivateUsage]
    _recompute,  # pyright: ignore[reportPrivateUsage]
)

Action = Literal["create", "update", "unchanged", "delete", "error"]
Kind = Literal["work_item", "activity", "dependency"]


class ImportInvalid(Conflict):
    code = "schedule_import_invalid"


class ImportRow(BaseModel):
    kind: Kind
    code: str
    name: str
    action: Action
    error: str | None = None


class ImportResult(BaseModel):
    dry_run: bool
    start_date: str | None
    rows: list[ImportRow]
    counts: dict[str, int]
    cycle: bool


@dataclass(frozen=True)
class _Existing:
    items: dict[str, WorkItem]
    activities: dict[str, Activity]
    links: list[Dependency]


async def _existing(session: AsyncSession, project_id: uuid.UUID) -> _Existing:
    items = await session.scalars(select(WorkItem).where(WorkItem.project_id == project_id))
    acts = await _activities(session, project_id)
    return _Existing({w.code: w for w in items}, {a.code: a for a in acts},
                     await _dependencies(session, project_id))  # fmt: skip


def _rows(plan: XmlPlan, old: _Existing) -> tuple[list[ImportRow], bool]:
    rows: list[ImportRow] = []
    by_id = {a.id: a.code for a in old.activities.values()}
    old_links = {(by_id[d.predecessor_id], by_id[d.successor_id]): d for d in old.links}
    file_succ = {t.code for t in plan.tasks if not t.summary and not t.error}
    for t in plan.tasks:
        if t.error:
            rows.append(ImportRow(kind="activity" if not t.summary else "work_item", code=t.code,
                                  name=t.name, action="error", error=t.error))  # fmt: skip
            continue
        item = old.items.get(t.code)
        rows.append(ImportRow(kind="work_item", code=t.code, name=t.name,
                              action="create" if item is None else "update"))  # fmt: skip
        if not t.summary:
            act = old.activities.get(t.code)
            rows.append(ImportRow(kind="activity", code=t.code, name=t.name,
                                  action="create" if act is None else "update"))  # fmt: skip
    for link in plan.links:
        old_link = old_links.get((link.predecessor, link.successor))
        same = old_link is not None and (old_link.kind, old_link.lag) == (link.kind, link.lag)
        action: Action = "unchanged" if same else ("create" if old_link is None else "update")
        rows.append(ImportRow(kind="dependency", code=f"{link.predecessor} → {link.successor}",
                              name=f"{link.kind} {link.lag:+d}", action=action))  # fmt: skip
    wanted = {(link.predecessor, link.successor) for link in plan.links}
    for (pred, succ), _ in old_links.items():
        if succ in file_succ and (pred, succ) not in wanted:
            rows.append(ImportRow(kind="dependency", code=f"{pred} → {succ}", name="",
                                  action="delete"))  # fmt: skip
    for succ, error in plan.link_errors:
        rows.append(ImportRow(kind="dependency", code=succ, name="", action="error", error=error))
    # Cycle check on the resulting network: kept old links + the file's links.
    codes = list(dict.fromkeys([*old.activities, *file_succ]))
    kept = [calc.Link(p, s) for (p, s) in old_links if s not in file_succ]
    try:
        calc.topological_order(codes, [*kept, *(calc.Link(x.predecessor, x.successor)
                                               for x in plan.links)])  # fmt: skip
        cycle = False
    except calc.CycleError:
        cycle = True
    return rows, cycle


async def import_xml(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, data: bytes,
    *, dry_run: bool,
) -> ImportResult:  # fmt: skip
    require(ctx, WRITE, project_id)
    require(ctx, STRUCTURE_WRITE, project_id)
    await _project(session, ctx, project_id)
    try:
        plan = parse(data)
    except ProjectXmlError as error:
        raise ImportInvalid(str(error)) from error
    old = await _existing(session, project_id)
    rows, cycle = _rows(plan, old)
    counts: defaultdict[str, int] = defaultdict(int)
    for row in rows:
        counts[row.action] += 1
    result = ImportResult(dry_run=dry_run, rows=rows, counts=dict(counts), cycle=cycle,
                          start_date=plan.start.isoformat() if plan.start else None)  # fmt: skip
    if dry_run:
        return result
    if cycle:
        raise ScheduleCycle("import")
    await _apply(session, ctx, project_id, plan, old)
    return result


async def _apply(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, plan: XmlPlan,
    old: _Existing,
) -> None:  # fmt: skip
    schedule = await _lock_plan(session, ctx, project_id)
    if plan.start is not None and schedule.start_date != plan.start:
        with ctx.acting():
            schedule.start_date = plan.start
    items = dict(old.items)
    for t in plan.tasks:
        if t.error:
            continue
        parent = items.get(t.parent_code) if t.parent_code else None
        parent_id = parent.id if parent else None
        item = items.get(t.code)
        if item is None:
            items[t.code] = await create_work_item(
                session, ctx, project_id, WorkItemIn(code=t.code, name=t.name, parent_id=parent_id)
            )
        elif (item.name, item.parent_id) != (t.name, parent_id):
            items[t.code] = await update_work_item(
                session, ctx, item.id, WorkItemUpdate(name=t.name, parent_id=parent_id)
            )
    has_pred = {x.successor for x in plan.links}
    acts = dict(old.activities)
    with ctx.acting():
        for order, t in enumerate(x for x in plan.tasks if not x.summary and not x.error):
            values = {
                "name": t.name, "duration": t.duration, "work_item_id": items[t.code].id,
                "sort_order": order,
                "not_before": None if t.code in has_pred else t.start,
                "baseline_start": t.baseline_start, "baseline_finish": t.baseline_finish,
            }  # fmt: skip
            act = acts.get(t.code)
            if act is None:
                act = Activity(org_id=ctx.org_id, project_id=project_id, code=t.code,
                               critical=False, **values)  # fmt: skip
                session.add(act)
                acts[t.code] = act
            else:
                for name, value in values.items():
                    if getattr(act, name) != value:
                        setattr(act, name, value)
        await session.flush()
        imported = {t.code for t in plan.tasks if not t.summary and not t.error}
        by_id = {a.id: a.code for a in acts.values()}
        current = {(by_id[d.predecessor_id], by_id[d.successor_id]): d for d in old.links}
        wanted = {(x.predecessor, x.successor): x for x in plan.links}
        for key, dep in current.items():  # row by row, so each removal is audited
            if key[1] in imported and key not in wanted:
                await session.delete(dep)
        for key, link in wanted.items():
            dep = current.get(key)
            if dep is None:
                session.add(Dependency(org_id=ctx.org_id, project_id=project_id,
                                       predecessor_id=acts[link.predecessor].id,
                                       successor_id=acts[link.successor].id,
                                       kind=link.kind, lag=link.lag))  # fmt: skip
            elif (dep.kind, dep.lag) != (link.kind, link.lag):
                dep.kind, dep.lag = link.kind, link.lag
        await session.flush()
    await _recompute(session, ctx, schedule)

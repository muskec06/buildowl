"""Progress entries of daily reports and the project's physical progress (D-121).

An entry states a leaf work item's cumulative state on the report's day (quantity done so far
or a percentage). Entries change with their draft report and count once it is approved: the
latest approved entry per work item is its state. A state below the previous approved one
needs a reason. Figures come from `buildowl.calc.progress`. Called through site service."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.progress import ZERO_PCT, WeightedItem, completion, physical_progress
from buildowl.core.context import Conflict, ServiceContext
from buildowl.core.models import Document, WorkItem
from buildowl.modules.site.models import DailyReport, ProgressEntry
from buildowl.modules.site.schemas import ProgressIn

REPORT_DOC = "site.daily_report"


class InvalidReference(Conflict):
    """A location / work item is not in the project, or a cost code is missing."""

    code = "invalid_reference"


class ProgressParentItem(Conflict):
    """Progress is entered on leaf work items only (parents roll up)."""

    code = "progress_parent_item"


class ProgressNoPlan(Conflict):
    """A quantity was entered for a work item without a planned quantity."""

    code = "progress_no_plan"


class ProgressBackwards(Conflict):
    """The cumulative state is below the previous approved one and no reason was given."""

    code = "progress_backwards"


@dataclass(frozen=True, slots=True)
class State:
    entry: ProgressEntry
    report_date: date


@dataclass(frozen=True, slots=True)
class EntryRow:
    entry: ProgressEntry
    item: WorkItem
    completion: Decimal
    previous: Decimal | None

    @property
    def backwards(self) -> bool:
        return self.previous is not None and self.completion < self.previous


@dataclass(frozen=True, slots=True)
class ItemRow:
    item: WorkItem
    state: State | None
    completion: Decimal


@dataclass(frozen=True, slots=True)
class Summary:
    physical_percent: Decimal
    reported_at: date | None
    items: list[ItemRow]


def entry_completion(item: WorkItem, quantity: Decimal | None, pct: Decimal | None) -> Decimal:
    """Completion % of an entry; a quantity whose plan was later removed counts as 0 %."""
    if quantity is not None and (item.quantity is None or item.quantity <= 0):
        return ZERO_PCT
    return completion(quantity=quantity, planned=item.quantity, pct=pct)


async def _parents(session: AsyncSession, project_id: uuid.UUID) -> set[uuid.UUID]:
    rows = await session.scalars(
        select(WorkItem.parent_id).where(
            WorkItem.project_id == project_id, WorkItem.parent_id.is_not(None)
        )
    )
    return {p for p in rows if p is not None}


async def approved_states(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID, *,
    before: date | None = None, as_of: date | None = None,
    items: Sequence[uuid.UUID] | None = None,
) -> dict[uuid.UUID, State]:  # fmt: skip
    """The latest approved entry per work item (report day < before / <= as_of)."""
    query = (
        select(ProgressEntry, DailyReport.report_date)
        .join(DailyReport, DailyReport.id == ProgressEntry.report_id)
        .join(Document, (Document.entity_id == DailyReport.id) & (Document.doc_type == REPORT_DOC))
        .where(
            ProgressEntry.org_id == org_id,
            DailyReport.project_id == project_id,
            Document.status == "approved",
        )
        .order_by(DailyReport.report_date.desc())
    )
    if before is not None:
        query = query.where(DailyReport.report_date < before)
    if as_of is not None:
        query = query.where(DailyReport.report_date <= as_of)
    if items is not None:
        query = query.where(ProgressEntry.work_item_id.in_(items))
    states: dict[uuid.UUID, State] = {}
    for entry, day in (await session.execute(query)).all():
        states.setdefault(entry.work_item_id, State(entry, day))  # newest day wins
    return states


async def _items(
    session: AsyncSession, org_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, WorkItem]:
    if not ids:
        return {}
    rows = await session.scalars(
        select(WorkItem).where(WorkItem.org_id == org_id, WorkItem.id.in_(ids))
    )
    return {w.id: w for w in rows}


async def check_lines(
    session: AsyncSession, org_id: uuid.UUID, report: DailyReport, lines: Sequence[ProgressIn]
) -> None:
    """Leaf work items of the report's project; quantities need a plan; going backwards
    needs a reason."""
    ids = [line.work_item_id for line in lines]
    items = await _items(session, org_id, ids)
    parents = await _parents(session, report.project_id)
    previous = await approved_states(
        session, org_id, report.project_id, before=report.report_date, items=ids
    )
    for line in lines:
        item = items.get(line.work_item_id)
        if item is None or item.project_id != report.project_id:
            raise InvalidReference(f"core_work_item {line.work_item_id}")
        if item.id in parents:
            raise ProgressParentItem(item.code)
        if line.quantity is not None and (item.quantity is None or item.quantity <= 0):
            raise ProgressNoPlan(item.code)
        state = previous.get(item.id)
        if state is None or line.reason:
            continue
        now = entry_completion(item, line.quantity, line.percent)
        before = entry_completion(item, state.entry.quantity, state.entry.percent)
        if now < before:
            raise ProgressBackwards(item.code)


async def report_entries(session: AsyncSession, report: DailyReport) -> list[ProgressEntry]:
    return list(
        await session.scalars(
            select(ProgressEntry)
            .where(ProgressEntry.report_id == report.id)
            .order_by(ProgressEntry.position)
        )
    )


async def replace_lines(
    session: AsyncSession, org_id: uuid.UUID, report: DailyReport, lines: Sequence[ProgressIn]
) -> None:
    """Swap the report's entries row by row (each delete and insert is audited)."""
    for row in await report_entries(session, report):
        await session.delete(row)
    await session.flush()
    for i, line in enumerate(lines):
        session.add(ProgressEntry(
            org_id=org_id, report_id=report.id, position=i, work_item_id=line.work_item_id,
            quantity=line.quantity, percent=line.percent, reason=line.reason or None,
        ))  # fmt: skip
    await session.flush()


async def entry_rows(session: AsyncSession, report: DailyReport) -> list[EntryRow]:
    entries = await report_entries(session, report)
    ids = [e.work_item_id for e in entries]
    items = await _items(session, report.org_id, ids)
    previous = await approved_states(
        session, report.org_id, report.project_id, before=report.report_date, items=ids
    )
    rows: list[EntryRow] = []
    for e in entries:
        item = items[e.work_item_id]
        state = previous.get(e.work_item_id)
        prev = (
            None
            if state is None
            else entry_completion(item, state.entry.quantity, state.entry.percent)
        )
        rows.append(EntryRow(e, item, entry_completion(item, e.quantity, e.percent), prev))
    return rows


async def summary(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID, as_of: date | None = None
) -> Summary:
    """Every leaf work item's approved state and the project's physical progress %."""
    items = list(
        await session.scalars(
            select(WorkItem)
            .where(WorkItem.org_id == org_id, WorkItem.project_id == project_id)
            .order_by(WorkItem.code)
        )
    )
    parents = await _parents(session, project_id)
    leaves = [w for w in items if w.id not in parents]
    states = await approved_states(session, org_id, project_id, as_of=as_of)
    rows: list[ItemRow] = []
    for item in leaves:
        state = states.get(item.id)
        done = (
            ZERO_PCT
            if state is None
            else entry_completion(item, state.entry.quantity, state.entry.percent)
        )
        rows.append(ItemRow(item, state, done))
    days = [s.report_date for s in states.values()]
    return Summary(
        physical_percent=physical_progress(WeightedItem(r.item.weight, r.completion) for r in rows),
        reported_at=max(days) if days else None,
        items=rows,
    )


async def progress_series(
    session: AsyncSession, org_id: uuid.UUID, project_id: uuid.UUID, days: Sequence[date]
) -> dict[date, Decimal]:
    """Physical progress % as of each day (approved entries of reports up to that day)."""
    items = list(
        await session.scalars(
            select(WorkItem).where(WorkItem.org_id == org_id, WorkItem.project_id == project_id)
        )
    )
    parents = await _parents(session, project_id)
    leaves = {w.id: w for w in items if w.id not in parents}
    query = (
        select(ProgressEntry, DailyReport.report_date)
        .join(DailyReport, DailyReport.id == ProgressEntry.report_id)
        .join(Document, (Document.entity_id == DailyReport.id) & (Document.doc_type == REPORT_DOC))
        .where(
            ProgressEntry.org_id == org_id,
            DailyReport.project_id == project_id,
            Document.status == "approved",
        )
        .order_by(DailyReport.report_date)
    )
    entries = [(e, d) for e, d in (await session.execute(query)).all() if e.work_item_id in leaves]
    done: dict[uuid.UUID, Decimal] = {}
    result: dict[date, Decimal] = {}
    i = 0
    for day in sorted(set(days)):
        while i < len(entries) and entries[i][1] <= day:
            entry = entries[i][0]
            item = leaves[entry.work_item_id]
            done[item.id] = entry_completion(item, entry.quantity, entry.percent)
            i += 1
        result[day] = physical_progress(
            WeightedItem(w.weight, done.get(w.id, ZERO_PCT)) for w in leaves.values()
        )
    return result


async def actual_progress(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID, days: Sequence[date]
) -> dict[date, Decimal]:
    """Provider `schedule.actual_progress`: the caller checked its own read permission."""
    return await progress_series(session, ctx.org_id, project_id, days)

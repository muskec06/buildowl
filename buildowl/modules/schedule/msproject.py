"""MS Project XML (File > Save As > XML) reader for the schedule import (D-126).

Read: the project start and minutes per day; every task's UID, WBS (the code), name, outline
level, summary flag, start / finish, duration and baseline 0; predecessor links (type + lag).
Everything else is ignored. The task with UID 0 (the project summary) is skipped.

Mapping: every task becomes a work item coded by its WBS (a summary task is the parent of
the tasks under it); a non-summary task also becomes an activity with the same code. Link
types: FF, FS, SS; SF has no equivalent and is reported. Durations and lags are converted to
work days (minutes / minutes per day, rounded half up)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from xml.etree.ElementTree import Element

import defusedxml.ElementTree as SafeET
from defusedxml import DefusedXmlException

NS = "{http://schemas.microsoft.com/project}"
MAX_TASKS = 3000
CODE_LENGTH = 32
NAME_LENGTH = 300
LINK_TYPES = {"0": "FF", "1": "FS", "2": "SF", "3": "SS"}


class ProjectXmlError(ValueError):
    """The file is not a readable MS Project XML document."""


@dataclass
class XmlTask:
    uid: str
    code: str
    name: str
    level: int
    summary: bool
    start: date | None
    finish: date | None
    duration: int  # work days
    baseline_start: date | None = None
    baseline_finish: date | None = None
    parent_code: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class XmlLink:
    predecessor: str  # activity code
    successor: str
    kind: str  # FS / SS / FF
    lag: int  # work days


@dataclass
class XmlPlan:
    start: date | None
    tasks: list[XmlTask] = field(default_factory=list)
    links: list[XmlLink] = field(default_factory=list)
    link_errors: list[tuple[str, str]] = field(default_factory=list)  # (successor code, error)


def _text(node: Element, tag: str) -> str | None:
    child = node.find(NS + tag)
    if child is None or child.text is None:
        return None
    return child.text.strip() or None


def _date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _minutes(duration: str | None) -> Decimal:
    """ISO 8601 duration as MS Project writes it ("PT24H0M0S", "P2DT4H0M0S") → minutes."""
    if not duration or not duration.startswith("P"):
        return Decimal(0)
    days, _, clock = duration[1:].partition("T")
    total = Decimal(0)
    if days.endswith("D"):
        total += Decimal(days[:-1] or "0") * 24 * 60
    number = ""
    for ch in clock:
        if ch.isdigit() or ch == ".":
            number += ch
            continue
        value = Decimal(number or "0")
        total += {"H": value * 60, "M": value, "S": value / 60}.get(ch, Decimal(0))
        number = ""
    return total


def _days(minutes: Decimal, per_day: Decimal) -> int:
    return int((minutes / per_day).to_integral_value(rounding=ROUND_HALF_UP))


def parse(data: bytes) -> XmlPlan:
    try:
        root = SafeET.fromstring(data)
    except (SafeET.ParseError, DefusedXmlException) as error:
        raise ProjectXmlError(f"not a readable XML file: {error}") from error
    if root.tag != NS + "Project":
        raise ProjectXmlError("not an MS Project XML file (root <Project> missing)")
    per_day = Decimal(_text(root, "MinutesPerDay") or "480")
    if per_day <= 0:
        per_day = Decimal(480)
    plan = XmlPlan(start=_date(_text(root, "StartDate")))
    tasks_node = root.find(NS + "Tasks")
    nodes = [] if tasks_node is None else tasks_node.findall(NS + "Task")
    if len(nodes) > MAX_TASKS + 1:
        raise ProjectXmlError(f"at most {MAX_TASKS} tasks")
    by_uid: dict[str, XmlTask] = {}
    seen: set[str] = set()
    chain: list[XmlTask] = []  # the open summary task at each outline level
    raw_links: list[tuple[XmlTask, Element]] = []
    for node in nodes:
        uid = _text(node, "UID") or ""
        if uid == "0" or _text(node, "IsNull") == "1":
            continue
        level = int(_text(node, "OutlineLevel") or "1")
        code = _text(node, "WBS") or _text(node, "OutlineNumber") or ""
        name = " ".join((_text(node, "Name") or "").split())
        task = XmlTask(
            uid=uid, code=code, name=name[:NAME_LENGTH], level=level,
            summary=_text(node, "Summary") == "1",
            start=_date(_text(node, "Start")), finish=_date(_text(node, "Finish")),
            duration=_days(_minutes(_text(node, "Duration")), per_day),
        )  # fmt: skip
        for baseline in node.findall(NS + "Baseline"):
            if (_text(baseline, "Number") or "0") == "0":
                task.baseline_start = _date(_text(baseline, "Start"))
                task.baseline_finish = _date(_text(baseline, "Finish"))
        del chain[level - 1 :]
        parent = chain[-1] if chain else None
        task.parent_code = parent.code if parent else None
        if task.summary:
            chain.append(task)
        if not code:
            task.error = "schedule_import_no_code"
        elif len(code) > CODE_LENGTH or code != " ".join(code.split()):
            task.error = "schedule_import_bad_code"
        elif code in seen:
            task.error = "schedule_import_duplicate_code"
        elif not name:
            task.error = "schedule_import_no_name"
        elif not task.summary and (task.start is None or task.finish is None):
            task.error = "schedule_import_no_dates"
        seen.add(code)
        plan.tasks.append(task)
        by_uid[uid] = task
        raw_links.extend((task, link) for link in node.findall(NS + "PredecessorLink"))
    for task, link in raw_links:
        if task.error or task.summary:
            continue
        pred = by_uid.get(_text(link, "PredecessorUID") or "")
        kind = LINK_TYPES.get(_text(link, "Type") or "1", "FS")
        if pred is None or pred.error or pred.summary:
            plan.link_errors.append((task.code, "schedule_import_bad_link"))
        elif kind == "SF":
            plan.link_errors.append((task.code, "schedule_import_sf_link"))
        else:
            lag = _days(Decimal(_text(link, "LinkLag") or "0") / 10, per_day)  # tenths of minutes
            plan.links.append(XmlLink(pred.code, task.code, kind, max(-1000, min(1000, lag))))
    return plan

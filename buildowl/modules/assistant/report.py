"""Period report draft for a project (D-137).

Sections are filled from the modules' read-only tools with i18n templates: every figure is a
tool output value, only formatted (no sums or other arithmetic here). An optional short
summary is written by the model from the section text; its numbers are checked like a chat
answer. Nothing is saved: the screen shows the draft to copy or export."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import record_event
from buildowl.core.context import NotFound, PermissionDenied, ServiceContext, require
from buildowl.core.i18n import translate
from buildowl.core.models import Project
from buildowl.modules.assistant import chat, service
from buildowl.modules.assistant.providers import LLMProvider, UserText

__all__ = ["Report", "Section", "draft_report", "money_text"]

LIST = 3  # delayed activities named in the text

SUMMARY_SYSTEM = """You write a short overview for a construction project's period report.
Use only figures that appear in the report text below, written exactly as there; never
compute, round or invent a figure. Two or three sentences, plain text, in {language}."""


@dataclass(slots=True)
class Section:
    key: str
    title: str
    lines: list[str]
    web_path: str


@dataclass(slots=True)
class Report:
    title: str
    period_from: date
    period_to: date
    sections: list[Section] = field(default_factory=list[Section])
    summary: str | None = None
    unverified: list[str] = field(default_factory=list[str])


def money_text(value: Any, locale: str) -> str:
    """ "103552.00" -> "103.552,00" (tr) / "103,552.00" (en); None -> "—" (masked)."""
    if value is None:
        return "—"
    text = str(value)
    sign = "-" if text.startswith("-") else ""
    whole, _, frac = text.lstrip("-").partition(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    thousands, point = (",", ".") if locale == "en" else (".", ",")
    return sign + thousands.join(groups) + (point + frac if frac else "")


def _date(value: Any, locale: str) -> str:
    if value is None:
        return "—"
    d = date.fromisoformat(str(value))
    return d.strftime("%Y-%m-%d") if locale == "en" else d.strftime("%d.%m.%Y")


async def _tool(session: AsyncSession, ctx: ServiceContext, name: str, args: dict[str, Any],
                settings: service.Settings) -> tuple[dict[str, Any], str] | None:  # fmt: skip
    """Tool output and its screen, or None when the caller cannot use the tool."""
    tools = {t["name"]: t for t in await service.available_tools(session, ctx)}
    if name not in tools:
        return None
    try:
        result = await service.run_tool(session, ctx, name, args, settings=settings)
    except (NotFound, PermissionDenied, ValidationError):
        return None
    return result.data, tools[name]["web_path"]


def _t(key: str, locale: str, **params: Any) -> str:
    return translate(f"assistant.report.{key}", locale, **params)


def _claims(data: dict[str, Any], loc: str) -> list[str]:
    months = data["months"]
    if not months:
        return [_t("claims.none", loc)]
    return [
        _t("claims.month", loc, month=m["month"], claims=m["claims"],
           gross=money_text(m["gross"], loc), deductions=money_text(m["total_deductions"], loc),
           payable=money_text(m["payable"], loc))
        for m in months
    ]  # fmt: skip


def _cash(data: dict[str, Any], loc: str) -> list[str]:
    return [_t("cash.line", loc, paid=money_text(data["paid"], loc),
               scheduled=money_text(data["scheduled"], loc),
               open_debt=money_text(data["open_debt"], loc))]  # fmt: skip


def _cost(data: dict[str, Any], loc: str) -> list[str]:
    t = data["totals"]
    return [_t("cost.line", loc, budget=money_text(t["budget"], loc),
               actual=money_text(t["actual"], loc), forecast=money_text(t["forecast"], loc),
               variance=money_text(t["variance"], loc))]  # fmt: skip


def _progress(data: dict[str, Any], loc: str) -> list[str]:
    if data["reported_at"] is None:
        return [_t("progress.none", loc)]
    percent = money_text(data["physical_percent"], loc)
    return [_t("progress.line", loc, percent=percent, date=_date(data["reported_at"], loc))]


def _delays(data: dict[str, Any], loc: str) -> list[str]:
    late = data["activities"]
    lines: list[str] = []
    if data["project_slip_days"] is not None:
        lines.append(_t("delays.project", loc, days=data["project_slip_days"],
                        finish=_date(data["finish_date"], loc)))  # fmt: skip
    if not late:
        return [*lines, _t("delays.none", loc)]
    lines.append(_t("delays.count", loc, count=len(late)))
    for a in late[:LIST]:
        days = a["slip_days"] if a["slip_days"] is not None else "—"
        lines.append(_t("delays.item", loc, code=a["code"], name=a["name"], days=days))
    return lines


# (section key, tool, arguments from (project, from, to), formatter)
SECTIONS: tuple[tuple[str, str, Any, Any], ...] = (
    ("claims", "contract.monthly_flow",
     lambda p, f, t: {"project_id": p, "period_from": f, "period_to": t}, _claims),
    ("cash", "finance.cash_flow",
     lambda p, f, t: {"project_id": p, "date_from": f, "date_to": t}, _cash),
    ("cost", "cost.project_cost", lambda p, f, t: {"project_id": p}, _cost),
    ("progress", "site.progress", lambda p, f, t: {"project_id": p, "as_of": t}, _progress),
    ("delays", "schedule.delays", lambda p, f, t: {"project_id": p, "today": t}, _delays),
)  # fmt: skip


async def draft_report(
    session: AsyncSession,
    ctx: ServiceContext,
    project_id: uuid.UUID,
    period_from: date,
    period_to: date,
    *,
    locale: str = "tr",
    provider: LLMProvider | None = None,
    summary: bool = False,
) -> Report:
    if not service.allowed(ctx):
        raise PermissionDenied(f"{service.USE} required")
    if not ctx.can(service.USE):
        require(ctx, service.USE, project_id)
    project = await session.get(Project, project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    if period_to < period_from:
        raise ValueError("period_to before period_from")
    loc = "en" if locale.startswith("en") else "tr"
    settings = await service.load_settings(session, ctx.org_id)
    report = Report(
        title=_t("title", loc, code=project.code, name=project.name,
                 start=_date(period_from, loc), end=_date(period_to, loc)),
        period_from=period_from,
        period_to=period_to,
    )  # fmt: skip
    outputs: list[Any] = [{"period": [period_from.isoformat(), period_to.isoformat()]}]
    args = (str(project_id), period_from.isoformat(), period_to.isoformat())
    for key, tool, make_args, render in SECTIONS:
        found = await _tool(session, ctx, tool, make_args(*args), settings)
        if found is None:
            continue
        data, path = found
        outputs.append(data)
        report.sections.append(Section(key, _t(f"{key}.title", loc), render(data, loc), path))

    if summary and len(outputs) > 1:
        report.summary, report.unverified = await _summary(
            session, ctx, report, outputs, provider, loc
        )
    changes = {"period_from": period_from, "period_to": period_to, "summary": summary,
               "sections": [s.key for s in report.sections]}  # fmt: skip
    record_event(session, action="report", entity="assistant.report", entity_id=str(project_id),
                 org_id=ctx.org_id, user_id=ctx.user_id, changes=changes)  # fmt: skip
    await session.flush()
    return report


async def _summary(
    session: AsyncSession, ctx: ServiceContext, report: Report, outputs: list[Any],
    provider: LLMProvider | None, loc: str,
) -> tuple[str, list[str]]:  # fmt: skip
    """The model's overview; counts as one question against the daily limits."""
    settings = await service.load_settings(session, ctx.org_id)
    if not settings.enabled or provider is None:
        raise chat.AssistantOff
    today = await chat.usage(session, ctx, settings)
    if today.user_questions >= settings.daily_limit_user:
        raise chat.LimitReached("user")
    if today.org_questions >= settings.daily_limit_org:
        raise chat.LimitReached("org")
    body = "\n\n".join(f"{s.title}\n" + "\n".join(s.lines) for s in report.sections)
    masker = await service.masker_for(session, ctx.org_id) if settings.mask_parties else None
    text = f"{report.title}\n\n{body}"
    language = "English" if loc == "en" else "Turkish"
    turn = await provider.complete(
        system=SUMMARY_SYSTEM.format(language=language),
        messages=[UserText(masker.mask(text) if masker is not None else text)],
        tools=[],
    )
    summary = turn.text.strip()
    unverified = chat.unverified(summary, outputs)
    if masker is not None:
        summary = str(masker.unmask(summary))
    await chat.count(session, ctx, turn.input_tokens, turn.output_tokens)
    return summary, unverified

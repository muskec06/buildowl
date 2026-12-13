"""assistant chat: a question, a short tool loop, an answer tied to tool output (D-134).

- The model sees only the caller's tools (`service.available_tools`) and the caller's
  projects; every tool runs with the caller's context (`service.run_tool`).
- Limits: `assistant.daily_limit_user` / `_org` questions per local day (`AssistantUsage`).
- Every question and the names of the tools it used go to the audit log.
- Numbers: the model must not produce figures. Each number in the answer is looked up in
  the tool outputs of this conversation turn; the ones not found come back as `unverified`
  and the screen shows a warning.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import record_event
from buildowl.core.context import NotFound, PermissionDenied, ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.models import Project
from buildowl.core.orgtime import local_today
from buildowl.modules.assistant import service
from buildowl.modules.assistant.models import AssistantUsage
from buildowl.modules.assistant.providers import (
    AssistantText,
    LLMProvider,
    Message,
    ToolResults,
    ToolSpec,
    UserText,
    dumps,
)
from buildowl.modules.assistant.service import Masker, Settings

__all__ = [
    "Answer",
    "AssistantOff",
    "LimitReached",
    "Usage",
    "ask",
    "count",
    "numbers_in",
    "readings",
    "unverified",
    "usage",
]

MAX_TURNS = 5  # model requests per question
MAX_PROJECTS = 50
SMALL = Decimal(10)  # small whole numbers (counts, "3 orders") are not checked

SYSTEM = """You are the BuildOwl assistant for a construction company's project data.
Rules:
- Answer only from tool results. Never compute, estimate or invent a figure: every number in
  your answer must appear in a tool result of this conversation, written the same way.
- If no tool can answer, say so briefly.
- Names like "Firma-1" are company placeholders; use them as they are.
- Reply in {language}, in at most a few short sentences or a short list. No tables.
Projects the user may ask about (id, code, name):
{projects}
{current}"""


class AssistantOff(Exception):
    """`assistant.enabled` is off for the org, or no provider is configured."""


class LimitReached(Exception):
    def __init__(self, scope: str) -> None:
        super().__init__(scope)
        self.scope = scope  # "user" | "org"


@dataclass(frozen=True, slots=True)
class Usage:
    day: str
    user_questions: int
    user_limit: int
    org_questions: int
    org_limit: int
    input_tokens: int  # the caller's, today
    output_tokens: int


@dataclass(slots=True)
class Answer:
    text: str
    tools: list[dict[str, str]] = field(default_factory=list[dict[str, str]])  # name, web_path
    unverified: list[str] = field(default_factory=list[str])
    truncated: list[str] = field(default_factory=list[str])
    stopped: bool = False  # MAX_TURNS reached


# --- numbers ---------------------------------------------------------------------------

_TOKEN = re.compile(r"\d[\d.,]*\d|\d")


def _decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text).normalize()
    except InvalidOperation:
        return None


def readings(token: str) -> set[Decimal]:
    """A token as Turkish (1.234,56) and as English (1,234.56) notation."""
    found: set[Decimal] = set()
    for thousands, point in ((".", ","), (",", ".")):
        parts = token.split(point)
        if len(parts) > 2:
            continue
        whole = parts[0]
        groups = whole.split(thousands)
        if len(groups) > 1 and not all(len(g) == 3 for g in groups[1:]):
            continue
        number = "".join(groups) + ("." + parts[1] if len(parts) == 2 else "")
        if (value := _decimal(number)) is not None:
            found.add(value)
    return found


def numbers_in(text: str) -> list[str]:
    """Number tokens of a text ("103.552,00", "12", "2026")."""
    return [t for t in _TOKEN.findall(text)]


def _known(value: Any, into: set[Decimal]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float | Decimal):
        if (d := _decimal(str(value))) is not None:
            into.add(d)
    elif isinstance(value, str):
        for token in _TOKEN.findall(value):
            if (d := _decimal(token.replace(",", ""))) is not None:
                into.add(d)
    elif isinstance(value, dict):
        for item in value.values():  # pyright: ignore[reportUnknownVariableType]
            _known(item, into)
    elif isinstance(value, list):
        into.add(Decimal(len(value)))  # pyright: ignore[reportUnknownArgumentType]
        for item in value:  # pyright: ignore[reportUnknownVariableType]
            _known(item, into)


def unverified(answer: str, outputs: list[Any]) -> list[str]:
    known: set[Decimal] = set()
    for out in outputs:
        _known(out, known)
    missing: list[str] = []
    for token in numbers_in(answer):
        values = readings(token)
        if not values or values & known:
            continue
        if all(r == r.to_integral_value() and abs(r) <= SMALL for r in values):
            continue
        if token not in missing:
            missing.append(token)
    return missing


# --- usage and limits ------------------------------------------------------------------


async def _row(session: AsyncSession, ctx: ServiceContext) -> AssistantUsage:
    day = await local_today(session, ctx.org_id)
    row = await session.scalar(
        select(AssistantUsage).where(
            AssistantUsage.org_id == ctx.org_id,
            AssistantUsage.user_id == ctx.user_id,
            AssistantUsage.day == day,
        )
    )
    if row is None:
        row = AssistantUsage(org_id=ctx.org_id, user_id=ctx.user_id, day=day, questions=0,
                             input_tokens=0, output_tokens=0)  # fmt: skip
    return row


async def usage(session: AsyncSession, ctx: ServiceContext, settings: Settings) -> Usage:
    if not service.allowed(ctx):
        raise PermissionDenied(f"{service.USE} required")
    row = await _row(session, ctx)
    org_total = await session.scalar(
        select(func.coalesce(func.sum(AssistantUsage.questions), 0)).where(
            AssistantUsage.org_id == ctx.org_id, AssistantUsage.day == row.day
        )
    )
    return Usage(
        day=row.day.isoformat(),
        user_questions=row.questions,
        user_limit=settings.daily_limit_user,
        org_questions=int(org_total or 0),
        org_limit=settings.daily_limit_org,
        input_tokens=row.input_tokens,
        output_tokens=row.output_tokens,
    )


async def count(session: AsyncSession, ctx: ServiceContext, tokens_in: int, tokens_out: int
                ) -> None:  # fmt: skip
    """One question (and its tokens) against today's limits."""
    row = await _row(session, ctx)
    row.questions += 1
    row.input_tokens += tokens_in
    row.output_tokens += tokens_out
    session.add(row)


# --- the loop --------------------------------------------------------------------------


async def _projects(session: AsyncSession, ctx: ServiceContext) -> list[Project]:
    query = select(Project).where(Project.org_id == ctx.org_id, Project.is_active.is_(True))
    if not ctx.can(service.USE):
        ids = [pid for pid, perms in ctx.project_permissions.items() if service.USE in perms]
        query = query.where(Project.id.in_(ids))
    return list((await session.scalars(query.order_by(Project.code).limit(MAX_PROJECTS))).all())


def _system(projects: list[Project], current: uuid.UUID | None, locale: str, masker: Masker | None
            ) -> str:  # fmt: skip
    lines = "\n".join(f"- {p.id} | {p.code} | {p.name}" for p in projects) or "- (none)"
    if masker is not None:
        lines = masker.mask(lines)
    now = f"current project id: {current}" if current else "No project is selected."
    language = "English" if locale.startswith("en") else "Turkish"
    return SYSTEM.format(language=language, projects=lines, current=now)


def _error(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        details = exc.errors(include_url=False, include_context=False)
        return dumps({"error": "invalid_arguments", "details": details})
    if isinstance(exc, PermissionDenied):
        return dumps({"error": "permission_denied"})
    if isinstance(exc, NotFound):
        return dumps({"error": "not_found"})
    return dumps({"error": "failed"})


async def ask(
    session: AsyncSession,
    ctx: ServiceContext,
    question: str,
    *,
    provider: LLMProvider | None,
    locale: str = "tr",
    project_id: uuid.UUID | None = None,
    history: list[tuple[str, str]] | None = None,  # (role "user"|"assistant", text)
) -> Answer:
    if not service.allowed(ctx):
        raise PermissionDenied(f"{service.USE} required")
    settings = await service.load_settings(session, ctx.org_id)
    if not settings.enabled or provider is None:
        raise AssistantOff
    today = await usage(session, ctx, settings)
    if today.user_questions >= settings.daily_limit_user:
        raise LimitReached("user")
    if today.org_questions >= settings.daily_limit_org:
        raise LimitReached("org")

    masker = await service.masker_for(session, ctx.org_id) if settings.mask_parties else None
    projects = await _projects(session, ctx)
    if project_id is not None and project_id not in {p.id for p in projects}:
        project_id = None
    described = await service.available_tools(session, ctx)
    paths = {t["name"]: t["web_path"] for t in described}
    specs = [ToolSpec(t["name"], translate(t["description_key"], "en"), t["input_schema"])
             for t in described]  # fmt: skip

    def masked(text: str) -> str:
        return masker.mask(text) if masker is not None else text

    messages: list[Message] = []
    for role, text in (history or [])[-6:]:
        messages.append(UserText(masked(text)) if role == "user" else AssistantText(masked(text)))
    messages.append(UserText(masked(question)))

    system = _system(projects, project_id, locale, masker)
    answer = Answer(text="")
    outputs: list[Any] = []
    used: list[str] = []
    tokens_in = tokens_out = 0
    for _ in range(MAX_TURNS):
        turn = await provider.complete(system=system, messages=messages, tools=specs)
        tokens_in += turn.input_tokens
        tokens_out += turn.output_tokens
        if not turn.tool_calls:
            answer.text = turn.text
            break
        messages.append(turn.as_message())
        results: list[tuple[str, str, bool]] = []
        for call in turn.tool_calls:
            used.append(call.name)
            try:
                result = await service.run_tool(session, ctx, call.name, call.args,
                                                settings=settings, masker=masker)  # fmt: skip
            except (ValidationError, PermissionDenied, NotFound, KeyError, ValueError) as exc:
                results.append((call.id, _error(exc), True))
                continue
            outputs.append(result.data)
            answer.truncated += result.truncated
            payload: dict[str, Any] = {"data": result.data}
            if result.truncated:
                payload["truncated"] = result.truncated
            results.append((call.id, dumps(payload), False))
        messages.append(ToolResults(tuple(results)))
    else:
        answer.stopped = True
        answer.text = translate("assistant.chat.too_many_steps", locale)

    answer.unverified = unverified(answer.text, outputs)
    if masker is not None:
        answer.text = str(masker.unmask(answer.text))
    for name in dict.fromkeys(used):
        if paths.get(name):
            answer.tools.append({"name": name, "web_path": paths[name]})

    await count(session, ctx, tokens_in, tokens_out)
    record_event(session, action="ask", entity="assistant.chat", entity_id=str(ctx.user_id),
                 org_id=ctx.org_id, user_id=ctx.user_id,
                 changes={"question": question, "tools": used, "provider": provider.name,
                          "unverified": answer.unverified})  # fmt: skip
    await session.flush()
    return answer

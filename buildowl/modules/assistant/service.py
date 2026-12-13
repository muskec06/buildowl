"""assistant service: the tool layer between a language model and the modules (D-132).

The assistant never touches tables or writes SQL: it lists and calls the read-only tools
other modules declare (`core.tools`) with the asking user's context, so permissions and
amount masks apply as in the app. What goes to the model provider is shaped here:
- long lists are cut to `max_rows` and the cut is reported (`truncated`),
- with `assistant.mask_parties` on, company names are replaced by stable aliases
  ("Firma-1", ...) before leaving the server and put back in the answer (`Masker.unmask`).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.models import Party
from buildowl.core.parameters import get_parameters
from buildowl.core.tools import call_tool, describe_tools

__all__ = [
    "USE",
    "Masker",
    "Settings",
    "ToolResult",
    "available_tools",
    "load_settings",
    "masker_for",
    "run_tool",
    "shrink",
]

USE = "assistant.use"
PREFIX = "assistant."
ALIAS = "Firma-{n}"
MIN_NAME = 3  # shorter names would mask ordinary words


@dataclass(frozen=True, slots=True)
class Settings:
    """Org parameters `assistant.*` (strings in core_parameter)."""

    enabled: bool = False
    mask_parties: bool = True
    daily_limit_user: int = 30  # questions per user per day
    daily_limit_org: int = 300
    max_rows: int = 50  # list items per tool answer


def _flag(raw: str) -> bool:
    return raw.strip().lower() in {"1", "true", "yes", "on", "evet"}


async def load_settings(session: AsyncSession, org_id: uuid.UUID) -> Settings:
    raw = await get_parameters(session, org_id, None, PREFIX)
    values: dict[str, Any] = {}
    for name in Settings.__dataclass_fields__:
        text = raw.get(PREFIX + name)
        if text is None:
            continue
        if name in {"enabled", "mask_parties"}:
            values[name] = _flag(text)
        else:
            try:
                values[name] = max(0, int(text))
            except ValueError:
                continue  # a typo keeps the default
    return Settings(**values)


def allowed(ctx: ServiceContext) -> bool:
    """`assistant.use` org-wide or in any project."""
    return ctx.can(USE) or any(USE in perms for perms in ctx.project_permissions.values())


def _require_use(ctx: ServiceContext) -> None:
    if not allowed(ctx):
        raise PermissionDenied(f"{USE} required")


# --- masking ---------------------------------------------------------------------------


@dataclass(slots=True)
class Masker:
    """Company names <-> aliases for one org; the alias of a name never changes while the
    party list does not (ordered by name, then id)."""

    aliases: dict[str, str] = field(default_factory=dict[str, str])  # name -> alias
    _forward: re.Pattern[str] | None = None
    _back: re.Pattern[str] | None = None

    def __post_init__(self) -> None:
        if self.aliases:
            names = sorted(self.aliases, key=len, reverse=True)  # longest first
            self._forward = re.compile("|".join(re.escape(n) for n in names))
            reverse = sorted(self.aliases.values(), key=len, reverse=True)
            self._back = re.compile("|".join(rf"{re.escape(a)}(?!\d)" for a in reverse))

    def mask(self, value: Any) -> Any:
        return self._walk(value, self._mask_text)

    def unmask(self, value: Any) -> Any:
        return self._walk(value, self._unmask_text)

    def _mask_text(self, text: str) -> str:
        if self._forward is None:
            return text
        return self._forward.sub(lambda m: self.aliases[m.group(0)], text)

    def _unmask_text(self, text: str) -> str:
        if self._back is None:
            return text
        names = {alias: name for name, alias in self.aliases.items()}
        return self._back.sub(lambda m: names[m.group(0)], text)

    def _walk(self, value: Any, fn: Any) -> Any:
        if isinstance(value, str):
            return fn(value)
        if isinstance(value, dict):
            return {k: self._walk(v, fn) for k, v in value.items()}  # pyright: ignore[reportUnknownVariableType]
        if isinstance(value, list):
            return [self._walk(v, fn) for v in value]  # pyright: ignore[reportUnknownVariableType]
        return value


async def masker_for(session: AsyncSession, org_id: uuid.UUID) -> Masker:
    rows = await session.execute(
        select(Party.name, Party.id).where(Party.org_id == org_id).order_by(Party.name, Party.id)
    )
    aliases: dict[str, str] = {}
    for name, _ in rows:
        name = name.strip()
        if len(name) >= MIN_NAME and name not in aliases:
            aliases[name] = ALIAS.format(n=len(aliases) + 1)
    return Masker(aliases)


# --- tool calls ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ToolResult:
    name: str
    data: dict[str, Any]
    truncated: list[str]  # "<path>: <kept>/<total>" for every cut list


def shrink(value: Any, max_rows: int, path: str = "") -> tuple[Any, list[str]]:
    """Cut every list longer than `max_rows` (nested lists too)."""
    notes: list[str] = []
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():  # pyright: ignore[reportUnknownVariableType]
            out[str(key)], sub = shrink(item, max_rows, f"{path}.{key}" if path else str(key))  # pyright: ignore[reportUnknownArgumentType]
            notes += sub
        return out, notes
    if isinstance(value, list):
        items: list[Any] = list(value)  # pyright: ignore[reportUnknownArgumentType]
        if len(items) > max_rows:
            notes.append(f"{path or '.'}: {max_rows}/{len(items)}")
            items = items[:max_rows]
        kept: list[Any] = []
        for i, item in enumerate(items):
            done, sub = shrink(item, max_rows, f"{path}[{i}]")
            kept.append(done)
            notes += sub
        return kept, notes
    return value, notes


async def available_tools(session: AsyncSession, ctx: ServiceContext) -> list[dict[str, Any]]:
    """Tools the caller's assistant may use (name, description key, JSON schemas)."""
    _require_use(ctx)
    return await describe_tools(session, ctx)


async def run_tool(
    session: AsyncSession,
    ctx: ServiceContext,
    name: str,
    args: dict[str, Any],
    *,
    settings: Settings,
    masker: Masker | None = None,
) -> ToolResult:
    """Call a tool for the model: arguments arrive masked (aliases back to names), the answer
    leaves as JSON, shortened and masked. Tool errors (NotFound, PermissionDenied, pydantic
    ValidationError) propagate for the chat loop to report to the model."""
    _require_use(ctx)
    if masker is not None:
        args = masker.unmask(args)
    out = await call_tool(session, ctx, name, args)
    data, notes = shrink(out.model_dump(mode="json"), settings.max_rows)
    if masker is not None:
        data = masker.mask(data)
    return ToolResult(name=name, data=data, truncated=notes)

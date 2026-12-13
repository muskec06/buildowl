"""Assistant evaluation (D-138): questions with the tools they need and the figures the answer
must give (`evals/assistant/cases.toml`), asked through `chat.ask` and scored.

- tool hit: every expected tool was called ("a|b": either of them)
- figure hit: every expected figure appears in the answer (Turkish or English notation)
- pass: both, and no unverified number in the answer

`OracleProvider` calls the case's tools with its arguments and quotes every number of their
output: it checks the data, the tools and the pipeline without a model (CI). A real provider
measures the model (paid; run by hand)."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.modules.assistant import chat
from buildowl.modules.assistant.providers import (
    LLMProvider,
    Message,
    ToolCall,
    ToolResults,
    ToolSpec,
    Turn,
)

__all__ = ["Case", "OracleProvider", "Outcome", "load_cases", "run", "summary", "table"]

_NUMERIC = re.compile(r"-?\d+(?:\.\d+)?")
_REF = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    question: str
    tools: tuple[str, ...]  # "a|b" accepts either tool
    figures: tuple[Decimal, ...]
    calls: tuple[tuple[str, dict[str, Any]], ...]  # for the oracle
    locale: str = "tr"


@dataclass(slots=True)
class Outcome:
    case: Case
    called: list[str] = field(default_factory=list[str])
    missing: list[Decimal] = field(default_factory=list[Decimal])
    unverified: list[str] = field(default_factory=list[str])
    answer: str = ""
    error: str | None = None

    @property
    def tool_hit(self) -> bool:
        return all(set(want.split("|")) & set(self.called) for want in self.case.tools)

    @property
    def figure_hit(self) -> bool:
        return not self.missing

    @property
    def passed(self) -> bool:
        return self.error is None and self.tool_hit and self.figure_hit and not self.unverified


def load_cases(path: Path) -> list[Case]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    cases: list[Case] = []
    for item in raw["case"]:
        calls = tuple((c["tool"], dict(c.get("args", {}))) for c in item["calls"])
        cases.append(Case(
            id=item["id"], question=item["question"], locale=item.get("locale", "tr"),
            tools=tuple(item.get("tools", [name for name, _ in calls])),
            figures=tuple(Decimal(f) for f in item.get("figures", [])), calls=calls,
        ))  # fmt: skip
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate case id")
    return cases


def _fill(value: Any, refs: dict[str, str]) -> Any:
    if isinstance(value, str):
        return _REF.sub(lambda m: refs[m.group(1)], value)
    if isinstance(value, dict):
        return {k: _fill(v, refs) for k, v in value.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(value, list):
        return [_fill(v, refs) for v in value]  # pyright: ignore[reportUnknownVariableType]
    return value


def _numbers(value: Any, into: list[str]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float):
        into.append(str(value))
    elif isinstance(value, str):
        if _NUMERIC.fullmatch(value):
            into.append(value)
    elif isinstance(value, dict):
        for v in value.values():  # pyright: ignore[reportUnknownVariableType]
            _numbers(v, into)
    elif isinstance(value, list):
        for v in value:  # pyright: ignore[reportUnknownVariableType]
            _numbers(v, into)


@dataclass(slots=True)
class OracleProvider:
    """Calls the case's tools, then quotes every number of their output."""

    calls: Sequence[tuple[str, dict[str, Any]]]
    name: str = "oracle"

    async def complete(
        self, *, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> Turn:
        last = messages[-1]
        if not isinstance(last, ToolResults):
            return Turn(tool_calls=tuple(ToolCall(f"c{i}", name, args)
                                         for i, (name, args) in enumerate(self.calls)))  # fmt: skip
        found: list[str] = []
        for _, text, is_error in last.results:
            if not is_error:
                _numbers(json.loads(text), found)
        return Turn(text="; ".join(dict.fromkeys(found)) or "-")


def _mentions(answer: str, figure: Decimal) -> bool:
    """Sign aside: "-156.500,00", "156.500,00 TL aşım" and "(156,500.00)" all count."""
    want = abs(figure).normalize()
    return any(want in chat.readings(t) for t in chat.numbers_in(answer))


async def run(
    session: AsyncSession,
    ctx: ServiceContext,
    cases: Sequence[Case],
    refs: dict[str, str],
    provider_for: Callable[[Case, list[tuple[str, dict[str, Any]]]], LLMProvider],
    *,
    project_id: Any = None,
) -> list[Outcome]:
    """Ask every case as `ctx` (current project `project_id`); each in a savepoint, so one
    failing case does not stop the rest."""
    outcomes: list[Outcome] = []
    for case in cases:
        outcome = Outcome(case)
        try:
            calls = [(name, _fill(args, refs)) for name, args in case.calls]
            async with session.begin_nested():
                answer = await chat.ask(session, ctx, _fill(case.question, refs),
                                        provider=provider_for(case, calls),
                                        locale=case.locale, project_id=project_id)  # fmt: skip
        except Exception as exc:  # a case error is a result, not a crash
            outcome.error = f"{type(exc).__name__}: {exc}"
        else:
            outcome.answer = answer.text
            outcome.called = [t["name"] for t in answer.tools]
            outcome.unverified = answer.unverified
            outcome.missing = [f for f in case.figures if not _mentions(answer.text, f)]
        outcomes.append(outcome)
    return outcomes


@dataclass(frozen=True, slots=True)
class Summary:
    cases: int
    passed: int
    tool_hits: int
    figures: int
    figure_hits: int
    unverified: int

    @property
    def score(self) -> float:
        return self.passed / self.cases if self.cases else 0.0


def summary(outcomes: Sequence[Outcome]) -> Summary:
    total_figures = sum(len(o.case.figures) for o in outcomes)
    missing = sum(len(o.case.figures) if o.error else len(o.missing) for o in outcomes)
    return Summary(
        cases=len(outcomes), passed=sum(o.passed for o in outcomes),
        tool_hits=sum(o.tool_hit and o.error is None for o in outcomes),
        figures=total_figures, figure_hits=total_figures - missing,
        unverified=sum(len(o.unverified) for o in outcomes),
    )  # fmt: skip


def table(outcomes: Sequence[Outcome]) -> str:
    """Plain-text result table (one row per case) and the totals."""
    rows = [f"{'case':<28} {'tool':<5} {'figures':<8} {'unver.':<6} result"]
    for o in outcomes:
        n = len(o.case.figures)
        got = 0 if o.error else n - len(o.missing)
        result = "ok" if o.passed else (o.error or _why(o))
        rows.append(f"{o.case.id:<28} {'yes' if o.tool_hit else 'no':<5} {f'{got}/{n}':<8} "
                    f"{len(o.unverified):<6} {result}")  # fmt: skip
    s = summary(outcomes)
    rows.append("")
    rows.append(
        f"passed {s.passed}/{s.cases} ({s.score:.0%}); tools {s.tool_hits}/{s.cases}; "
        f"figures {s.figure_hits}/{s.figures}; unverified numbers {s.unverified}"
    )
    return "\n".join(rows)


def _why(o: Outcome) -> str:
    parts: list[str] = []
    if not o.tool_hit:
        parts.append(
            "tools " + ",".join(w for w in o.case.tools if not set(w.split("|")) & set(o.called))
        )
    if o.missing:
        parts.append("missing " + ",".join(str(f) for f in o.missing))
    if o.unverified:
        parts.append("unverified " + ",".join(o.unverified))
    return "; ".join(parts)

"""Evaluation set and scoring (D-138), without a database."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from buildowl.core.modules import load_modules
from buildowl.core.registry import registry
from buildowl.modules.assistant import evaluation
from buildowl.modules.assistant.evaluation import Case, OracleProvider, Outcome
from buildowl.modules.assistant.providers import ToolResults, UserText

CASES = Path(__file__).resolve().parents[4] / "evals" / "assistant" / "cases.toml"


def _case(**kw: object) -> Case:
    base: dict[str, object] = {"id": "x", "question": "?", "tools": ("a.b",), "figures": (),
                               "calls": (("a.b", {}),)}  # fmt: skip
    return Case(**(base | kw))  # type: ignore[arg-type]


def test_the_set_is_large_mostly_turkish_and_names_real_tools() -> None:
    load_modules()
    known = {t.name for m in registry.modules.values() for t in m.assistant_tools}
    cases = evaluation.load_cases(CASES)
    assert len(cases) >= 30
    assert sum(c.locale == "tr" for c in cases) > len(cases) * 3 / 4
    for case in cases:
        names = {n for want in case.tools for n in want.split("|")}
        assert names <= known and {n for n, _ in case.calls} <= known, case.id
        assert all(f > 0 for f in case.figures), case.id
    assert len({c.tools[0].split("|")[0].split(".")[0] for c in cases}) >= 6  # modules covered


def test_figures_count_in_any_notation_sign_aside() -> None:
    case = _case(figures=(Decimal("-156500.00"), Decimal("88000")))
    ok = Outcome(case, called=["a.b"], answer="Sapma 156.500,00 TL; inşaat 88,000.00.")
    ok.missing = [f for f in case.figures if not evaluation._mentions(ok.answer, f)]  # pyright: ignore[reportPrivateUsage]
    assert ok.passed
    assert not evaluation._mentions("15.650,00", Decimal("156500"))  # pyright: ignore[reportPrivateUsage]


def test_tool_alternatives_errors_and_table() -> None:
    either = _case(tools=("a.b|c.d",))
    assert Outcome(either, called=["c.d"]).tool_hit
    assert not Outcome(either, called=["e.f"]).tool_hit
    failed = Outcome(_case(id="broken", figures=(Decimal(5000),)), error="ProviderError: x")
    unverified = Outcome(_case(id="made-up"), called=["a.b"], unverified=["12.345,00"])
    text = evaluation.table([Outcome(_case(), called=["a.b"]), failed, unverified])
    assert "broken" in text and "ProviderError" in text and "unverified 12.345,00" in text
    s = evaluation.summary([Outcome(_case(), called=["a.b"]), failed, unverified])
    assert (s.passed, s.cases, s.figures, s.figure_hits, s.unverified) == (1, 3, 1, 0, 1)
    assert text.endswith("figures 0/1; unverified numbers 1")


async def test_oracle_calls_the_case_tools_then_quotes_numbers() -> None:
    oracle = OracleProvider([("a.b", {"project_id": "p"})])
    first = await oracle.complete(system="", messages=[UserText("?")], tools=[])
    assert [(c.name, c.args) for c in first.tool_calls] == [("a.b", {"project_id": "p"})]
    data = {"data": {"total": "103552.00", "count": 2, "id": "0b8e-11", "day": "2026-11-30"}}
    results = ToolResults((("c0", json.dumps(data), False), ("c1", "{}", True)))
    last = await oracle.complete(system="", messages=[UserText("?"), results], tools=[])
    assert last.text == "103552.00; 2" and not last.tool_calls


def test_refs_fill_nested_arguments() -> None:
    filled = evaluation._fill({"a": ["{x}", {"b": "id-{x}"}], "n": 3}, {"x": "7"})  # pyright: ignore[reportPrivateUsage]
    assert filled == {"a": ["7", {"b": "id-7"}], "n": 3}

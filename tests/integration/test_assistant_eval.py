"""The evaluation set against its fictional data (D-138): the oracle passes every case, a
provider that names wrong figures or skips the tool fails, nothing is left behind."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl import assistant_eval
from buildowl.core.models import Org
from buildowl.modules.assistant import evaluation
from buildowl.modules.assistant.evaluation import Case, OracleProvider
from buildowl.modules.assistant.providers import FakeProvider, LLMProvider, Turn

pytestmark = pytest.mark.db
CASES = evaluation.load_cases(Path(__file__).resolve().parents[2] / "evals/assistant/cases.toml")


def _oracle(_case: Case, calls: list[tuple[str, dict[str, Any]]]) -> LLMProvider:
    return OracleProvider(calls)


async def test_oracle_passes_every_case(session: AsyncSession) -> None:
    data = await assistant_eval.build(session)
    outcomes = await evaluation.run(session, data.ctx, CASES, data.refs, _oracle,
                                    project_id=data.project_id)  # fmt: skip
    assert [o.case.id for o in outcomes if not o.passed] == [], evaluation.table(outcomes)
    assert evaluation.summary(outcomes).score == 1.0


async def test_wrong_answers_are_caught(session: AsyncSession) -> None:
    data = await assistant_eval.build(session)
    picked = [c for c in CASES if c.id in {"summary-debt", "cost-budget"}]

    def guesser(_case: Case, _calls: list[tuple[str, dict[str, Any]]]) -> LLMProvider:
        return FakeProvider(turns=[Turn(text="Yaklaşık 800.000,00 TL.")])  # no tool, made up

    outcomes = await evaluation.run(session, data.ctx, picked, data.refs, guesser,
                                    project_id=data.project_id)  # fmt: skip
    assert [(o.tool_hit, o.figure_hit, o.unverified) for o in outcomes] == [
        (False, False, ["800.000,00"]),
        (False, False, ["800.000,00"]),
    ]
    assert evaluation.summary(outcomes).passed == 0


async def test_a_failing_case_does_not_stop_the_rest(session: AsyncSession) -> None:
    data = await assistant_eval.build(session)
    bad = Case(id="bad", question="?", tools=("contract.claims",), figures=(),
               calls=(("contract.claims", {"project_id": "{missing_ref}"}),))  # fmt: skip
    outcomes = await evaluation.run(session, data.ctx, [bad, CASES[0]], data.refs, _oracle,
                                    project_id=data.project_id)  # fmt: skip
    assert outcomes[0].error is not None and outcomes[1].passed
    orgs = await session.scalar(select(func.count()).select_from(Org).where(
        Org.slug == assistant_eval.ORG_SLUG))  # fmt: skip
    assert orgs == 1  # the test session rolls it back; the CLI rolls back its own transaction

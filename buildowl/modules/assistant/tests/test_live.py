"""Real Claude API round trip (D-134); runs only with a key: `uv run pytest -q -m live`.

Uses fictional data only; never send company data from tests."""

from __future__ import annotations

import os

import pytest

from buildowl.modules.assistant.providers import (
    ClaudeProvider,
    Message,
    ToolResults,
    ToolSpec,
    UserText,
)

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not (
            os.environ.get("BUILDOWL_ANTHROPIC_API_KEY")
            and os.environ.get("BUILDOWL_ANTHROPIC_MODEL")
        ),
        reason="BUILDOWL_ANTHROPIC_API_KEY / BUILDOWL_ANTHROPIC_MODEL not set",
    ),
]
PID = "8d9f3c1e-0000-4000-8000-000000000001"
SPEC = ToolSpec(
    "finance.cash_flow",
    "Cash flow and open debt of a project. Amounts are strings with two decimals (TRY).",
    {
        "type": "object",
        "properties": {"project_id": {"type": "string"}},
        "required": ["project_id"],
    },
)
SYSTEM = (
    "Answer only from tool results; never invent figures. Reply in Turkish, one sentence.\n"
    f"current project id: {PID}"
)


async def test_claude_calls_the_tool_and_quotes_its_figure() -> None:
    claude = ClaudeProvider(os.environ["BUILDOWL_ANTHROPIC_API_KEY"],
                            os.environ["BUILDOWL_ANTHROPIC_MODEL"])  # fmt: skip
    messages: list[Message] = [UserText("Örnek Proje'de açık borcumuz ne kadar?")]
    first = await claude.complete(system=SYSTEM, messages=messages, tools=[SPEC])
    assert [c.name for c in first.tool_calls] == ["finance.cash_flow"]
    assert first.tool_calls[0].args.get("project_id") == PID
    messages += [first.as_message(), ToolResults(((first.tool_calls[0].id,
                 '{"data":{"open_debt":"103552.00","paid":"0.00"}}', False),))]  # fmt: skip
    final = await claude.complete(system=SYSTEM, messages=messages, tools=[SPEC])
    assert final.tool_calls == ()
    assert "103" in final.text and "552" in final.text, final.text
    assert final.input_tokens > 0 and final.output_tokens > 0

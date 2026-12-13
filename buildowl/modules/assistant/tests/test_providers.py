"""Providers and the number check, without a database or network."""

from __future__ import annotations

import json
from typing import Any

import anthropic
import httpx2
import pytest

from buildowl.modules.assistant import providers
from buildowl.modules.assistant.chat import unverified
from buildowl.modules.assistant.providers import (
    ClaudeProvider,
    FakeProvider,
    ProviderError,
    ToolCall,
    ToolResults,
    ToolSpec,
    Turn,
    UserText,
)

SPEC = ToolSpec(
    "finance.cash_flow",
    "Cash flow of a project.",
    {
        "type": "object",
        "properties": {"project_id": {"type": "string"}},
        "required": ["project_id"],
    },
)
PID = "8d9f3c1e-0000-4000-8000-000000000001"


def test_numbers_are_checked_in_both_notations() -> None:
    outputs = [{"open_debt": "103552.00", "rows": [{"day": "2026-11-30"}] * 12, "rate": 0.25}]
    answer = "Açık borç 103.552,00 TL (103,552.00); 12 kayıt, 2026 Kasım, oran 0.25, 3 sipariş."
    assert unverified(answer, outputs) == []
    assert unverified("Borç 99.000,00 TL, 15 gün, 7 adet", outputs) == ["99.000,00", "15"]


async def test_fake_provider_calls_a_tool_then_quotes_it() -> None:
    fake = FakeProvider()
    system = f"... current project id: {PID}"
    first = await fake.complete(system=system, messages=[UserText("borç?")], tools=[SPEC])
    assert first.tool_calls == (ToolCall("call-1", "finance.cash_flow", {"project_id": PID}),)
    second = await fake.complete(
        system=system,
        messages=[UserText("borç?"), first.as_message(),
                  ToolResults((("call-1", '{"data":{"open_debt":"103552.00"}}', False),))],
    tools=[SPEC])  # fmt: skip
    assert second.text == "finance.cash_flow: 103552.00"
    scripted = FakeProvider(turns=[Turn(text="merhaba")])
    assert (await scripted.complete(system="", messages=[], tools=[])).text == "merhaba"
    assert len(fake.calls) == 2


def _client(handler: Any) -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(
        api_key="test-key", max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )  # fmt: skip


def _message(content: list[dict[str, Any]], stop: str = "end_turn") -> dict[str, Any]:
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": "test-model",
            "content": content, "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 120, "output_tokens": 30}}  # fmt: skip


async def test_claude_provider_maps_tools_and_replays_blocks() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(json.loads(request.content))
        assert request.headers["authorization"] == "Bearer test-key"
        if len(seen) == 1:
            blocks = [{"type": "tool_use", "id": "tu_1", "name": "finance__cash_flow",
                       "input": {"project_id": PID}}]  # fmt: skip
            return httpx2.Response(200, json=_message(blocks, "tool_use"))
        return httpx2.Response(200, json=_message([{"type": "text", "text": "Borç 103.552,00"}]))

    claude = ClaudeProvider("test-key", "test-model", client=_client(handler))
    turn = await claude.complete(system="sys", messages=[UserText("borç?")], tools=[SPEC])
    assert turn.tool_calls == (ToolCall("tu_1", "finance.cash_flow", {"project_id": PID}),)
    assert (turn.input_tokens, turn.output_tokens) == (120, 30)
    assert seen[0]["tools"][0]["name"] == "finance__cash_flow"
    assert seen[0]["model"] == "test-model" and seen[0]["system"] == "sys"

    history = [UserText("borç?"), turn.as_message(),
               ToolResults((("tu_1", '{"data":{}}', False),))]  # fmt: skip
    final = await claude.complete(system="sys", messages=history, tools=[SPEC])
    assert final.text == "Borç 103.552,00" and final.tool_calls == ()
    sent = seen[1]["messages"]
    assert sent[1] == {"role": "assistant", "content": turn.raw}  # blocks back unchanged
    assert sent[2]["content"][0]["tool_use_id"] == "tu_1"


async def test_claude_provider_errors_become_provider_errors() -> None:
    def refuse(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=_message([], "refusal"))

    def broken(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={"type": "error", "error": {
            "type": "authentication_error", "message": "invalid x-api-key"}})  # fmt: skip

    for handler in (refuse, broken):
        claude = ClaudeProvider("test-key", "test-model", client=_client(handler))
        with pytest.raises(ProviderError):
            await claude.complete(system="", messages=[UserText("?")], tools=[])


def test_provider_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("BUILDOWL_ASSISTANT_PROVIDER", "BUILDOWL_ANTHROPIC_API_KEY",
                 "BUILDOWL_ANTHROPIC_MODEL"):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    assert providers.get_provider() is None
    monkeypatch.setenv("BUILDOWL_ASSISTANT_PROVIDER", "fake")
    assert isinstance(providers.get_provider(), FakeProvider)
    monkeypatch.setenv("BUILDOWL_ASSISTANT_PROVIDER", "claude")
    monkeypatch.setenv("BUILDOWL_ANTHROPIC_API_KEY", "test-key")
    assert providers.get_provider() is None  # no model named
    monkeypatch.setenv("BUILDOWL_ANTHROPIC_MODEL", "test-model")
    found = providers.get_provider()
    assert isinstance(found, ClaudeProvider) and found is providers.get_provider()

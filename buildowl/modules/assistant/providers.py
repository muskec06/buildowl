"""Language model providers behind one small interface (PROJECT.md section 10, D-134).

The chat loop speaks only these types; a provider turns them into its own API calls.
- `FakeProvider`: scripted turns, no network (tests and e2e).
- `ClaudeProvider`: the Claude Messages API through the official SDK; the key is read only
  from `BUILDOWL_ANTHROPIC_API_KEY`, the model from `BUILDOWL_ANTHROPIC_MODEL`.
`get_provider()` picks one from the environment; None means the assistant is unavailable.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol, cast

if TYPE_CHECKING:
    from anthropic.types import MessageParam, ToolParam

__all__ = [
    "AssistantText",
    "ClaudeProvider",
    "FakeProvider",
    "LLMProvider",
    "Message",
    "ProviderError",
    "ToolCall",
    "ToolResults",
    "ToolSpec",
    "Turn",
    "UserText",
    "get_provider",
]


class ProviderError(Exception):
    """The provider could not answer (network, key, rate limit, refusal)."""


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True, slots=True)
class UserText:
    text: str


@dataclass(frozen=True, slots=True)
class AssistantText:
    """An earlier answer, or the model's tool-calling turn (`raw` keeps the provider's own
    content blocks so they are sent back unchanged)."""

    text: str
    tool_calls: tuple[ToolCall, ...] = ()
    raw: Any = None


@dataclass(frozen=True, slots=True)
class ToolResults:
    results: tuple[tuple[str, str, bool], ...]  # (call id, JSON text, is_error)


Message = UserText | AssistantText | ToolResults


@dataclass(frozen=True, slots=True)
class Turn:
    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    input_tokens: int = 0
    output_tokens: int = 0
    raw: Any = None

    def as_message(self) -> AssistantText:
        return AssistantText(self.text, self.tool_calls, self.raw)


class LLMProvider(Protocol):
    name: str

    async def complete(
        self, *, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> Turn: ...


# --- fake ------------------------------------------------------------------------------

Script = Callable[[str, Sequence[Message], Sequence[ToolSpec]], Turn]
_NUMBER = re.compile(r"-?\d+\.\d{2}\b")  # amounts


def _demo(system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]) -> Turn:
    """Default fake: call the first project tool (by name) for the current project, then quote
    its amounts."""
    last = messages[-1]
    if isinstance(last, ToolResults):
        call_id, text, is_error = last.results[0]
        name = next(
            (c.name for m in messages if isinstance(m, AssistantText) for c in m.tool_calls
             if c.id == call_id),
            "?",
        )  # fmt: skip
        if is_error:
            return Turn(text=f"{name}: hata.", input_tokens=10, output_tokens=5)
        numbers = _NUMBER.findall(text)[:3]
        return Turn(text=f"{name}: {', '.join(numbers) or '-'}", input_tokens=40, output_tokens=12)
    if not tools and isinstance(last, UserText):  # a summary of given text
        figures = re.findall(r"\d{1,3}(?:[.,]\d{3})+[.,]\d{2}\b", last.text)[:2]
        return Turn(text=f"Özet: {' / '.join(figures) or '-'}.", input_tokens=50, output_tokens=8)
    found = re.search(r"current project id: ([0-9a-f-]{36})", system)
    scoped = sorted(
        (t for t in tools if "project_id" in t.input_schema.get("required", ())),
        key=lambda t: t.name,
    )
    if not scoped or found is None:
        return Turn(text="Hangi proje?", input_tokens=10, output_tokens=3)
    tool = scoped[0]
    call = ToolCall(id="call-1", name=tool.name, args={"project_id": found.group(1)})
    return Turn(tool_calls=(call,), input_tokens=30, output_tokens=8)


@dataclass(slots=True)
class FakeProvider:
    """Scripted provider: `turns` are returned in order; without them `script` (default:
    `_demo`) decides from the conversation. `calls` records every request."""

    turns: list[Turn] = field(default_factory=list[Turn])
    script: Script = _demo
    name: str = "fake"
    calls: list[tuple[str, list[Message], list[ToolSpec]]] = field(
        default_factory=list[tuple[str, list[Message], list[ToolSpec]]]
    )

    async def complete(
        self, *, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> Turn:
        self.calls.append((system, list(messages), list(tools)))
        if self.turns:
            return self.turns.pop(0)
        return self.script(system, messages, tools)


# --- Claude ----------------------------------------------------------------------------

MAX_TOKENS = 4096


def _wire_name(name: str) -> str:
    return name.replace(".", "__")  # tool names allow letters, digits, "_" and "-" only


def _claude_tool(tool: ToolSpec) -> ToolParam:
    schema = cast("Any", tool.input_schema)
    return {"name": _wire_name(tool.name), "description": tool.description, "input_schema": schema}


def _claude_messages(messages: Sequence[Message]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        if isinstance(m, UserText):
            out.append({"role": "user", "content": m.text})
        elif isinstance(m, ToolResults):
            out.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": cid, "content": text, "is_error": err}
                for cid, text, err in m.results
            ]})  # fmt: skip
        elif m.raw is not None:
            out.append({"role": "assistant", "content": m.raw})
        else:
            out.append({"role": "assistant", "content": m.text})
    return out


class ClaudeProvider:
    """Claude Messages API (non-streaming; answers are short)."""

    name = "claude"

    def __init__(self, api_key: str, model: str, client: Any = None) -> None:
        import anthropic

        self.model = model
        self._client = client or anthropic.AsyncAnthropic(api_key=api_key, max_retries=2,
                                                          timeout=60.0)  # fmt: skip

    async def complete(
        self, *, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> Turn:
        import anthropic

        names = {_wire_name(t.name): t.name for t in tools}
        try:
            response = await self._client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=cast("list[MessageParam]", _claude_messages(messages)),
                tools=[_claude_tool(t) for t in tools],
            )
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"status {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError("connection") from exc
        if response.stop_reason == "refusal":
            raise ProviderError("refusal")
        texts: list[str] = []
        calls: list[ToolCall] = []
        for block in response.content:
            if block.type == "text":
                texts.append(block.text)
            elif block.type == "tool_use":
                args = block.input if isinstance(block.input, dict) else {}
                calls.append(ToolCall(block.id, names.get(block.name, block.name), dict(args)))  # pyright: ignore[reportUnknownArgumentType]
        return Turn(
            text="\n".join(texts).strip(),
            tool_calls=tuple(calls),
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            raw=[b.model_dump(mode="json", exclude_none=True) for b in response.content],
        )


# --- selection -------------------------------------------------------------------------

_override: LLMProvider | None = None
_claude: dict[tuple[str, str], ClaudeProvider] = {}  # one HTTP client per key and model


def set_provider(provider: LLMProvider | None) -> None:
    """Tests: use this provider instead of the environment's."""
    global _override
    _override = provider


def get_provider() -> LLMProvider | None:
    """`BUILDOWL_ASSISTANT_PROVIDER`: "fake", "claude" or unset (claude when a key is set)."""
    if _override is not None:
        return _override
    kind = os.environ.get("BUILDOWL_ASSISTANT_PROVIDER", "").strip().lower()
    if kind == "fake":
        return FakeProvider()
    key = os.environ.get("BUILDOWL_ANTHROPIC_API_KEY", "").strip()
    model = os.environ.get("BUILDOWL_ANTHROPIC_MODEL", "").strip()
    if kind in {"", "claude"} and key and model:
        if (key, model) not in _claude:
            _claude[(key, model)] = ClaudeProvider(key, model)
        return _claude[(key, model)]
    return None


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

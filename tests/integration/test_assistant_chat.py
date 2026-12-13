"""Assistant chat over the real tools (D-134): the fake provider asks for finance.cash_flow,
the answer carries the screen figure, masks, limits, audit and the HTTP endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.models import AuditLog, Parameter
from buildowl.core.permissions import load_context
from buildowl.core.users import create_user
from buildowl.modules.assistant import chat, providers
from buildowl.modules.assistant.providers import (
    FakeProvider,
    ToolCall,
    ToolResults,
    Turn,
)
from tests.db.fixtures import login

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"


async def _set(session: AsyncSession, env: dict[str, Any], **values: str) -> None:
    for key, value in values.items():
        session.add(Parameter(org_id=env["org"].id, key=f"assistant.{key}", value=value))
    await session.flush()


async def _user(session: AsyncSession, env: dict[str, Any], email: str, role: str
                ) -> ServiceContext:  # fmt: skip
    user = await create_user(session, env["org"].id, email=email, display_name=role,
                             password=PASSWORD, org_roles=(role,))  # fmt: skip
    return await load_context(session, user)


@pytest.fixture
async def finance(session: AsyncSession, env: dict[str, Any]) -> ServiceContext:
    return await _user(session, env, "finans@example.com", "finance")


async def test_answer_is_tied_to_tool_output(
    session: AsyncSession, env: dict[str, Any], finance: ServiceContext
) -> None:
    fake = FakeProvider()
    with pytest.raises(chat.AssistantOff):  # off until the org turns it on
        await chat.ask(session, finance, "borç?", provider=fake)
    await _set(session, env, enabled="1")
    answer = await chat.ask(session, finance, "Örnek Taşeron 1 borcu?", provider=fake,
                            project_id=env["project"].id)  # fmt: skip
    assert answer.text.startswith("contract.monthly_flow: ")  # first tool by name
    assert answer.unverified == [] and answer.tools[0]["web_path"] == "/contract"

    system, messages, tools = fake.calls[0]
    assert "Firma-1" in str(messages[0]) and "Örnek Taşeron 1" not in str(messages[0])
    assert str(env["project"].id) in system
    assert {"finance.cash_flow", "cost.project_cost"} <= {t.name for t in tools}

    script = FakeProvider(turns=[
        Turn(tool_calls=(ToolCall("a", "finance.cash_flow",
                                  {"project_id": str(env["project"].id)}),)),
        Turn(text="Firma-1 için açık borç 103.552,00 TL; ayrıca 999.999,00 TL."),
    ])  # fmt: skip
    answer = await chat.ask(session, finance, "borç?", provider=script)
    assert answer.text == "Örnek Taşeron 1 için açık borç 103.552,00 TL; ayrıca 999.999,00 TL."
    assert answer.unverified == ["999.999,00"]  # not in any tool output
    result = script.calls[1][1][-1]
    assert isinstance(result, ToolResults) and '"open_debt":"103552.00"' in result.results[0][1]

    audit = (await session.scalars(select(AuditLog).where(
        AuditLog.entity == "assistant.chat", AuditLog.action == "ask"))).all()  # fmt: skip
    assert [a.changes["tools"] for a in audit] == [["contract.monthly_flow"], ["finance.cash_flow"]]
    assert audit[1].changes["question"] == "borç?"


async def test_tool_errors_go_back_to_the_model_and_loops_stop(
    session: AsyncSession, env: dict[str, Any], finance: ServiceContext
) -> None:
    await _set(session, env, enabled="1", mask_parties="0")
    bad = FakeProvider(turns=[
        Turn(tool_calls=(ToolCall("x", "finance.cash_flow", {"project_id": "nope"}),
                         ToolCall("y", "nothing.here", {}))),
        Turn(text="Bulunamadı."),
    ])  # fmt: skip
    answer = await chat.ask(session, finance, "?", provider=bad)
    results = bad.calls[1][1][-1]
    assert isinstance(results, ToolResults)
    assert [(r[0], r[2]) for r in results.results] == [("x", True), ("y", True)]
    assert "invalid_arguments" in results.results[0][1] and "not_found" in results.results[1][1]
    assert answer.text == "Bulunamadı." and answer.tools[0]["name"] == "finance.cash_flow"

    def forever(*_: Any) -> Turn:
        return Turn(tool_calls=(ToolCall("z", "nothing.here", {}),))

    answer = await chat.ask(session, finance, "?", provider=FakeProvider(script=forever))
    assert answer.stopped and answer.text.startswith("Soru çok fazla adım")


async def test_daily_limits_and_permission(
    session: AsyncSession, env: dict[str, Any], finance: ServiceContext
) -> None:
    await _set(session, env, enabled="1", daily_limit_user="2", daily_limit_org="3")
    fake = FakeProvider(script=lambda *_: Turn(text="tamam", input_tokens=5, output_tokens=2))
    for _ in range(2):
        await chat.ask(session, finance, "?", provider=fake)
    with pytest.raises(chat.LimitReached) as hit:
        await chat.ask(session, finance, "?", provider=fake)
    assert hit.value.scope == "user"
    other = await _user(session, env, "yonetici@example.com", "admin")
    await chat.ask(session, other, "?", provider=fake)
    with pytest.raises(chat.LimitReached) as hit:
        await chat.ask(session, other, "?", provider=fake)
    assert hit.value.scope == "org"
    settings = await chat.service.load_settings(session, env["org"].id)
    used = await chat.usage(session, finance, settings)
    assert (used.user_questions, used.org_questions, used.input_tokens) == (2, 3, 10)

    nobody = ServiceContext(env["org"].id, finance.user_id, org_permissions=frozenset())
    with pytest.raises(PermissionDenied):
        await chat.ask(session, nobody, "?", provider=fake)


@pytest.fixture
async def fake_api(api: AsyncClient) -> AsyncIterator[AsyncClient]:
    providers.set_provider(FakeProvider())
    yield api
    providers.set_provider(None)


async def test_chat_and_usage_endpoints(
    fake_api: AsyncClient, session: AsyncSession, env: dict[str, Any], finance: ServiceContext
) -> None:
    await login(fake_api, "finans@example.com")
    usage = (await fake_api.get("/api/v1/assistant/usage")).json()
    assert (usage["enabled"], usage["available"], usage["user_questions"]) == (False, True, 0)
    off = await fake_api.post("/api/v1/assistant/chat", json={"question": "borç?"})
    assert (off.status_code, off.json()["detail"]["code"]) == (409, "assistant_off")

    await _set(session, env, enabled="1", daily_limit_user="1")
    body = {
        "question": "borç?",
        "project_id": str(env["project"].id),
        "history": [{"role": "user", "text": "merhaba"}, {"role": "assistant", "text": "?"}],
    }
    response = await fake_api.post("/api/v1/assistant/chat", json=body)
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["answer"].startswith("contract.monthly_flow: ") and out["unverified"] == []
    assert out["tools"] == [{"name": "contract.monthly_flow", "web_path": "/contract"}]
    assert out["usage"]["user_questions"] == 1
    again = await fake_api.post("/api/v1/assistant/chat", json=body)
    assert (again.status_code, again.json()["detail"]["code"]) == (429, "assistant_limit_user")

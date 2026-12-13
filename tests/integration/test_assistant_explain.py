"""Claim explanation and screen help tools (D-136): steps from calc add up to the stored
payable, the amount mask applies, screens follow the caller's permissions."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.modules.assistant import chat, service
from buildowl.modules.assistant.providers import FakeProvider, ToolCall, Turn
from buildowl.modules.assistant.service import Settings
from tests.integration.test_assistant_chat import _set, _user

pytestmark = pytest.mark.db
READ = frozenset({"assistant.use", "contract.read", "core.amounts.read"})


async def _run(session: AsyncSession, ctx: ServiceContext, name: str, args: dict[str, Any]
               ) -> Any:  # fmt: skip
    return (await service.run_tool(session, ctx, name, args, settings=Settings())).data


async def test_claim_is_explained_step_by_step(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = ServiceContext(env["org"].id, uuid.uuid4(), org_permissions=READ)
    listed = await _run(session, ctx, "contract.claims", {"project_id": str(env["project"].id)})
    assert [i["payable"] for i in listed["items"]] == ["103552.00"]
    claim_id = listed["items"][0]["claim_id"]
    assert claim_id == str(env["claim"].id) and listed["items"][0]["party"] == "Örnek Taşeron 1"

    out = await _run(session, ctx, "contract.claim_explain", {"claim_id": claim_id})
    lines = {line["key"]: line for line in out["lines"]}
    assert [line["key"] for line in out["lines"]][::11] == ["gross", "payable"]
    total = sum(Decimal(line["amount"]) * line["sign"] for line in out["lines"])
    assert total == Decimal(lines["payable"]["amount"]) == Decimal("103552.00")
    assert (lines["retention"]["rate"], lines["retention"]["source"]) == ("0.05", "rate")
    assert lines["advance_offset"]["amount"] == "10000.00"  # advance 100 000 / amount 1 000 000

    hidden = ServiceContext(env["org"].id, uuid.uuid4(),
                            org_permissions=READ - {"core.amounts.read"})  # fmt: skip
    masked = await _run(session, hidden, "contract.claim_explain", {"claim_id": claim_id})
    assert {line["amount"] for line in masked["lines"]} == {None}


async def test_screens_follow_permissions(session: AsyncSession, env: dict[str, Any]) -> None:
    viewer = ServiceContext(env["org"].id, uuid.uuid4(), org_permissions=READ)
    paths = {
        s["path"]: s for s in (await _run(session, viewer, "assistant.screens", {}))["screens"]
    }
    assert paths["/contract/claims"]["label_tr"] == "Hakedişler"
    assert paths["/contract/claims"]["label_en"] == "Progress claims"
    assert "/system" not in paths and "/finance" not in paths and "/approvals" in paths
    admin = ServiceContext(env["org"].id, uuid.uuid4(),
                           org_permissions=READ | {"core.system.read"})  # fmt: skip
    assert "/system" in {
        s["path"] for s in (await _run(session, admin, "assistant.screens", {}))["screens"]
    }


async def test_chat_explains_a_claim_with_its_figures(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    await _set(session, env, enabled="1")
    finance = await _user(session, env, "finans2@example.com", "finance")
    call = ToolCall("a", "contract.claim_explain", {"claim_id": str(env["claim"].id)})
    script = FakeProvider(turns=[
        Turn(tool_calls=(call,)),
        Turn(text="Brüt 100.000,00 TL; %5 teminat 5.000,00 TL; avans kesintisi 10.000,00 TL; "
                  "ödenecek 103.552,00 TL."),
    ])  # fmt: skip
    answer = await chat.ask(session, finance, "Bu hakediş neden bu tutar?", provider=script)
    assert answer.unverified == []
    assert answer.tools == [{"name": "contract.claim_explain", "web_path": "/contract/claims"}]

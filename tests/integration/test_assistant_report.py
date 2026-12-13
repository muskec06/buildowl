"""Period report draft (D-137): sections from the tools, every figure found in tool output,
an optional model summary checked the same way, the HTTP endpoint."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog
from buildowl.modules.assistant import chat, report, service
from buildowl.modules.assistant.providers import FakeProvider
from buildowl.modules.assistant.service import Settings
from tests.db.fixtures import login
from tests.integration.test_assistant_chat import _set, _user, fake_api  # noqa: F401

pytestmark = pytest.mark.db
NOV = (date(2026, 11, 1), date(2026, 11, 30))


def test_money_text() -> None:
    assert report.money_text("103552.00", "tr") == "103.552,00"
    assert report.money_text("-1234567.50", "en") == "-1,234,567.50"
    assert (report.money_text("12.5", "tr"), report.money_text(None, "tr")) == ("12,5", "—")


async def test_draft_from_tools_with_checked_figures(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    ctx = await _user(session, env, "yonetici@example.com", "admin")
    pid = env["project"].id
    draft = await report.draft_report(session, ctx, pid, *NOV)
    assert [s.key for s in draft.sections] == ["claims", "cash", "cost", "progress", "delays"]
    claims = draft.sections[0]
    assert claims.web_path == "/contract" and claims.lines == [
        "2026-11: 1 hakediş; brüt 100.000,00 TL, kesinti 16.448,00 TL, ödenecek 103.552,00 TL."
    ]
    assert draft.title.startswith(f"{env['project'].code} — ") and "01.11.2026" in draft.title
    assert draft.summary is None

    outputs: list[Any] = [{"period": ["2026-11-01", "2026-11-30"]}]
    for _, tool, make, _ in report.SECTIONS:
        args = make(str(pid), "2026-11-01", "2026-11-30")
        outputs.append((await service.run_tool(session, ctx, tool, args, settings=Settings())).data)
    text = "\n".join([draft.title, *(line for s in draft.sections for line in s.lines)])
    assert chat.unverified(text, outputs) == []

    english = await report.draft_report(session, ctx, pid, *NOV, locale="en")
    assert "payable 103,552.00 TRY" in english.sections[0].lines[0]
    audit = await session.scalar(select(AuditLog).where(AuditLog.entity == "assistant.report"))
    assert audit is not None and audit.changes["sections"][0] == "claims"


async def test_summary_is_checked_and_counted(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = await _user(session, env, "yonetici@example.com", "admin")
    pid = env["project"].id
    with pytest.raises(chat.AssistantOff):
        await report.draft_report(session, ctx, pid, *NOV, provider=FakeProvider(), summary=True)
    await _set(session, env, enabled="1")
    fake = FakeProvider()
    draft = await report.draft_report(session, ctx, pid, *NOV, provider=fake, summary=True)
    assert draft.summary == "Özet: 100.000,00 / 16.448,00." and draft.unverified == []
    sent = fake.calls[0][1][0]
    assert "Firma-" not in str(sent) and fake.calls[0][2] == []  # no tools, text only
    used = await chat.usage(session, ctx, await service.load_settings(session, env["org"].id))
    assert used.user_questions == 1


async def test_report_endpoint(
    fake_api: AsyncClient,  # noqa: F811
    session: AsyncSession,
    env: dict[str, Any],
) -> None:
    await _user(session, env, "finans@example.com", "finance")
    await login(fake_api, "finans@example.com")
    body = {"project_id": str(env["project"].id), "period_from": "2026-11-01",
            "period_to": "2026-11-30"}  # fmt: skip
    out = await fake_api.post("/api/v1/assistant/report", json=body)
    assert out.status_code == 200, out.text
    keys = [s["key"] for s in out.json()["sections"]]
    assert keys[:2] == ["claims", "cash"] and out.json()["summary"] is None
    bad = await fake_api.post("/api/v1/assistant/report", json={**body, "period_to": "2026-10-01"})
    assert (bad.status_code, bad.json()["detail"]["code"]) == (422, "invalid_period")
    off = await fake_api.post("/api/v1/assistant/report", json={**body, "summary": True})
    assert off.json()["detail"]["code"] == "assistant_off"

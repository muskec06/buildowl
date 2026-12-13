"""Assistant tool layer over contract tools: permissions, truncation, company-name masking."""

from __future__ import annotations

import json
import uuid
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.models import Project
from buildowl.modules.assistant import service
from buildowl.modules.assistant.service import Settings

pytestmark = pytest.mark.db


def _ctx(env: dict[str, Any], *extra: str, project: uuid.UUID | None = None) -> ServiceContext:
    perms = frozenset({"assistant.use", "contract.read", "core.amounts.read", *extra})
    org = env["org"].id
    if project is not None:
        return ServiceContext(org, uuid.uuid4(), project_permissions={project: perms})
    return ServiceContext(org, uuid.uuid4(), org_permissions=perms)


async def test_summary_by_party_is_masked_and_args_unmasked(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    ctx = _ctx(env)
    names = [t["name"] for t in await service.available_tools(session, ctx)]
    assert "contract.project_summary" in names
    masker = await service.masker_for(session, env["org"].id)
    pid = str(env["project"].id)
    result = await service.run_tool(
        session, ctx, "contract.project_summary", {"project_id": pid, "group_by": "party"},
        settings=Settings(), masker=masker,
    )  # fmt: skip
    text = json.dumps(result.data, ensure_ascii=False)
    assert "Örnek Taşeron 1" not in text
    alias = masker.aliases["Örnek Taşeron 1"]
    assert [g["label"] for g in result.data["groups"]] == [alias]
    assert result.data["totals"]["total_gross"] == "100000.00"  # amounts untouched
    assert masker.unmask(f"{alias} için kalan borç") == "Örnek Taşeron 1 için kalan borç"

    cut = await service.run_tool(
        session, ctx, "contract.project_summary", {"project_id": pid, "group_by": "contract"},
        settings=Settings(max_rows=0),
    )  # fmt: skip
    assert cut.data["groups"] == [] and cut.truncated == ["groups: 0/1"]


async def test_project_scope_and_amount_mask_follow_the_user(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    other = Project(org_id=env["org"].id, code="P2", name="Örnek Proje 2")
    session.add(other)
    await session.flush()
    scoped = _ctx(env, project=other.id)
    with pytest.raises(PermissionDenied):
        await service.run_tool(
            session, scoped, "contract.project_summary",
            {"project_id": str(env["project"].id)}, settings=Settings(),
        )  # fmt: skip
    no_amounts = ServiceContext(
        env["org"].id, uuid.uuid4(), org_permissions=frozenset({"assistant.use", "contract.read"})
    )
    result = await service.run_tool(
        session, no_amounts, "contract.project_summary",
        {"project_id": str(env["project"].id)}, settings=Settings(),
    )  # fmt: skip
    assert result.data["totals"]["total_gross"] is None

"""Shared approval scenario: roles pm/gm, users, rules (pm always; gm above LIMIT)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import approvals
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Party, Role, RolePermission
from buildowl.core.modules import load_modules
from buildowl.core.permissions import load_context
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate

LIMIT = Decimal("100000.00")
APPROVE = ("contract.read", "contract.claim.approve", "contract.approve")


@pytest.fixture
async def actors(session: AsyncSession) -> dict[str, Any]:
    load_modules()
    result = await seed(session)
    org, project = result.org, result.project
    for code in ("pm", "gm"):
        role = Role(org_id=org.id, code=code, name=code.upper())
        session.add(role)
        await session.flush()
        session.add_all(RolePermission(role_id=role.id, permission=p) for p in APPROVE)
    party = Party(org_id=org.id, name="Taşeron")
    session.add(party)
    await session.flush()

    async def user(
        name: str, org_roles: tuple[str, ...] = (), project_roles: tuple[str, ...] = ()
    ) -> ServiceContext:
        u = await create_user(
            session, org.id, email=f"{name}@example.com", display_name=name,
            password="uzun-ve-guclu-parola", org_roles=org_roles,
            project_roles=tuple((project.id, r) for r in project_roles),
        )  # fmt: skip
        return await load_context(session, u)

    ctxs = {
        "editor": await user("editor", ("editor",), ("pm",)),  # prepares; also holds pm
        "pm": await user("pm", project_roles=("pm",)),
        "gm": await user("gm", ("gm",)),
        "both": await user("both", ("gm",), ("pm",)),
        "admin": await user("admin", ("admin",)),
    }
    await approvals.set_rules(
        session, ctxs["admin"], "contract.claim",
        [approvals.RuleSpec(1, "pm"), approvals.RuleSpec(2, "gm", min_amount=LIMIT)],
    )  # fmt: skip
    contract = await service.create_contract(
        session, ctxs["editor"],
        ContractCreate(project_id=project.id, number="1", party_id=party.id,
                       amount=Decimal("5000000.00")),
    )  # fmt: skip
    return {"project": project, "contract": contract, **ctxs}


async def submitted(session: AsyncSession, actors: dict[str, Any], gross: str) -> Document:
    data = ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal(gross))
    claim = await service.record_claim(session, actors["editor"], actors["contract"].id, data)
    return await service.submit_claim(session, actors["editor"], claim.id)

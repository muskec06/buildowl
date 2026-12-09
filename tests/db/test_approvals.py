from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import approvals
from buildowl.core import documents as docs
from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.events import Event, bus
from buildowl.core.models import ApprovalStep, AuditLog, Document, Party, Role, RolePermission
from buildowl.core.modules import load_modules
from buildowl.core.permissions import load_context
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate

pytestmark = pytest.mark.db
LIMIT = Decimal("100000.00")
APPROVE = ("contract.read", "contract.claim.approve", "contract.approve")


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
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


async def _submitted(session: AsyncSession, env: dict[str, Any], gross: str) -> Document:
    data = ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal(gross))
    claim = await service.record_claim(session, env["editor"], env["contract"].id, data)
    return await service.submit_claim(session, env["editor"], claim.id)


async def test_limit_boundary_selects_steps(session: AsyncSession, env: dict[str, Any]) -> None:
    at_limit = await _submitted(session, env, "100000.00")
    above = await _submitted(session, env, "100000.01")
    assert at_limit.amount == LIMIT
    assert [s.sequence for s in await approvals.steps(session, at_limit)] == [1]
    assert [s.sequence for s in await approvals.steps(session, above)] == [1, 2]
    await docs.approve(session, env["pm"], at_limit)
    assert at_limit.status == "approved"


async def test_multi_step_and_segregation(session: AsyncSession, env: dict[str, Any]) -> None:
    seen: list[str] = []

    async def handler(event: Event, _s: Any) -> None:
        seen.append(event.name)

    bus.subscribe("contract.claim.approved", handler)
    try:
        doc = await _submitted(session, env, "250000.00")
        with pytest.raises(approvals.SegregationOfDuties):
            await docs.approve(session, env["editor"], doc)  # preparer holds pm, still refused
        with pytest.raises(approvals.NotEligible):
            await docs.approve(session, env["gm"], doc)  # step 1 needs pm
        assert [d.id for d, _ in await approvals.pending_for_user(session, env["gm"])] == []
        assert [d.id for d, _ in await approvals.pending_for_user(session, env["both"])] == [doc.id]
        assert await approvals.pending_for_user(session, env["editor"]) == []

        await docs.approve(session, env["both"], doc, note="metraj uygun")
        assert doc.status == "pending" and seen == []
        with pytest.raises(approvals.SegregationOfDuties):
            await docs.approve(session, env["both"], doc)  # one user, one step
        assert await approvals.pending_for_user(session, env["both"]) == []
        assert [d.id for d, _ in await approvals.pending_for_user(session, env["gm"])] == [doc.id]

        await docs.approve(session, env["gm"], doc)
        assert (doc.status, doc.approved_by) == ("approved", env["gm"].user_id)
        assert seen == ["contract.claim.approved"]
        assert await approvals.participants(session, doc) == {
            env["editor"].user_id,
            env["both"].user_id,
            env["gm"].user_id,
        }
    finally:
        bus._handlers["contract.claim.approved"].remove((None, handler))  # pyright: ignore[reportPrivateUsage]

    audited = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity == "core_approval_step")
    )
    assert "update" in set(audited)


async def test_reject_and_resubmit(session: AsyncSession, env: dict[str, Any]) -> None:
    doc = await _submitted(session, env, "150000.00")
    await docs.approve(session, env["pm"], doc)
    with pytest.raises(docs.InvalidTransition):
        await docs.return_to_draft(session, env["gm"], doc, " ")
    await docs.return_to_draft(session, env["gm"], doc, "ek eksik")
    assert (doc.status, doc.status_note) == ("draft", "ek eksik")
    assert [s.status for s in await approvals.steps(session, doc, 1)] == ["approved", "rejected"]

    doc = await service.submit_claim(session, env["editor"], doc.entity_id)
    assert doc.approval_round == 2
    assert [s.status for s in await approvals.steps(session, doc)] == ["pending", "pending"]
    await docs.approve(session, env["pm"], doc)  # the round-1 approver may approve again
    await docs.cancel(session, env["editor"], doc, "mükerrer")
    assert [s.status for s in await approvals.steps(session, doc)] == ["approved", "cancelled"]


async def test_rules_management_and_amount(session: AsyncSession, env: dict[str, Any]) -> None:
    with pytest.raises(PermissionDenied):
        await approvals.set_rules(session, env["pm"], "contract.claim", [])
    with pytest.raises(ValueError, match="unknown roles"):
        await approvals.set_rules(session, env["admin"], "contract.claim",
                                  [approvals.RuleSpec(1, "yok")])  # fmt: skip
    with pytest.raises(ValueError, match="unknown document type"):
        await approvals.set_rules(session, env["admin"], "x.y", [])

    data = ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal("10.00"))
    claim = await service.record_claim(session, env["editor"], env["contract"].id, data)
    doc = await docs.get_document(session, env["editor"], "contract.claim", claim.id)
    with pytest.raises(approvals.AmountRequired):
        await docs.submit(session, env["editor"], doc)  # limited rules need the amount

    # No rules for contracts: one step, any approve-permission holder except the preparer
    contract_doc = await service.submit_contract(session, env["editor"], env["contract"].id)
    steps = await approvals.steps(session, contract_doc)
    assert [s.role_ids for s in steps] == [[]]
    await docs.approve(session, env["gm"], contract_doc)
    assert contract_doc.status == "approved"


async def test_import_approved(session: AsyncSession, env: dict[str, Any]) -> None:
    data = ClaimCreate(period_end=date(2025, 1, 31), gross=Decimal("500000.00"))
    claim = await service.record_claim(session, env["editor"], env["contract"].id, data)
    doc = await docs.get_document(session, env["editor"], "contract.claim", claim.id)
    editor = env["editor"]
    writer = ServiceContext(editor.org_id, editor.user_id, editor.org_permissions)  # no pm role
    with pytest.raises(PermissionDenied):
        await docs.import_approved(session, writer, doc, "imported from Excel")
    await docs.import_approved(session, env["gm"], doc, "imported from Excel")
    assert doc.status == "approved" and doc.number and doc.status_note == "imported from Excel"
    assert (
        await session.scalar(select(ApprovalStep.id).where(ApprovalStep.document_id == doc.id))
        is None
    )
    with pytest.raises(docs.InvalidTransition):
        await docs.import_approved(session, env["gm"], doc, "again")

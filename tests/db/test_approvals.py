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
from buildowl.core.models import ApprovalStep, AuditLog
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimCreate
from tests.db.approval_fixtures import LIMIT, submitted

pytestmark = pytest.mark.db


async def test_limit_boundary_selects_steps(session: AsyncSession, actors: dict[str, Any]) -> None:
    at_limit = await submitted(session, actors, "100000.00")
    above = await submitted(session, actors, "100000.01")
    assert at_limit.amount == LIMIT
    assert [s.sequence for s in await approvals.steps(session, at_limit)] == [1]
    assert [s.sequence for s in await approvals.steps(session, above)] == [1, 2]
    await docs.approve(session, actors["pm"], at_limit)
    assert at_limit.status == "approved"


async def test_multi_step_and_segregation(session: AsyncSession, actors: dict[str, Any]) -> None:
    seen: list[str] = []

    async def handler(event: Event, _s: Any) -> None:
        seen.append(event.name)

    bus.subscribe("contract.claim.approved", handler)
    try:
        doc = await submitted(session, actors, "250000.00")
        with pytest.raises(approvals.SegregationOfDuties):
            await docs.approve(session, actors["editor"], doc)  # preparer holds pm, still refused
        with pytest.raises(approvals.NotEligible):
            await docs.approve(session, actors["gm"], doc)  # step 1 needs pm
        assert [d.id for d, *_ in await approvals.pending_for_user(session, actors["gm"])] == []
        assert [d.id for d, *_ in await approvals.pending_for_user(session, actors["both"])] == [
            doc.id
        ]
        assert await approvals.pending_for_user(session, actors["editor"]) == []

        await docs.approve(session, actors["both"], doc, note="metraj uygun")
        assert doc.status == "pending" and seen == []
        with pytest.raises(approvals.SegregationOfDuties):
            await docs.approve(session, actors["both"], doc)  # one user, one step
        assert await approvals.pending_for_user(session, actors["both"]) == []
        assert [d.id for d, *_ in await approvals.pending_for_user(session, actors["gm"])] == [
            doc.id
        ]

        await docs.approve(session, actors["gm"], doc)
        assert (doc.status, doc.approved_by) == ("approved", actors["gm"].user_id)
        assert seen == ["contract.claim.approved"]
        assert await approvals.participants(session, doc) == {
            actors["editor"].user_id,
            actors["both"].user_id,
            actors["gm"].user_id,
        }
    finally:
        bus._handlers["contract.claim.approved"].remove((None, handler))  # pyright: ignore[reportPrivateUsage]

    audited = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity == "core_approval_step")
    )
    assert "update" in set(audited)


async def test_reject_and_resubmit(session: AsyncSession, actors: dict[str, Any]) -> None:
    doc = await submitted(session, actors, "150000.00")
    await docs.approve(session, actors["pm"], doc)
    with pytest.raises(docs.InvalidTransition):
        await docs.return_to_draft(session, actors["gm"], doc, " ")
    await docs.return_to_draft(session, actors["gm"], doc, "ek eksik")
    assert (doc.status, doc.status_note) == ("draft", "ek eksik")
    assert [s.status for s in await approvals.steps(session, doc, 1)] == ["approved", "rejected"]

    doc = await service.submit_claim(session, actors["editor"], doc.entity_id)
    assert doc.approval_round == 2
    assert [s.status for s in await approvals.steps(session, doc)] == ["pending", "pending"]
    await docs.approve(session, actors["pm"], doc)  # the round-1 approver may approve again
    await docs.cancel(session, actors["editor"], doc, "mükerrer")
    assert [s.status for s in await approvals.steps(session, doc)] == ["approved", "cancelled"]


async def test_rules_management_and_amount(session: AsyncSession, actors: dict[str, Any]) -> None:
    with pytest.raises(PermissionDenied):
        await approvals.set_rules(session, actors["pm"], "contract.claim", [])
    with pytest.raises(ValueError, match="unknown roles"):
        await approvals.set_rules(session, actors["admin"], "contract.claim",
                                  [approvals.RuleSpec(1, "yok")])  # fmt: skip
    with pytest.raises(ValueError, match="unknown document type"):
        await approvals.set_rules(session, actors["admin"], "x.y", [])

    data = ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal("10.00"))
    claim = await service.record_claim(session, actors["editor"], actors["contract"].id, data)
    doc = await docs.get_document(session, actors["editor"], "contract.claim", claim.id)
    with pytest.raises(approvals.AmountRequired):
        await docs.submit(session, actors["editor"], doc)  # limited rules need the amount

    # No rules for contracts: one step, any approve-permission holder except the preparer
    contract_doc = await service.submit_contract(session, actors["editor"], actors["contract"].id)
    steps = await approvals.steps(session, contract_doc)
    assert [s.role_ids for s in steps] == [[]]
    await docs.approve(session, actors["gm"], contract_doc)
    assert contract_doc.status == "approved"


async def test_import_approved(session: AsyncSession, actors: dict[str, Any]) -> None:
    data = ClaimCreate(period_end=date(2025, 1, 31), gross=Decimal("500000.00"))
    claim = await service.record_claim(session, actors["editor"], actors["contract"].id, data)
    doc = await docs.get_document(session, actors["editor"], "contract.claim", claim.id)
    editor = actors["editor"]
    writer = ServiceContext(editor.org_id, editor.user_id, editor.org_permissions)  # no pm role
    with pytest.raises(PermissionDenied):
        await docs.import_approved(session, writer, doc, "imported from Excel")
    await docs.import_approved(session, actors["gm"], doc, "imported from Excel")
    assert doc.status == "approved" and doc.number and doc.status_note == "imported from Excel"
    assert (
        await session.scalar(select(ApprovalStep.id).where(ApprovalStep.document_id == doc.id))
        is None
    )
    with pytest.raises(docs.InvalidTransition):
        await docs.import_approved(session, actors["gm"], doc, "again")


async def test_allowed_actions_follow_status_role_and_segregation(
    session: AsyncSession, actors: dict[str, Any]
) -> None:
    doc = await submitted(session, actors, "100000.01")  # pm then gm
    editor, pm, gm = actors["editor"], actors["pm"], actors["gm"]
    assert "approve" not in await docs.allowed_actions(session, editor, doc)  # preparer
    assert {"approve", "return"} <= set(await docs.allowed_actions(session, pm, doc))
    assert "approve" not in await docs.allowed_actions(session, gm, doc)  # not gm's step yet

    await docs.approve(session, pm, doc)
    assert "approve" not in await docs.allowed_actions(session, pm, doc)  # earlier approver
    assert "approve" in await docs.allowed_actions(session, gm, doc)

    await docs.approve(session, gm, doc)
    assert doc.status == "approved"
    gm_actions = await docs.allowed_actions(session, gm, doc)
    assert "edit" not in gm_actions and "submit" not in gm_actions
    assert gm_actions[-1] == "comment"

"""Approval deputies (core/delegations.py): what they may decide and what is kept of it."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import approvals, delegations
from buildowl.core import documents as docs
from buildowl.core import notifications as notes
from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.models import AuditLog, User
from buildowl.core.orgtime import local_today
from buildowl.core.permissions import load_context
from buildowl.core.users import create_user
from tests.db.approval_fixtures import submitted
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/approvals/delegations"


@pytest.fixture
async def viewer(session: AsyncSession, actors: dict[str, Any]) -> ServiceContext:
    """May read everything, approve nothing."""
    user = await create_user(
        session, actors["pm"].org_id, email="viewer@example.com", display_name="viewer",
        password="uzun-ve-guclu-parola", org_roles=("viewer",),
    )  # fmt: skip
    return await load_context(session, user)


async def _delegate(
    session: AsyncSession, owner: ServiceContext, to: ServiceContext,
    start: int = 0, days: int = 5,
) -> Any:  # fmt: skip
    assert to.user_id
    today = await local_today(session, owner.org_id)
    return await delegations.create(session, owner, delegations.DelegationIn(
        delegate_id=to.user_id, starts_on=today + timedelta(days=start),
        ends_on=today + timedelta(days=start + days),
    ))  # fmt: skip


async def _inbox(session: AsyncSession, ctx: ServiceContext) -> list[tuple[uuid.UUID, Any]]:
    return [(d.id, who) for d, _, who in await approvals.pending_for_user(session, ctx)]


async def test_deputy_decides_for_the_approver(
    session: AsyncSession, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    doc = await submitted(session, actors, "250000.00")  # pm, then gm
    with pytest.raises(PermissionDenied):
        await docs.approve(session, viewer, doc)
    row = await _delegate(session, actors["pm"], viewer)
    page = await notes.list_for_user(session, viewer)
    assert [n.kind for n in page.items] == ["approval.delegated"]
    assert await _inbox(session, viewer) == [(doc.id, actors["pm"].user_id)]
    assert "approve" in await docs.allowed_actions(session, viewer, doc)
    assert viewer.user_id in await approvals.eligible_users(session, doc)

    await docs.approve(session, viewer, doc)
    step = (await approvals.steps(session, doc))[0]
    assert (step.decided_by, step.on_behalf_of) == (viewer.user_id, actors["pm"].user_id)
    # Both have taken part: neither decides the next step.
    assert {viewer.user_id, actors["pm"].user_id} <= await approvals.participants(session, doc)
    await delegations.end(session, actors["pm"], row.id)
    await _delegate(session, actors["gm"], viewer)
    with pytest.raises(approvals.SegregationOfDuties):
        await docs.approve(session, viewer, doc)
    assert await _inbox(session, viewer) == []
    assert viewer.user_id not in await approvals.eligible_users(session, doc)


async def test_the_absent_approver_took_part(
    session: AsyncSession, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    """`both` holds pm and gm: their deputy's step 1 counts as their own."""
    await _delegate(session, actors["both"], viewer)
    doc = await submitted(session, actors, "250000.00")
    await docs.approve(session, viewer, doc)
    with pytest.raises(approvals.SegregationOfDuties):
        await docs.approve(session, actors["both"], doc)
    await docs.approve(session, actors["gm"], doc)
    assert doc.status == "approved"


async def test_preparer_stays_out_on_either_side(
    session: AsyncSession, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    doc = await submitted(session, actors, "50.00")
    await _delegate(session, actors["pm"], actors["editor"])  # the preparer as deputy
    with pytest.raises(approvals.SegregationOfDuties):
        await docs.approve(session, actors["editor"], doc)
    await _delegate(session, actors["editor"], viewer)  # the preparer's own right
    with pytest.raises(approvals.SegregationOfDuties):
        await docs.approve(session, viewer, doc)
    assert await _inbox(session, viewer) == []


async def test_only_what_the_approver_may_and_no_chain(
    session: AsyncSession, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    doc = await submitted(session, actors, "50.00")  # needs pm
    row = await _delegate(session, actors["gm"], viewer)
    with pytest.raises(approvals.NotEligible):
        await docs.approve(session, viewer, doc)
    await delegations.end(session, actors["gm"], row.id)
    # pm -> gm -> viewer: the viewer gets gm's own rights only.
    await _delegate(session, actors["pm"], actors["gm"])
    await _delegate(session, actors["gm"], viewer)
    with pytest.raises(approvals.NotEligible):
        await docs.approve(session, viewer, doc)
    await docs.return_to_draft(session, actors["gm"], doc, "eksik")
    step = (await approvals.steps(session, doc))[0]
    assert (step.status, step.on_behalf_of) == ("rejected", actors["pm"].user_id)


async def test_period_and_closed_account(
    session: AsyncSession, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    doc = await submitted(session, actors, "50.00")
    later = await _delegate(session, actors["pm"], viewer, start=1)
    assert await _inbox(session, viewer) == []
    with pytest.raises(delegations.DelegationOverlap):
        await _delegate(session, actors["pm"], actors["gm"], start=3)
    await delegations.end(session, actors["pm"], later.id)
    await _delegate(session, actors["pm"], viewer)
    assert await _inbox(session, viewer) == [(doc.id, actors["pm"].user_id)]
    owner = await session.get_one(User, actors["pm"].user_id)
    owner.is_active = False
    await session.flush()
    assert await _inbox(session, viewer) == []


async def test_rules_of_creating(
    session: AsyncSession, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    today = await local_today(session, viewer.org_id)

    async def make(ctx: ServiceContext, to: Any, start: date, end: date, owner: Any = None) -> None:
        await delegations.create(session, ctx, delegations.DelegationIn(
            user_id=owner, delegate_id=to, starts_on=start, ends_on=end))  # fmt: skip

    pm, gm = actors["pm"], actors["gm"]
    with pytest.raises(delegations.DelegationPerson):
        await make(pm, pm.user_id, today, today)
    for start, end in ((today, today - timedelta(days=1)), (today, today + timedelta(days=400)),
                       (today - timedelta(days=9), today - timedelta(days=1))):  # fmt: skip
        with pytest.raises(delegations.DelegationDates):
            await make(pm, gm.user_id, start, end)
    with pytest.raises(delegations.NothingToDelegate):
        await make(viewer, gm.user_id, today, today)
    with pytest.raises(PermissionDenied):
        await make(gm, viewer.user_id, today, today, owner=pm.user_id)
    await make(actors["admin"], viewer.user_id, today, today, owner=pm.user_id)
    row = (await delegations.listing(session, pm))[0][0]
    with pytest.raises(PermissionDenied):
        await delegations.end(session, viewer, row.id)  # the deputy cannot end it


async def test_api(
    session: AsyncSession, api: AsyncClient, actors: dict[str, Any], viewer: ServiceContext
) -> None:
    doc = await submitted(session, actors, "50.00")
    today = await local_today(session, viewer.org_id)
    await login(api, "pm@example.com")
    people = (await api.get("/api/v1/approvals/people")).json()
    assert {"id": str(viewer.user_id), "name": "viewer"} in people
    body = {"delegate_id": str(viewer.user_id), "starts_on": str(today), "ends_on": str(today)}
    assert (await api.post(URL, json=body)).status_code == 201
    again = await api.post(URL, json=body)
    assert (again.status_code, again.json()["detail"]["code"]) == (409, "delegation_overlap")
    assert (await api.get(URL, params={"everyone": True})).status_code == 403
    [mine] = (await api.get(URL)).json()
    assert (mine["delegate_name"], mine["state"], mine["can_end"]) == ("viewer", "active", True)

    await login(api, "viewer@example.com")
    [item] = (await api.get("/api/v1/approvals/pending")).json()
    assert item["acting_for"] == "pm"
    got = (await api.get(f"/api/v1/documents/{doc.id}")).json()
    assert got["acting_for"] == "pm" and "approve" in got["actions"]
    assert "cancel" not in got["actions"]  # nothing but the approval is delegated
    done = (await api.post(f"/api/v1/documents/{doc.id}/approve", json={})).json()
    assert done["status"] == "approved"
    assert done["steps"][0]["on_behalf_of_name"] == "pm" and done["acting_for"] is None
    history = (await api.get(f"/api/v1/documents/{doc.id}/history")).json()
    [approved] = [h for h in history if h["event"] == "approved"]
    assert (approved["user_name"], approved["on_behalf_of"]) == ("viewer", "pm")
    assert all(h["on_behalf_of"] is None for h in history if h["event"] != "approved")
    paper = (await api.get(f"/api/v1/documents/{doc.id}/printout")).json()
    assert paper["steps"][0]["on_behalf_of"] == "pm"
    [seen] = (await api.get(URL)).json()
    assert seen["can_end"] is False

    await login(api, "admin@example.com")
    [row] = (await api.get(URL, params={"everyone": True})).json()
    assert (await api.post(f"{URL}/{row['id']}/end")).status_code == 204
    [row] = (await api.get(URL, params={"everyone": True})).json()
    assert row["state"] == "over" and row["can_end"] is False
    audit = await session.scalars(
        AuditLog.__table__.select().where(AuditLog.entity == "core_approval_delegation")
    )
    assert len(audit.all()) == 2

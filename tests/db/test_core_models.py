from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.claim import DEFAULT_STAMP_RATE
from buildowl.core.audit import acting_as
from buildowl.core.models import (
    AuditLog,
    CostCode,
    Location,
    Parameter,
    Party,
    Role,
    User,
    WorkItem,
)
from buildowl.core.permissions import CORE_PERMISSIONS
from buildowl.core.seed import ROLE_NAMES, UNITS, seed

pytestmark = pytest.mark.db


async def test_seed_is_idempotent(session: AsyncSession) -> None:
    from buildowl.core.registry import Registry

    first = await seed(session, reg=Registry())  # no modules: core rows only
    second = await seed(session, reg=Registry())
    core_grants = sum(len(p.roles) for p in CORE_PERMISSIONS)
    assert first.created == 1 + 1 + len(ROLE_NAMES) + len(UNITS) + 5 + core_grants
    assert second.created == 0
    stamp = await session.scalar(
        select(Parameter.value).where(
            Parameter.org_id == first.org.id, Parameter.key == "rate.stamp"
        )
    )
    assert Decimal(stamp or "") == DEFAULT_STAMP_RATE
    roles = await session.scalar(select(func.count()).where(Role.org_id == first.org.id))
    assert roles == len(ROLE_NAMES)


async def test_every_write_is_audited(session: AsyncSession) -> None:
    org = (await seed(session)).org
    user = User(org_id=org.id, email="a@example.com", display_name="A")
    session.add(user)
    await session.flush()
    with acting_as(user.id):
        party = Party(org_id=org.id, name="Firma A", roles=["subcontractor"])
        session.add(party)
        await session.flush()
        party.name = "Firma B"
        await session.flush()
        await session.delete(party)
        await session.flush()
    rows = (
        await session.scalars(
            select(AuditLog).where(AuditLog.entity == "core_party").order_by(AuditLog.id)
        )
    ).all()
    assert [r.action for r in rows] == ["insert", "update", "delete"]
    assert all(r.user_id == user.id and r.org_id == org.id for r in rows)
    assert rows[1].changes == {"name": ["Firma A", "Firma B"]}
    assert rows[0].changes["roles"] == ["subcontractor"]


async def test_audit_log_is_append_only(session: AsyncSession) -> None:
    await seed(session)
    with pytest.raises(DBAPIError, match="append-only"):
        async with session.begin_nested():
            await session.execute(update(AuditLog).values(action="x"))
    with pytest.raises(DBAPIError, match="append-only"):
        async with session.begin_nested():
            await session.execute(text("DELETE FROM core_audit_log"))


async def test_org_id_is_required(session: AsyncSession) -> None:
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(Party(name="x"))
            await session.flush()


async def test_email_unique_case_insensitive(session: AsyncSession) -> None:
    org = (await seed(session)).org
    session.add(User(org_id=org.id, email="X@Example.com", display_name="x"))
    await session.flush()
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(User(org_id=org.id, email="x@example.COM", display_name="y"))
            await session.flush()


async def test_trees_and_work_item(session: AsyncSession) -> None:
    result = await seed(session)
    org, project = result.org, result.project
    unit = await session.scalar(
        select(CostCode).where(CostCode.org_id == org.id, CostCode.code == "INS")
    )
    assert unit is not None
    child = CostCode(org_id=org.id, parent_id=unit.id, code="INS.01", name="Kaba inşaat")
    block = Location(org_id=org.id, project_id=project.id, code="A", name="A Blok", kind="block")
    session.add_all([child, block])
    await session.flush()
    floor = Location(
        org_id=org.id, project_id=project.id, parent_id=block.id, code="A-1", name="1. Kat"
    )
    session.add(floor)
    await session.flush()
    item = WorkItem(
        org_id=org.id,
        project_id=project.id,
        code="WI-1",
        name="Beton",
        unit="m3",
        quantity=Decimal("120.500"),
        weight=Decimal("0.125"),
        cost_code_id=child.id,
        location_id=floor.id,
    )
    session.add(item)
    await session.flush()
    await session.refresh(item)
    assert item.quantity == Decimal("120.500")
    assert item.created_at.tzinfo is not None
    assert item.updated_at.utcoffset() is not None


async def test_module_switch_and_seed_grants(session: AsyncSession) -> None:
    from buildowl.core.models import OrgModule, RolePermission
    from buildowl.core.modules import enabled_modules, set_module_enabled
    from buildowl.core.registry import Manifest, ManifestError, Permission, Registry

    reg = Registry()
    reg.register(
        Manifest("demo", "1", "demo", permissions=(Permission("demo.read", roles=("viewer",)),))
    )
    org = (await seed(session, reg=reg)).org
    assert await enabled_modules(session, org.id, reg) == {"demo"}
    viewer = await session.scalar(select(Role).where(Role.org_id == org.id, Role.code == "viewer"))
    assert viewer is not None
    perms = set(
        await session.scalars(
            select(RolePermission.permission).where(RolePermission.role_id == viewer.id)
        )
    )
    assert perms == {"demo.read", "core.amounts.read", "core.files.read", "core.parties.read"}
    await set_module_enabled(session, org.id, "demo", False, reg)
    assert await enabled_modules(session, org.id, reg) == set()
    assert (await session.get(OrgModule, (org.id, "demo"))) is not None
    with pytest.raises(ManifestError):
        await set_module_enabled(session, org.id, "nope", True, reg)
    assert (await seed(session, reg=reg)).created == 0

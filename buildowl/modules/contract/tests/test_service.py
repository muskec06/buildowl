from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    ClaimOverrides,
    ContractTerms,
    DurationStatus,
    Payment,
    PaymentKind,
    WarningCode,
    calculate_claim,
    summarize_contract,
)
from buildowl.core.context import NotFound, PermissionDenied, ServiceContext
from buildowl.core.events import Event, bus
from buildowl.core.models import AuditLog, CostCode, Org, Parameter, Party, Project
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.modules.contract import service
from buildowl.modules.contract.events import CLAIM_RECORDED
from buildowl.modules.contract.models import Claim
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate

pytestmark = pytest.mark.db
D = Decimal
TODAY = date(2026, 12, 8)
ALL = frozenset({"contract.read", "contract.write", "contract.claim.write", "core.amounts.read"})


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
    load_modules()
    result = await seed(session)
    org, project = result.org, result.project
    party = Party(org_id=org.id, name="Taşeron A", roles=["subcontractor"])
    session.add(party)
    await session.flush()
    unit = await session.scalar(
        select(CostCode).where(CostCode.org_id == org.id, CostCode.code == "INS")
    )
    ctx = ServiceContext(org_id=org.id, user_id=uuid.uuid4(), org_permissions=ALL)
    return {"org": org, "project": project, "party": party, "unit": unit, "ctx": ctx}


def _contract(env: dict[str, Any], **kw: Any) -> ContractCreate:
    data: dict[str, Any] = {
        "project_id": env["project"].id,
        "number": "1",
        "party_id": env["party"].id,
        "unit_id": env["unit"].id,
        "end_date": date(2027, 6, 30),
        "amount": "1000000.00",
        "advance": "100000.00",
        "barter_amount": "50000.00",
    }
    return ContractCreate.model_validate(data | kw)


CLAIMS = [
    {
        "period_end": "2026-10-31",
        "claim_no": "Devir",
        "gross": "250000.55",
        "retention_manual": "12000.00",
        "barter": "20000.00",
    },
    {"period_end": "2026-11-30", "claim_no": "2", "gross": "123456.78", "other": "150.00"},
    {"period_end": "2026-12-31", "claim_no": "3", "gross": "99999.99", "vat_manual": "19000.00"},
]


async def test_summary_matches_calc(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = env["ctx"]
    contract = await service.create_contract(session, ctx, _contract(env))
    rates = await service.claim_rates(session, contract)
    assert rates.advance == D("0.1") and rates.stamp == D("0.00948")
    expected = []
    for raw in CLAIMS:
        data = ClaimCreate.model_validate(raw)
        claim = await service.record_claim(session, ctx, contract.id, data)
        calc = calculate_claim(
            data.gross,
            rates,
            barter=data.barter,
            other=data.other,
            overrides=ClaimOverrides(retention=data.retention_manual, vat=data.vat_manual),
        )
        await session.refresh(claim)
        assert (claim.retention, claim.vat, claim.payable) == (
            calc.retention,
            calc.vat,
            calc.payable,
        )
        expected.append(calc)
    assert expected[0].retention == D("12000.00")  # manual value wins

    payments = [Payment(PaymentKind.ADVANCE, D("100000.00")), Payment(PaymentKind.CLAIM, D("1"))]
    out = await service.contract_summary(session, ctx, contract.id, TODAY, payments)
    terms = ContractTerms(
        amount=D("1000000.00"),
        advance=D("100000.00"),
        barter_amount=D("50000.00"),
        end_date=date(2027, 6, 30),
    )
    calc_summary = summarize_contract(terms, expected, payments, TODAY)
    for field in calc_summary.__dataclass_fields__:
        assert getattr(out, field) == getattr(calc_summary, field), field
    assert out.duration_status is DurationStatus.ONGOING
    assert out.warnings == []
    assert out.remaining_barter == D("30000.00")


async def test_rate_precedence(session: AsyncSession, env: dict[str, Any]) -> None:
    org, project, ctx = env["org"], env["project"], env["ctx"]
    session.add(Parameter(org_id=org.id, project_id=project.id, key="rate.retention", value="0.07"))
    await session.flush()
    plain = await service.create_contract(session, ctx, _contract(env, number="A"))
    own = await service.create_contract(
        session, ctx, _contract(env, number="B", retention_rate="0.03", vat_rate="0.10")
    )
    assert (await service.claim_rates(session, plain)).retention == D("0.07")  # project param
    assert (await service.claim_rates(session, plain)).vat == D("0.20")  # org param
    own_rates = await service.claim_rates(session, own)
    assert (own_rates.retention, own_rates.vat) == (D("0.03"), D("0.10"))  # contract override


async def test_warnings_reported(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = env["ctx"]
    contract = await service.create_contract(session, ctx, _contract(env, amount="100.00"))
    await service.record_claim(
        session, ctx, contract.id, ClaimCreate(period_end=TODAY, gross=D("200.00"))
    )
    out = await service.contract_summary(session, ctx, contract.id, TODAY)
    assert WarningCode.CLAIMS_EXCEED_CONTRACT in out.warnings


async def test_permissions_and_scope(session: AsyncSession, env: dict[str, Any]) -> None:
    org, project = env["org"], env["project"]
    reader = ServiceContext(org_id=org.id, org_permissions=frozenset({"contract.read"}))
    with pytest.raises(PermissionDenied):
        await service.create_contract(session, reader, _contract(env))

    other = Project(org_id=org.id, code="P002", name="Diğer")
    session.add(other)
    await session.flush()
    scoped = ServiceContext(org_id=org.id, project_permissions={project.id: ALL})
    contract = await service.create_contract(session, scoped, _contract(env))
    with pytest.raises(PermissionDenied):
        await service.create_contract(session, scoped, _contract(env, project_id=other.id))

    stranger_org = Org(slug="other", name="Başka")
    session.add(stranger_org)
    await session.flush()
    stranger = ServiceContext(org_id=stranger_org.id, org_permissions=ALL)
    with pytest.raises(NotFound):
        await service.contract_summary(session, stranger, contract.id, TODAY)
    with pytest.raises(NotFound):
        await service.create_contract(session, stranger, _contract(env, number="X"))


async def test_event_and_audit(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = env["ctx"]
    received: list[Event] = []

    async def handler(event: Event, _session: Any) -> None:
        received.append(event)

    bus.subscribe(CLAIM_RECORDED, handler)
    try:
        contract = await service.create_contract(session, ctx, _contract(env))
        claim = await service.record_claim(
            session, ctx, contract.id, ClaimCreate(period_end=TODAY, gross=D("1000.00"))
        )
    finally:
        bus._handlers[CLAIM_RECORDED].remove((None, handler))  # pyright: ignore[reportPrivateUsage]
    assert [e.payload["claim_id"] for e in received] == [str(claim.id)]
    assert received[0].payload["gross"] == "1000.00"
    audit = (
        await session.scalars(
            select(AuditLog).where(AuditLog.entity.in_(["contract_contract", "contract_claim"]))
        )
    ).all()
    assert {a.entity for a in audit} == {"contract_contract", "contract_claim"}
    assert all(a.user_id == ctx.user_id and a.project_id == contract.project_id for a in audit)
    assert await session.get(Claim, claim.id) is not None


def test_schema_rejects_float_and_bad_values() -> None:
    with pytest.raises(ValidationError):
        ClaimCreate.model_validate({"period_end": "2026-01-31", "gross": 10.5})
    with pytest.raises(ValidationError):
        ClaimCreate.model_validate({"period_end": "2026-01-31", "gross": "10.555"})
    with pytest.raises(ValidationError):
        ClaimCreate.model_validate({"period_end": "2026-01-31", "gross": "-1.00"})

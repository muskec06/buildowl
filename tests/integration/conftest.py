"""Shared setup for finance + contract tests: an approved contract with one approved claim."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate
from buildowl.modules.finance import service
from buildowl.modules.finance.schemas import PaymentCreate

D = Decimal
ALL = frozenset({
    "contract.read", "contract.write", "contract.approve", "contract.claim.write",
    "contract.claim.approve", "core.amounts.read", "finance.read", "finance.payment.write",
    "finance.payment.approve",
})  # fmt: skip


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
    return await build_env(session)


async def build_env(session: AsyncSession) -> dict[str, Any]:
    """Approved contract (advance 100 000) with one approved claim (payable 103 552.00)."""
    load_modules()
    result = await seed(session)
    org, project = result.org, result.project
    party, other = Party(org_id=org.id, name="Örnek Taşeron 1"), Party(org_id=org.id, name="B")
    session.add_all([party, other])
    await session.flush()
    ctx = ServiceContext(org_id=org.id, user_id=uuid.uuid4(), org_permissions=ALL)
    k = await contract.create_contract(
        session, ctx,
        ContractCreate(project_id=project.id, number="1", party_id=party.id,
                       amount=D("1000000.00"), advance=D("100000.00")),
    )  # fmt: skip
    claim = await contract.record_claim(
        session, ctx, k.id, ClaimCreate(period_end=date(2026, 11, 30), gross=D("100000.00"))
    )
    for code, entity in (("contract.contract", k.id), ("contract.claim", claim.id)):
        doc = await documents.get_document(session, ctx, code, entity)
        await documents.import_approved(session, ctx, doc, "test")
    return {"org": org, "project": project, "party": party, "other": other, "ctx": ctx,
            "contract": k, "claim": claim}  # fmt: skip


def payment_input(
    env: dict[str, Any], amount: str, *allocations: tuple[str, Any, str]
) -> PaymentCreate:
    return PaymentCreate.model_validate({
        "project_id": env["project"].id, "party_id": env["party"].id,
        "payment_date": "2026-12-05", "amount": amount, "method": "transfer",
        "allocations": [{"kind": k, "target_id": t, "amount": a} for k, t, a in allocations],
    })  # fmt: skip


async def approve(session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID) -> None:
    doc = await documents.get_document(session, ctx, service.PAYMENT_DOC, payment_id)
    await documents.import_approved(session, ctx, doc, "test")

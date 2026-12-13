"""Fictional data for the assistant evaluation (D-138): one project with contracts, claims,
a payment, a budget, an order with a delivery, an expense and a schedule. Built through the
module services inside the caller's transaction, which the caller rolls back.

Cross-module on purpose, so it lives outside `buildowl/modules` (like the CLI)."""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import CostCode, Parameter, Party
from buildowl.core.modules import load_modules
from buildowl.core.permissions import AMOUNTS_READ, load_context
from buildowl.core.registry import registry
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate
from buildowl.modules.cost import service as cost
from buildowl.modules.cost.schemas import BudgetCreate, ExpenseCreate
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.schemas import PaymentCreate
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import DeliveryCreate, OrderCreate
from buildowl.modules.schedule import service as schedule
from buildowl.modules.schedule.schemas import ActivityIn, PlanIn

D = Decimal
TODAY = date(2026, 12, 13)
ORG_SLUG = "ornek-degerlendirme"


@dataclass(frozen=True, slots=True)
class EvalData:
    ctx: ServiceContext  # the asking user (admin role)
    project_id: uuid.UUID
    refs: dict[str, str]  # names the cases use in tool arguments ("{claim_elk_2}")


async def _approve(session: AsyncSession, ctx: ServiceContext, code: str, eid: uuid.UUID) -> None:
    doc = await documents.get_document(session, ctx, code, eid)
    await documents.import_approved(session, ctx, doc, "assistant-eval")


async def build(session: AsyncSession) -> EvalData:
    """Create the fictional org and its records; every figure is made by the services."""
    load_modules()
    made = await seed(session, org_slug=ORG_SLUG, org_name="Örnek Değerlendirme A.Ş.",
                      project_code="EV1", project_name="Örnek Konut Projesi")  # fmt: skip
    org, project = made.org.id, made.project.id
    perms = {p.name for m in registry.modules.values() for p in m.permissions} | {AMOUNTS_READ}
    ctx = ServiceContext(org_id=org, user_id=None, org_permissions=frozenset(perms))
    units = {
        c.code: c for c in await session.scalars(select(CostCode).where(CostCode.org_id == org))
    }
    ins, mek, elk = units["INS"].id, units["MEK"].id, units["ELK"].id

    names = (
        "Örnek Kaba Yapı Ltd.",
        "Örnek Mekanik A.Ş.",
        "Örnek Elektrik Ltd.",
        "Örnek Demir Tic.",
    )
    parties = [Party(org_id=org, name=n) for n in names]
    session.add_all(parties)
    session.add_all([Parameter(org_id=org, key=f"assistant.{k}", value=v)
                     for k, v in (("enabled", "1"), ("daily_limit_user", "1000"),
                                  ("daily_limit_org", "1000"))])  # fmt: skip
    await session.flush()
    kaba, mekanik, elektrik, demir = (p.id for p in parties)
    refs = {"project": str(project), "today": TODAY.isoformat()}

    contracts = (
        ("K-01", kaba, ins, "2400000.00", "240000.00"),
        ("K-02", mekanik, mek, "900000.00", "0.00"),
        ("K-03", elektrik, elk, "650000.00", "65000.00"),
    )
    made_contracts: dict[str, uuid.UUID] = {}
    for number, party, unit, amount, advance in contracts:
        k = await contract.create_contract(session, ctx, ContractCreate(
            project_id=project, number=number, party_id=party, unit_id=unit,
            amount=D(amount), advance=D(advance), contract_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
        ))  # fmt: skip
        await _approve(session, ctx, contract.CONTRACT_DOC, k.id)
        made_contracts[number] = k.id
        refs[f"contract_{number[-2:]}"] = str(k.id)

    claims = (  # (contract, ref, period end, gross, approved)
        ("K-01", "claim_kaba_1", date(2026, 10, 31), "300000.00", True),
        ("K-01", "claim_kaba_2", date(2026, 11, 30), "450000.00", True),
        ("K-02", "claim_mek_1", date(2026, 11, 30), "120000.00", True),
        ("K-03", "claim_elk_1", date(2026, 10, 31), "80000.00", True),
        ("K-03", "claim_elk_2", date(2026, 11, 30), "95000.00", False),  # waiting approval
    )
    for number, ref, end, gross, approved in claims:
        c = await contract.record_claim(session, ctx, made_contracts[number],
                                        ClaimCreate(period_end=end, gross=D(gross)))  # fmt: skip
        if approved:
            await _approve(session, ctx, contract.CLAIM_DOC, c.id)
        refs[ref] = str(c.id)

    payment = await finance.create_payment(session, ctx, PaymentCreate.model_validate({
        "project_id": project, "party_id": kaba, "payment_date": "2026-11-20",
        "amount": "200000.00", "method": "transfer",
        "allocations": [{"kind": "claim", "target_id": refs["claim_kaba_1"],
                         "amount": "200000.00"}],
    }))  # fmt: skip
    await _approve(session, ctx, finance.PAYMENT_DOC, payment.id)
    for party, ref, advance, day in (
        (kaba, "contract_01", "240000.00", "2026-09-10"),
        (elektrik, "contract_03", "65000.00", "2026-09-15"),
    ):
        paid = await finance.create_payment(session, ctx, PaymentCreate.model_validate({
            "project_id": project, "party_id": party, "payment_date": day, "amount": advance,
            "method": "transfer",
            "allocations": [{"kind": "advance", "target_id": refs[ref], "amount": advance}],
        }))  # fmt: skip
        await _approve(session, ctx, finance.PAYMENT_DOC, paid.id)

    budget = await cost.create_budget(session, ctx, BudgetCreate.model_validate({
        "project_id": project, "lines": [
            {"cost_code_id": ins, "amount": "2600000"}, {"cost_code_id": mek, "amount": "850000"},
            {"cost_code_id": elk, "amount": "700000"}],
    }))  # fmt: skip
    await _approve(session, ctx, cost.BUDGET_DOC, budget.id)

    order = await procurement.create_order(session, ctx, OrderCreate.model_validate({
        "project_id": project, "party_id": demir, "order_date": "2026-12-01",
        "delivery_due": "2026-12-20",
        "lines": [{"description": "Örnek nervürlü demir", "quantity": "12", "unit": "ton",
                   "unit_price": "24000", "cost_code_id": ins}],
    }))  # fmt: skip
    await _approve(session, ctx, procurement.ORDER_DOC, order.id)
    [line] = (await procurement.get_order(session, ctx, order.id)).lines
    await procurement.record_delivery(session, ctx, DeliveryCreate.model_validate({
        "order_id": order.id, "delivered_on": "2026-12-08",
        "lines": [{"order_line_id": line.line.id, "quantity": "5"}],
    }))  # fmt: skip

    expense = await cost.create_expense(session, ctx, ExpenseCreate.model_validate({
        "project_id": project, "expense_date": "2026-11-15", "cost_code_id": mek,
        "description": "Örnek iskele kirası", "net": "18500.00", "vat_rate": "0.20",
    }))  # fmt: skip
    await _approve(session, ctx, cost.EXPENSE_DOC, expense.id)

    await schedule.set_plan(session, ctx, PlanIn(project_id=project, start_date=date(2026, 10, 1)))
    activities = (  # (code, name, working days, actual start, actual finish)
        ("A10", "Örnek kazı", 15, date(2026, 10, 1), date(2026, 10, 21)),
        ("A20", "Örnek temel betonu", 20, date(2026, 10, 22), None),
        ("A30", "Örnek tesisat altyapısı", 25, None, None),
        ("A40", "Örnek elektrik kanalları", 30, None, None),
    )
    for order_no, (code, name, days, start, finish) in enumerate(activities):
        await schedule.create_activity(session, ctx, ActivityIn(
            project_id=project, code=code, name=name, duration=days, sort_order=order_no,
            actual_start=start, actual_finish=finish,
        ))  # fmt: skip
    await schedule.save_baseline(session, ctx, project)

    user = await create_user(session, org, email="degerlendirme@example.invalid",
                             display_name="Örnek Değerlendirici",
                             password=secrets.token_urlsafe(24), org_roles=("admin",))  # fmt: skip
    asker = await load_context(session, user)
    return EvalData(ctx=asker, project_id=project, refs=refs)

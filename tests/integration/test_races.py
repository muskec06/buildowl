"""A record and its parent document changed at the same time (D-143): the second request waits
for the first and then follows the rule, whichever comes first."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.db import make_engine, make_sessionmaker
from buildowl.core.models import CostCode
from buildowl.modules.contract import closeout
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import (
    ClaimCreate,
    ClaimUpdate,
    ContractCreate,
    ExtraWorkCreate,
    FinalAccountCreate,
    RetentionReleaseCreate,
)
from buildowl.modules.finance import service as finance
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import (
    DeliveryCreate,
    OrderCreate,
    QuoteCreate,
    QuoteUpdate,
    RequestCreate,
)
from tests.integration.conftest import ALL, build_env, payment_input

pytestmark = pytest.mark.db
D = Decimal
DAY = date(2026, 12, 15)
type Step = Callable[[AsyncSession], Awaitable[Any]]


@dataclass
class World:
    maker: async_sessionmaker[AsyncSession]
    env: dict[str, Any]
    ctx: ServiceContext

    async def run(self, step: Step) -> Any:
        async with self.maker() as s, s.begin():
            return await step(s)

    async def race(self, first: Step, second: Step) -> Any:
        """`second` starts while `first` is done but not committed; returns second's result."""
        async with self.maker() as s:
            await first(s)
            other = asyncio.create_task(self.run(second))
            await asyncio.sleep(0.3)
            await s.commit()
            return await other

    def cancel(self, doc_type: str, entity_id: uuid.UUID) -> Step:
        async def step(s: AsyncSession) -> None:
            doc = await documents.get_document(s, self.ctx, doc_type, entity_id)
            await documents.cancel(s, self.ctx, doc, "yanlış")

        return step

    async def approved(self, doc_type: str, create: Step) -> Any:
        async def step(s: AsyncSession) -> Any:
            row = await create(s)
            doc = await documents.get_document(s, self.ctx, doc_type, row.id)
            await documents.import_approved(s, self.ctx, doc, "test")
            return row

        return await self.run(step)

    async def new_contract(self) -> Any:
        data = ContractCreate(
            project_id=self.env["project"].id, number="2", party_id=self.env["party"].id,
            amount=D("500000.00"),
        )  # fmt: skip
        return await self.approved(
            contract.CONTRACT_DOC, lambda s: contract.create_contract(s, self.ctx, data)
        )


@pytest.fixture
async def world(committed_url: str) -> AsyncIterator[World]:
    engine = make_engine(committed_url)
    maker = make_sessionmaker(engine)
    async with maker() as s, s.begin():
        env = await build_env(s)
    ctx = ServiceContext(
        org_id=env["org"].id, user_id=env["ctx"].user_id,
        org_permissions=ALL | {
            "procurement.read", procurement.REQUEST_WRITE, procurement.QUOTE_WRITE,
            procurement.ORDER_WRITE, procurement.DELIVERY_WRITE, "procurement.request.approve",
            "procurement.order.approve",
        },
    )  # fmt: skip
    yield World(maker, env, ctx)
    await engine.dispose()


# --- contract --------------------------------------------------------------------------


def _claim(gross: str = "1000.00") -> ClaimCreate:
    return ClaimCreate(period_end=DAY, gross=D(gross))


async def _retention(world: World) -> RetentionReleaseCreate:
    """A release of everything the approved claims withheld."""
    row = await world.approved(
        contract.CLAIM_DOC,
        lambda s: contract.record_claim(
            s, world.ctx, world.env["contract"].id,
            ClaimCreate(period_end=DAY, gross=D("1000.00"), retention_manual=D("50.00")),
        ),
    )  # fmt: skip
    world.env["held"] = row.id
    amount = await world.run(lambda s: closeout.releasable_amount(s, row.contract_id))
    assert amount > 0
    return RetentionReleaseCreate(release_date=DAY, amount=amount)


async def test_two_releases_cannot_return_the_same_retention(world: World) -> None:
    data, cid = await _retention(world), world.env["contract"].id

    async def release(s: AsyncSession) -> None:
        await closeout.create_release(s, world.ctx, cid, data)

    with pytest.raises(closeout.ReleaseExceeds):
        await world.race(release, release)


async def test_claim_with_released_retention_is_not_cancelled(world: World) -> None:
    data, cid = await _retention(world), world.env["contract"].id
    with pytest.raises(closeout.ReleaseExceeds):
        await world.race(
            lambda s: closeout.create_release(s, world.ctx, cid, data),
            world.cancel(contract.CLAIM_DOC, world.env["held"]),
        )


async def test_new_claim_and_contract_cancel(world: World) -> None:
    k = await world.new_contract()
    cancel = world.cancel(contract.CONTRACT_DOC, k.id)
    with pytest.raises(contract.HasClaims):
        await world.race(lambda s: contract.record_claim(s, world.ctx, k.id, _claim()), cancel)


async def test_contract_cancel_and_new_claim_or_extra_work(world: World) -> None:
    k = await world.new_contract()
    cancel = world.cancel(contract.CONTRACT_DOC, k.id)
    with pytest.raises(contract.ContractCancelled):
        await world.race(cancel, lambda s: contract.record_claim(s, world.ctx, k.id, _claim()))


async def test_final_account_closes_the_contract_for_waiting_requests(world: World) -> None:
    cid = world.env["contract"].id

    async def final(s: AsyncSession) -> None:
        await closeout.create_final_account(s, world.ctx, cid, FinalAccountCreate(account_date=DAY))

    order = ExtraWorkCreate(order_date=DAY, amount=D("10.00"), description="Örnek ek iş")
    async with world.maker() as s:
        await final(s)
        waiting = [
            asyncio.create_task(world.run(step))
            for step in (
                final,
                lambda s: contract.record_claim(s, world.ctx, cid, _claim()),
                lambda s: closeout.create_extra_work(s, world.ctx, cid, order),
                world.cancel(contract.CLAIM_DOC, world.env["claim"].id),
            )
        ]
        await asyncio.sleep(0.3)
        await s.commit()
        results = await asyncio.gather(*waiting, return_exceptions=True)
    assert [type(r) for r in results] == [contract.ContractClosed] * 4


async def test_claim_correction_and_cancel_do_not_deadlock(world: World) -> None:
    claim_id = world.env["claim"].id
    fix = ClaimUpdate(gross=D("90000.00"))
    steps: list[Step] = [
        world.cancel(contract.CLAIM_DOC, claim_id),
        lambda s: contract.correct_claim(s, world.ctx, claim_id, fix, "düzeltme"),
    ]
    both = await asyncio.gather(*map(world.run, steps), return_exceptions=True)
    # correcting a cancelled claim is allowed; cancelling a corrected (cancelled) one is not
    assert [r for r in both if isinstance(r, Exception)] == [] or isinstance(
        both[0], documents.InvalidTransition
    )


# --- payments --------------------------------------------------------------------------


async def test_payment_and_cancel_of_its_claim(world: World) -> None:
    claim_id = world.env["claim"].id
    data = payment_input(world.env, "100.00", ("claim", claim_id, "100.00"))

    async def pay(s: AsyncSession) -> None:
        await finance.create_payment(s, world.ctx, data)

    cancel = world.cancel(contract.CLAIM_DOC, claim_id)
    with pytest.raises(finance.TargetHasPayments):
        await world.race(pay, cancel)


async def test_cancel_of_a_claim_and_its_payment(world: World) -> None:
    claim_id = world.env["claim"].id
    data = payment_input(world.env, "100.00", ("claim", claim_id, "100.00"))
    with pytest.raises(finance.InvalidTarget):
        await world.race(
            world.cancel(contract.CLAIM_DOC, claim_id),
            lambda s: finance.create_payment(s, world.ctx, data),
        )


async def test_two_payments_of_one_claim_do_not_wait_for_each_other(world: World) -> None:
    data = payment_input(world.env, "100.00", ("claim", world.env["claim"].id, "100.00"))
    async with world.maker() as s1:
        await finance.create_payment(s1, world.ctx, data)
        await asyncio.wait_for(
            world.run(lambda s: finance.create_payment(s, world.ctx, data)), timeout=5
        )
        await s1.commit()


# --- procurement -----------------------------------------------------------------------


async def _quote(world: World) -> tuple[Any, uuid.UUID]:
    async def request(s: AsyncSession) -> Any:
        code = await s.scalar(select(CostCode.id).limit(1))
        return await procurement.create_request(
            s, world.ctx,
            RequestCreate.model_validate({
                "project_id": world.env["project"].id, "request_date": DAY,
                "lines": [{"description": "Çimento", "quantity": "10", "unit": "ton",
                           "cost_code_id": code}],
            }),
        )  # fmt: skip

    req = await world.approved(procurement.REQUEST_DOC, request)
    [line] = await world.run(lambda s: procurement.request_lines(s, req.id))
    data = QuoteCreate.model_validate({
        "request_id": req.id, "party_id": world.env["party"].id, "quote_date": DAY,
        "lines": [{"request_line_id": line.id, "unit_price": "5"}],
    })  # fmt: skip
    return await world.run(lambda s: procurement.create_quote(s, world.ctx, data)), line.id


async def _order(world: World) -> tuple[Any, DeliveryCreate]:
    quote, _ = await _quote(world)
    data = OrderCreate(quote_id=quote.id, order_date=DAY)
    order = await world.approved(
        procurement.ORDER_DOC, lambda s: procurement.create_order(s, world.ctx, data)
    )
    [line] = await world.run(lambda s: procurement.order_lines(s, order.id))
    delivery = DeliveryCreate.model_validate({
        "order_id": order.id, "delivered_on": DAY,
        "lines": [{"order_line_id": line.id, "quantity": "6"}],
    })  # fmt: skip
    return order, delivery


async def test_delivery_and_order_cancel(world: World) -> None:
    order, delivery = await _order(world)
    cancel = world.cancel(procurement.ORDER_DOC, order.id)
    with pytest.raises(procurement.OrderHasDeliveries):
        await world.race(lambda s: procurement.record_delivery(s, world.ctx, delivery), cancel)


async def test_order_cancel_and_delivery(world: World) -> None:
    order, delivery = await _order(world)
    with pytest.raises(procurement.OrderNotApproved):
        await world.race(
            world.cancel(procurement.ORDER_DOC, order.id),
            lambda s: procurement.record_delivery(s, world.ctx, delivery),
        )


async def test_two_deliveries_stay_within_the_order(world: World) -> None:
    _, delivery = await _order(world)

    async def deliver(s: AsyncSession) -> None:
        await procurement.record_delivery(s, world.ctx, delivery)

    with pytest.raises(procurement.DeliveryExceedsOrder):
        await world.race(deliver, deliver)


async def test_order_takes_the_quote_as_it_is_after_a_running_edit(world: World) -> None:
    quote, line_id = await _quote(world)
    edit = QuoteUpdate.model_validate({
        "party_id": world.env["other"].id,
        "lines": [{"request_line_id": line_id, "unit_price": "7"}],
    })  # fmt: skip
    order = await world.race(
        lambda s: procurement.update_quote(s, world.ctx, quote.id, edit),
        lambda s: procurement.create_order(
            s, world.ctx, OrderCreate(quote_id=quote.id, order_date=DAY)
        ),
    )
    [line] = await world.run(lambda s: procurement.order_lines(s, order.id))
    assert (order.party_id, line.unit_price) == (world.env["other"].id, D("7"))

"""Due date reminders (core/reminders.py) over the fictional demo project."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl import demo
from buildowl.core import notifications, reminders
from buildowl.core.i18n import translate
from buildowl.core.models import Document, Notification, Org, Parameter, Project, User
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.storage import MemoryStore
from buildowl.core.users import create_user
from buildowl.modules.contract.models import Contract
from buildowl.modules.finance.models import Cheque
from buildowl.modules.procurement.models import Order
from buildowl.modules.supplier.models import SupplierDocument

pytestmark = pytest.mark.db
TODAY = date(2026, 12, 22)


async def _demo(session: AsyncSession) -> tuple[Org, Project]:
    load_modules()
    made = await seed(session)
    await demo.load(session, MemoryStore(), made.org, TODAY)
    return made.org, made.project


async def _user(session: AsyncSession, org: Org, name: str, role: str) -> User:
    return await create_user(session, org.id, email=f"{name}@example.invalid", display_name=name,
                             password="uzun-ve-guclu-parola", org_roles=(role,))  # fmt: skip


async def _got(session: AsyncSession, user: User) -> dict[str, dict[str, Any]]:
    rows = await session.scalars(
        select(Notification).where(Notification.user_id == user.id,
                                   Notification.kind == "reminder")
    )  # fmt: skip
    return {n.params["reminder"]: n.params for n in rows}


async def _set(session: AsyncSession, column: Any, on: date, row: Any = None) -> None:
    """Move a date (of every row, or one) past the guard of approved documents."""
    model = column.class_
    query = update(model).values({column.key: on})
    if row is not None:
        query = query.where(model.id == row.id)
    await session.execute(query, execution_options={"synchronize_session": False})
    for obj in [o for o in session.identity_map.values() if isinstance(o, model)]:
        await session.refresh(obj)


async def _approved(session: AsyncSession, model: Any) -> Any:
    return await session.scalar(
        select(model).join(Document, Document.entity_id == model.id)
        .where(Document.status == "approved").order_by(model.created_at).limit(1)
    )  # fmt: skip


async def test_each_kind_reaches_who_acts_on_it_once(session: AsyncSession) -> None:
    org, _ = await _demo(session)
    admin = await _user(session, org, "admin", "admin")
    finance = await _user(session, org, "finans", "finance")
    viewer = await _user(session, org, "izleyen", "viewer")
    far = TODAY + timedelta(days=900)
    for column in (Cheque.due_date, Contract.end_date, SupplierDocument.valid_until,
                   Order.delivery_due):  # fmt: skip
        await _set(session, column, far)
    assert await reminders.remind_org(session, org.id, TODAY) == 0

    cheque = await session.scalar(select(Cheque).where(Cheque.status == "issued"))
    assert cheque is not None
    await _set(session, Cheque.due_date, TODAY + timedelta(days=7), cheque)
    contract = await _approved(session, Contract)
    await _set(session, Contract.end_date, TODAY - timedelta(days=1), contract)
    await reminders.remind_org(session, org.id, TODAY)
    got = await _got(session, admin)
    assert set(got) == {"finance.cheque_issued.soon", "contract.end.late"}
    assert got["contract.end.late"]["path"] == f"/contract/{contract.id}"
    assert got["contract.end.late"]["items"] == f"{contract.number} (21.12.2026)"
    assert "finance.cheque_issued.soon" in await _got(session, finance)
    assert await _got(session, viewer) == {}
    # Not repeated, until the stage or the date changes.
    assert await reminders.remind_org(session, org.id, TODAY + timedelta(days=3)) == 0
    assert await reminders.remind_org(session, org.id, TODAY + timedelta(days=8)) > 0
    assert "finance.cheque_issued.late" in await _got(session, admin)
    await _set(session, Contract.end_date, TODAY + timedelta(days=20), contract)
    await reminders.remind_org(session, org.id, TODAY + timedelta(days=8))
    assert "contract.end.soon" in await _got(session, admin)


async def test_order_and_firm_document(session: AsyncSession) -> None:
    org, project = await _demo(session)
    admin = await _user(session, org, "admin", "admin")
    await _set(session, Order.delivery_due, TODAY - timedelta(days=2))
    documents = list(await session.scalars(select(SupplierDocument)))
    first = documents[0]
    first.valid_until = TODAY + timedelta(days=5)
    session.add(SupplierDocument(org_id=org.id, party_id=first.party_id, kind=first.kind,
                                 valid_until=TODAY + timedelta(days=400)))  # fmt: skip
    await session.flush()
    await reminders.remind_org(session, org.id, TODAY)
    got = await _got(session, admin)
    assert got["procurement.delivery.late"]["count"] >= 1
    # A renewed document replaces the old one.
    soon = got.get("supplier.document.soon", {"items": ""})
    assert "27.12.2026" not in soon["items"]
    # A closed project is not reminded.
    project.is_active = False
    await session.flush()
    await _set(session, Order.delivery_due, TODAY - timedelta(days=1))
    assert await reminders.remind_org(session, org.id, TODAY) == 0


async def test_lead_days_setting(session: AsyncSession) -> None:
    org, _ = await _demo(session)
    admin = await _user(session, org, "admin", "admin")
    await _set(session, Contract.end_date, TODAY + timedelta(days=45))
    await reminders.remind_org(session, org.id, TODAY)
    assert "contract.end.soon" not in await _got(session, admin)
    session.add(Parameter(org_id=org.id, key="contract.reminder_days", value="60"))
    await session.flush()
    await reminders.remind_org(session, org.id, TODAY)
    assert "contract.end.soon" in await _got(session, admin)


async def test_not_at_night(session: AsyncSession) -> None:
    org, _ = await _demo(session)
    await _user(session, org, "admin", "admin")
    night = datetime(2026, 12, 22, 2, 0, tzinfo=UTC)  # 05:00 in Istanbul
    assert await reminders.run(session, night) == 0
    assert await reminders.run(session, night + timedelta(hours=4)) > 0
    assert await reminders.run(session, night + timedelta(hours=5)) == 0


def test_long_list_is_cut_and_every_text_exists() -> None:
    load_modules()
    items = [
        reminders.Due(code="contract.end", entity_id=uuid.uuid4(), label=f"S-{n}", on=TODAY,
                      permission="contract.write", path=f"/contract/{n}", list_path="/contract")
        for n in range(7)
    ]  # fmt: skip
    got = reminders.params(items, TODAY)
    assert str(got["items"]).endswith("S-4 (22.12.2026) +2") and got["path"] == "/contract"
    for code in ("finance.cheque_issued", "finance.cheque_received", "contract.end",
                 "supplier.document", "procurement.delivery"):  # fmt: skip
        for stage in (reminders.SOON, reminders.LATE):
            note = Notification(kind="reminder", params={"reminder": f"{code}.{stage}"})
            key = notifications.message_key(note)
            assert all(translate(key, locale) != key for locale in ("tr", "en"))

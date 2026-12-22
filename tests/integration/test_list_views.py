"""Text filter and sort of the long lists run in the database (D-153): the order equals the
figures shown, pages join up, and amounts a reader may not see decide nothing."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from typing import Any

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl import assistant_eval
from buildowl.core.listing import ListColumn, ListView, list_page
from buildowl.core.models import Party
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import ClaimFilter, ContractFilter
from buildowl.modules.cost import service as cost
from buildowl.modules.cost.schemas import ExpenseCreate
from buildowl.modules.finance import cheques
from buildowl.modules.finance.schemas import ChequeCreate
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import OrderCreate, RequestCreate
from tests.db.fixtures import login

pytestmark = pytest.mark.db

# list -> (date column, amount columns, has a party name column)
LISTS: dict[str, tuple[str, tuple[str, ...], str | None]] = {
    "contract/contracts": ("contract_date", ("amount",), "party"),
    "contract/claims": ("period_end", ("gross", "total_deductions", "payable"), "party"),
    "finance/payments": ("payment_date", ("amount", "unallocated"), "party"),
    "finance/cheques": ("due_date", ("amount",), "party"),
    "procurement/requests": ("request_date", (), None),
    "procurement/orders": ("order_date", ("gross",), "party"),
    "cost/expenses": ("expense_date", ("gross",), "party_id"),
}


async def _data(session: AsyncSession) -> assistant_eval.EvalData:
    """The evaluation records, plus some whose rounding or size would give a wrong order away."""
    data = await assistant_eval.build(session)
    ctx, project = data.ctx, data.project_id
    first = (await contract.list_contracts(session, ctx, ContractFilter()))[0][0]
    party, unit = first.party_id, first.unit_id
    for net, rate in (("9.99", "0.20"), ("100.03", "0.10"), ("1000.05", "0.01")):
        await cost.create_expense(session, ctx, ExpenseCreate.model_validate(
            {"project_id": project, "expense_date": "2027-02-01", "cost_code_id": unit,
             "party_id": party, "description": f"Örnek IĞDIR %_ {net}", "net": net,
             "vat_rate": rate}))  # fmt: skip
        await procurement.create_order(session, ctx, OrderCreate.model_validate(
            {"project_id": project, "party_id": party, "order_date": "2027-02-01",
             "lines": [{"description": "Örnek", "quantity": "3.333", "unit": "ad",
                        "cost_code_id": unit, "unit_price": net, "vat_rate": rate}] * 3}
        ))  # fmt: skip
        await procurement.create_request(session, ctx, RequestCreate.model_validate(
            {"project_id": project, "request_date": "2027-02-01", "needed_by": None,
             "lines": [{"description": "Örnek", "quantity": "1", "unit": "ad",
                        "cost_code_id": unit}]}))  # fmt: skip
        await cheques.create_cheque(session, ctx, ChequeCreate.model_validate(
            {"direction": "received", "project_id": project, "bank": "Örnek Banka",
             "cheque_no": f"C{net}", "drawer": "Örnek", "party_id": party,
             "due_date": "2027-02-01", "amount": net}))  # fmt: skip
    await session.flush()
    return data


async def _all(api: AsyncClient, path: str, **params: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        query = {"limit": 2, **params, **({"cursor": cursor} if cursor else {})}
        page = await api.get(f"/api/v1/{path}", params=query)
        assert page.status_code == 200, page.text
        rows += page.json()["items"]
        cursor = page.json()["next_cursor"]
        if cursor is None:
            return rows


async def _reader(session: AsyncSession, data: assistant_eval.EvalData) -> None:
    await create_user(session, data.ctx.org_id, email="liste@example.com",
                      display_name="Örnek", password="uzun-ve-guclu-parola",
                      org_roles=("admin",))  # fmt: skip


async def test_every_list_sorts_by_the_figures_it_shows(
    api: AsyncClient, session: AsyncSession
) -> None:
    data = await _data(session)
    await _reader(session, data)
    await login(api, "liste@example.com")
    for path, (day, amounts, _) in LISTS.items():
        usual = await _all(api, path, limit=200)
        ids = {r["id"] for r in usual}
        assert len(ids) == len(usual) >= 1, path
        assert [r["id"] for r in await _all(api, path)] == [r["id"] for r in usual], path
        for column in (day, *amounts):
            kind: Any = str if column == day else Decimal
            values = sorted(kind(r[column]) for r in usual if r[column] is not None)
            for sort, wanted in ((column, values), (f"{column}:desc", values[::-1])):
                found = await _all(api, path, sort=sort)
                assert {r["id"] for r in found} == ids, (path, sort)
                got = [None if r[column] is None else kind(r[column]) for r in found]
                assert got == wanted + [None] * (len(got) - len(wanted)), (path, sort)


async def test_words_are_found_as_shown(api: AsyncClient, session: AsyncSession) -> None:
    data = await _data(session)
    await _reader(session, data)
    await login(api, "liste@example.com")
    for path, (day, amounts, party) in LISTS.items():
        usual = await _all(api, path, limit=200)
        year, month, date = usual[0][day].split("-") if usual[0][day] else ("", "", "")
        if year:
            found = await _all(api, path, q=f"{date}.{month}.{year}")
            assert usual[0]["id"] in {r["id"] for r in found}, path
        for column in amounts:
            amount = Decimal(usual[0][column])
            english = f"{amount:,.2f}"
            for text in (english, english.translate(str.maketrans(",.", ".,"))):
                found = await _all(api, path, q=text)
                assert usual[0]["id"] in {r["id"] for r in found}, (path, column, text)
        assert await _all(api, path, q="yokböylebirşey") == [], path
        if party:  # every column name is known: sorting by it changes the usual order's query
            assert len(await _all(api, path, sort=[party, "status:desc"])) == len(usual), path

    texts = {r["description"] for r in await _all(api, "cost/expenses", q="ığdır örnek")}
    assert len(texts) == 3 and all("IĞDIR" in t for t in texts)
    assert len(await _all(api, "cost/expenses", q="%_")) == 3  # not wildcards
    assert len(await _all(api, "finance/cheques", q="alınan")) == 3
    assert len(await _all(api, "finance/cheques", q="received", lang="en")) == 3
    drafts = await _all(api, "procurement/orders", q="taslak teslim")
    assert {r["status"] for r in drafts} == {"draft"} and len(drafts) == 3


async def test_exports_hold_what_the_lists_show(api: AsyncClient, session: AsyncSession) -> None:
    data = await _data(session)
    await _reader(session, data)
    await login(api, "liste@example.com")

    async def export(path: str, **params: Any) -> list[list[Any]]:
        got = await api.get(f"/api/v1/{path}.xlsx", params=params)
        assert got.status_code == 200, (path, got.text)
        ws = load_workbook(BytesIO(got.content)).active
        assert ws is not None
        return [list(r) for r in ws.iter_rows(min_row=3, values_only=True)]

    for path, (day, amounts, _) in LISTS.items():
        module, name = path.split("/")
        for column in (day, *amounts):
            view = {"sort": [f"{column}:desc"], "q": "202"}
            shown = await _all(api, path, limit=200, **view)
            head, *rows = await export(f"{module}/export/{name}", columns=[column], **view)
            assert len(head) == 1 and shown, path
            if column == day:
                assert [r[0] and f"{r[0]:%Y-%m-%d}" for r in rows] == [r[column] for r in shown], (
                    path
                )
            else:
                wanted = [Decimal(r[column]) for r in shown]
                assert [Decimal(str(r[0])) for r in rows] == wanted, (path, column)
        head, *rows = await export(f"{module}/export/{name}")
        assert len(rows) == len(await _all(api, path, limit=200)), path
        assert not any("." in str(h) for h in head), head  # every header has its text

    project = {"project_id": str(data.project_id)}
    for path, params in {
        "cost/export/budgets": project,
        "site/export/reports": project,
        "site/export/punch": project,
        "supplier/export/suppliers": {},
        "admin/users": {},
    }.items():
        head, *_ = await export(path, **params)
        assert len(head) >= 5 and not any("." in str(h) for h in head), (path, head)
    found = await export("admin/users", q="liste@example.com yönetici", columns=["email"])
    assert found == [["E-posta"], ["liste@example.com"]]


async def test_a_cursor_of_another_order_is_refused(
    api: AsyncClient, session: AsyncSession
) -> None:
    data = await _data(session)
    await _reader(session, data)
    await login(api, "liste@example.com")
    usual = (await api.get("/api/v1/contract/claims", params={"limit": 1})).json()["next_cursor"]
    wrong = ({"cursor": usual, "sort": "gross"}, {"cursor": "1"}, {"cursor": "-1", "sort": "gross"})
    for params in wrong:
        assert (await api.get("/api/v1/contract/claims", params=params)).status_code == 422


async def test_hidden_amounts_neither_match_nor_sort(session: AsyncSession) -> None:
    data = await _data(session)
    ctx = data.ctx
    rows = await contract.list_claims_page(session, ctx, ClaimFilter(), limit=200)
    usual = [c.id for c, _, _, _ in rows]
    blind = type(ctx)(org_id=ctx.org_id, user_id=None,
                      org_permissions=ctx.org_permissions - {"core.amounts.read"})  # fmt: skip
    by_amount = ClaimFilter(sort=["gross"])
    seen = await contract.list_claims_page(session, blind, by_amount, limit=200)
    assert [c.id for c, _, _, _ in seen] == usual
    find = ClaimFilter(q=str(rows[0][0].gross))
    assert await contract.list_claims_page(session, ctx, find)
    assert not await contract.list_claims_page(session, blind, find)


async def test_names_sort_in_turkish_with_empty_last(session: AsyncSession) -> None:
    from sqlalchemy import select

    org = (await seed(session)).org
    names = ["Zirve", "çınar", "İnci", "Ilgaz", "Cem", "şahin", "Sedir"]
    session.add_all([Party(org_id=org.id, name=n, tax_no=None if n == "Cem" else n) for n in names])
    await session.flush()
    query = select(Party.name).where(Party.org_id == org.id, Party.name.in_(names))
    columns = {"name": ListColumn(Party.name), "tax_no": ListColumn(Party.tax_no)}

    async def run(**view: Any) -> list[str]:
        page = list_page(query, ListView(**view), columns, changed=Party.updated_at,
                         key=Party.id, after=None, limit=50)  # fmt: skip
        return list(await session.scalars(page))

    order = ["Cem", "çınar", "Ilgaz", "İnci", "Sedir", "şahin", "Zirve"]
    assert await run(sort=["name"]) == order
    assert await run(sort=["tax_no:desc"]) == [*[n for n in order[::-1] if n != "Cem"], "Cem"]
    assert await run(q="ınar", sort=["unknown"]) == ["çınar"]
    assert await run(q="inci") == ["İnci"]

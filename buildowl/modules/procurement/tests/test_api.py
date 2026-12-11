from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import CostCode, Party
from buildowl.core.modules import set_module_enabled
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/procurement"


async def _refs(session: AsyncSession, actors: dict[str, Any]) -> dict[str, str]:
    org_id = actors["project"].org_id
    code = await session.scalar(select(CostCode.id).where(CostCode.org_id == org_id).limit(1))
    parties = [Party(org_id=org_id, name=f"Örnek Tedarikçi {n}") for n in ("A", "B")]
    session.add_all(parties)
    await session.flush()
    return {"project": str(actors["project"].id), "code": str(code),
            "a": str(parties[0].id), "b": str(parties[1].id)}  # fmt: skip


def _request(refs: dict[str, str]) -> dict[str, Any]:
    line = {"cost_code_id": refs["code"]}
    return {
        "project_id": refs["project"], "request_date": "2026-12-11", "needed_by": "2026-12-20",
        "description": "Kaba inşaat malzemesi",
        "lines": [line | {"description": "Çimento", "quantity": "10", "unit": "ton"},
                  line | {"description": "Kum", "quantity": "2.5", "unit": "m3"}],
    }  # fmt: skip


async def _approved_request(api: AsyncClient, refs: dict[str, str]) -> dict[str, Any]:
    await login(api, "editor@example.com")
    created = await api.post(f"{URL}/requests", json=_request(refs))
    assert created.status_code == 201, created.text
    detail = created.json()
    doc = (await api.post(f"{URL}/requests/{detail['request']['id']}/submit")).json()
    assert doc["status"] == "pending" and doc["number"].startswith("TLP-")
    await login(api, "admin@example.com")
    approved = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert approved.json()["status"] == "approved", approved.text
    return detail


async def test_request_rules(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _refs(session, actors)
    await login(api, "editor@example.com")
    floats = _request(refs)
    floats["lines"][0]["quantity"] = 1.5
    assert (await api.post(f"{URL}/requests", json=floats)).status_code == 422
    bad = _request(refs) | {"lines": [{"cost_code_id": refs["a"], "description": "X",
                                       "quantity": "1", "unit": "ad"}]}  # fmt: skip
    assert (await api.post(f"{URL}/requests", json=bad)).json()["detail"]["code"] == (
        "invalid_reference"
    )
    created = (await api.post(f"{URL}/requests", json=_request(refs))).json()
    rid = created["request"]["id"]
    assert [ln["position"] for ln in created["lines"]] == [1, 2]
    patched = await api.patch(f"{URL}/requests/{rid}", json={"lines": _request(refs)["lines"][:1]})
    assert patched.json()["request"]["line_count"] == 1
    listed = (await api.get(f"{URL}/requests", params={"project_id": refs["project"]})).json()
    assert [r["id"] for r in listed["items"]] == [rid]

    # quotes wait for approval; editor may not enter quotes at all
    await login(api, "admin@example.com")
    quote = {"request_id": rid, "party_id": refs["a"], "quote_date": "2026-12-12",
             "lines": [{"request_line_id": patched.json()["lines"][0]["id"],
                        "unit_price": "100"}]}  # fmt: skip
    early = await api.post(f"{URL}/quotes", json=quote)
    assert early.json()["detail"]["code"] == "request_not_approved"
    await login(api, "editor@example.com")
    assert (await api.post(f"{URL}/quotes", json=quote)).status_code == 403
    await api.post(f"{URL}/requests/{rid}/submit")
    locked = await api.patch(f"{URL}/requests/{rid}", json={"description": "x"})
    assert locked.json()["detail"]["code"] == "document_locked"

    await login(api, "pm@example.com")  # no procurement permission
    assert (await api.get(f"{URL}/requests/{rid}")).status_code == 403


async def test_quotes_compared(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _refs(session, actors)
    detail = await _approved_request(api, refs)
    rid = detail["request"]["id"]
    cement, sand = (ln["id"] for ln in detail["lines"])

    def quote(party: str, *prices: tuple[str, str]) -> dict[str, Any]:
        lines = [{"request_line_id": lid, "unit_price": p} for lid, p in prices]
        return {"request_id": rid, "party_id": party, "quote_date": "2026-12-12", "lines": lines}

    a = await api.post(f"{URL}/quotes", json=quote(refs["a"], (cement, "2500"), (sand, "400.10")))
    assert a.status_code == 201, a.text
    qa = a.json()["quote"]
    # 10 × 2500 = 25000.00; 2.5 × 400.10 = 1000.25; vat 20 %
    assert (qa["net"], qa["vat"], qa["gross"], qa["complete"]) == (
        "26000.25", "5200.05", "31200.30", True
    )  # fmt: skip
    b = await api.post(f"{URL}/quotes", json=quote(refs["b"], (cement, "2400")))
    qb = b.json()["quote"]
    assert (qb["net"], qb["complete"]) == ("24000.00", False)
    dup = await api.post(f"{URL}/quotes", json=quote(refs["b"], (cement, "1"), (cement, "2")))
    assert dup.json()["detail"]["code"] == "invalid_quote_line"

    cmp = (await api.get(f"{URL}/requests/{rid}/comparison")).json()
    assert [(q["quote_id"], q["cheapest"]) for q in cmp["quotes"]] == [
        (qa["id"], True), (qb["id"], False)  # B is cheaper but incomplete
    ]  # fmt: skip
    first, second = cmp["lines"]
    assert [o["cheapest"] for o in first["offers"]] == [False, True]
    assert second["offers"][1] is None and second["offers"][0]["net"] == "1000.25"

    # completing B makes it the cheapest offer overall
    upd = await api.patch(
        f"{URL}/quotes/{qb['id']}",
        json={"lines": quote("", (cement, "2400"), (sand, "500"))["lines"]},
    )
    assert upd.json()["quote"]["net"] == "25250.00"
    cmp = (await api.get(f"{URL}/requests/{rid}/comparison")).json()
    assert [q["cheapest"] for q in cmp["quotes"]] == [False, True]
    assert len((await api.get(f"{URL}/requests/{rid}/quotes")).json()) == 2
    assert (await api.delete(f"{URL}/quotes/{qa['id']}")).status_code == 204
    assert len((await api.get(f"{URL}/requests/{rid}/quotes")).json()) == 1


async def test_amounts_masked(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _refs(session, actors)
    detail = await _approved_request(api, refs)
    rid, line = detail["request"]["id"], detail["lines"][0]["id"]
    body = {"request_id": rid, "party_id": refs["a"], "quote_date": "2026-12-12",
            "lines": [{"request_line_id": line, "unit_price": "10"}]}  # fmt: skip
    qid = (await api.post(f"{URL}/quotes", json=body)).json()["quote"]["id"]
    # site staff read procurement but not amounts
    await create_user(
        session, actors["project"].org_id, email="site@example.com", display_name="site",
        password="uzun-ve-guclu-parola", org_roles=("site",),
    )  # fmt: skip
    await login(api, "site@example.com")
    got = (await api.get(f"{URL}/quotes/{qid}")).json()
    assert got["quote"]["net"] is None and got["lines"][0]["unit_price"] is None
    cmp = (await api.get(f"{URL}/requests/{rid}/comparison")).json()
    assert cmp["quotes"][0]["gross"] is None and cmp["lines"][0]["offers"][0]["net"] is None


async def test_endpoints_off_with_module(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    await set_module_enabled(session, actors["project"].org_id, "procurement", False)
    await login(api, "admin@example.com")
    assert (await api.get(f"{URL}/requests")).status_code == 404

from __future__ import annotations

from io import BytesIO
from typing import Any

import pytest
from httpx import AsyncClient, Response
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import CostCode
from buildowl.core.users import create_user
from buildowl.modules.cost.tests.test_budget import URL, _codes
from tests.db.fixtures import login

pytestmark = pytest.mark.db


def _file(*rows: tuple[Any, ...]) -> bytes:
    wb = Workbook()
    assert wb.active is not None
    wb.active.append(["Bu sayfada bütçe yok"])
    ws = wb.create_sheet("Örnek Bütçe")
    ws.append(["Örnek proje bütçesi"])
    for row in rows:
        ws.append(row)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


async def _read(api: AsyncClient, project: str, data: bytes) -> Response:
    return await api.post(f"{URL}/budgets/read-xlsx", params={"project_id": project},
                          files={"file": ("butce.xlsx", data)})  # fmt: skip


async def test_budget_is_read_and_saved_with_the_total_of_the_file(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    session.add(CostCode(org_id=actors["project"].org_id, code="E", name="Örnek elektrik"))
    await session.flush()
    await login(api, "editor@example.com")
    data = _file(
        ("Kod", "Ad", "Tutar (KDV hariç)"),
        ("K", "Örnek kaba inşaat", 1200.35),  # the sum of the two below: not counted twice
        ("k.1", "Örnek 1", 1000.1),
        ("K.2", "Örnek 2", "200.25"),
        ("E", None, 50),
        (None, "TOPLAM", 1250.35),
    )
    read = await _read(api, refs["project"], data)
    assert read.status_code == 200, read.text
    sheet = read.json()
    assert (sheet["sheet"], sheet["total"], sheet["file_total"]) == (
        "Örnek Bütçe", "1250.35", "1250.35"
    )  # fmt: skip
    assert [r["state"] for r in sheet["rows"]] == ["subtotal", "ok", "ok", "ok"]
    assert sheet["rows"][3]["name"] == "Örnek elektrik"

    lines = [{"cost_code_id": r["cost_code_id"], "amount": r["amount"]}
             for r in sheet["rows"] if r["state"] == "ok"]  # fmt: skip
    body = {"project_id": refs["project"], "revision_of": None, "lines": lines}
    saved = await api.post(f"{URL}/budgets", json=body)
    assert saved.json()["budget"]["total"] == sheet["file_total"], saved.text
    assert saved.json()["budget"]["status"] == "draft"


async def test_bad_rows_are_reported_not_guessed(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    await login(api, "editor@example.com")
    data = _file(
        ("Açıklama", "Cost code", "Amount"),
        ("genel gider", None, 10),
        ("bilinmeyen", "X.9", 10),
        ("iki kez", "K.1", 10),
        ("iki kez", "K.1", 20),
        ("üç hane", "K.2", 1.005),
        ("kendi tutarı var", "K", 7),
        ("başlık", "K.3", None),
    )
    sheet = (await _read(api, refs["project"], data)).json()
    assert [(r["line"], r["state"]) for r in sheet["rows"]] == [
        (3, "code_missing"), (4, "code_unknown"), (5, "code_repeated"), (6, "code_repeated"),
        (7, "amount_invalid"), (8, "ok"),
    ]  # fmt: skip
    assert (sheet["total"], sheet["file_total"]) == ("7.00", None)
    for text in ("-5", "bin lira"):
        one = await _read(api, refs["project"], _file(("Kod", "Tutar"), ("K.1", text)))
        assert one.json()["rows"][0]["state"] == "amount_invalid", text


async def test_other_files_and_people_are_refused(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    await create_user(session, actors["project"].org_id, email="reader@example.com",
                      display_name="Örnek", password="uzun-ve-guclu-parola",
                      org_roles=("viewer",))  # fmt: skip
    await login(api, "editor@example.com")
    for data in (b"not a workbook", _file(("Ad", "Telefon"), ("Örnek", "1"))):
        refused = await _read(api, refs["project"], data)
        assert refused.status_code == 409
        assert refused.json()["detail"]["code"] == "workbook_unreadable"
    await login(api, "reader@example.com")
    assert (
        await _read(
            api,
            refs["project"],
            _file(
                ("Kod", "Tutar"),
            ),
        )
    ).status_code == 403

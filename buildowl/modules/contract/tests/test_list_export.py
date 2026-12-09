from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ContractCreate
from tests.db.fixtures import login

BASE = "/api/v1/contract"
WEB_I18N = Path(__file__).resolve().parents[4] / "apps" / "web" / "src" / "i18n"
SERVER_I18N = Path(__file__).resolve().parents[1] / "i18n"


def test_server_texts_match_the_web_catalog() -> None:
    for locale in ("tr", "en"):
        web = json.loads((WEB_I18N / f"{locale}.json").read_text(encoding="utf-8"))
        server = json.loads((SERVER_I18N / f"{locale}.json").read_text(encoding="utf-8"))
        assert {k: web[k] for k in server} == server


def _rows(content: bytes) -> list[list[Any]]:
    ws = openpyxl.load_workbook(BytesIO(content)).active
    assert ws is not None
    return [[c.value for c in row] for row in ws.iter_rows(min_row=3)]


@pytest.mark.db
async def test_contract_export_follows_the_view(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    project, contract = actors["project"], actors["contract"]
    for number, amount in (("2", "1250000.50"), ("3", "999.99")):
        await service.create_contract(
            session, actors["editor"],
            ContractCreate(project_id=project.id, number=number, party_id=contract.party_id,
                           amount=amount),  # type: ignore[arg-type]
        )  # fmt: skip
    await login(api, "editor@example.com")
    res = await api.get(
        f"{BASE}/export/contracts.xlsx",
        params={
            "project_id": str(project.id),
            "columns": ["number", "amount", "status"],
            "sort": ["amount:desc"],
        },
    )
    assert res.status_code == 200, res.text
    assert 'filename="sozlesmeler.xlsx"' in res.headers["content-disposition"]
    rows = _rows(res.content)
    assert rows[0] == ["Sözleşme no", "Sözleşme bedeli", "Durum"]
    assert [r[0] for r in rows[1:]] == ["1", "2", "3"]  # 5.000.000 > 1.250.000,50 > 999,99
    listed = (await api.get(f"{BASE}/contracts", params={"project_id": str(project.id)})).json()
    amounts = {i["number"]: i["amount"] for i in listed["items"]}
    assert [f"{r[1]:.2f}" for r in rows[1:]] == [amounts["1"], amounts["2"], amounts["3"]]
    assert rows[1][2] == "Taslak"

    filtered = await api.get(
        f"{BASE}/export/contracts.xlsx",
        params={"project_id": str(project.id), "columns": ["number"], "q": "3", "lang": "en"},
    )
    assert _rows(filtered.content) == [["Contract no"], ["3"]]


@pytest.mark.db
async def test_claim_export_and_masked_amounts(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    from datetime import date
    from decimal import Decimal

    from buildowl.modules.contract.schemas import ClaimCreate

    project, contract = actors["project"], actors["contract"]
    await service.record_claim(
        session, actors["editor"], contract.id,
        ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal("250000.00")),
    )  # fmt: skip
    await login(api, "editor@example.com")
    res = await api.get(f"{BASE}/export/claims.xlsx", params={"project_id": str(project.id)})
    rows = _rows(res.content)
    header = rows[0]
    assert "Brüt" in header and "Ödenecek" in header
    listed = (await api.get(f"{BASE}/claims", params={"project_id": str(project.id)})).json()
    payable = listed["items"][0]["payable"]
    assert f"{rows[1][header.index('Ödenecek')]:.2f}" == payable

    await login(api, "pm@example.com")  # contract.read without core.amounts.read
    masked = _rows(
        (
            await api.get(
                f"{BASE}/export/claims.xlsx",
                params={"project_id": str(project.id), "columns": ["contract_number", "gross"]},
            )
        ).content
    )
    assert masked == [["Sözleşme no"], ["1"]]

"""Settings, cost codes, approval rules and module switches (faz-19/03)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, CostCode
from buildowl.core.modules import load_modules
from buildowl.core.parameters import get_decimal_parameters
from buildowl.core.registry import Manifest, ManifestError, Registry, Setting
from buildowl.core.seed import seed
from buildowl.core.settings import CORE_SETTINGS
from tests.db.fixtures import login

pytestmark = pytest.mark.db
ADMIN = "/api/v1/admin"
WEB_I18N = Path(__file__).parents[2] / "apps/web/src/i18n"


def code(response: Any) -> str:
    return response.json()["detail"]["code"]


async def values(api: AsyncClient, project_id: str | None = None) -> dict[str, dict[str, Any]]:
    query = {"project_id": project_id} if project_id else {}
    r = await api.get(f"{ADMIN}/settings", params=query)
    assert r.status_code == 200, r.text
    return {s["key"]: s for s in r.json()}


async def test_settings_inherit(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    pid = str(actors["project"].id)
    await login(api, "admin@example.com")
    put = f"{ADMIN}/settings"
    assert (await values(api))["rate.retention"]["default"] == "0.05"
    assert (await api.put(put, json={"key": "rate.retention", "value": "0.1"})).status_code == 204
    own = {"key": "rate.retention", "value": "0.03", "project_id": pid}
    assert (await api.put(put, json=own)).status_code == 204
    shown = await values(api, pid)
    assert (shown["rate.retention"]["org_value"], shown["rate.retention"]["project_value"]) == (
        "0.1",
        "0.03",
    )
    assert "assistant.enabled" not in shown  # not for one project
    org = actors["project"].org_id
    rates = await get_decimal_parameters(session, org, actors["project"].id, "rate.")
    assert rates["rate.retention"] == Decimal("0.03")
    assert (await api.put(put, json=own | {"value": None})).status_code == 204
    rates = await get_decimal_parameters(session, org, actors["project"].id, "rate.")
    assert rates["rate.retention"] == Decimal("0.1")
    audit = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity == "core_parameter", AuditLog.user_id
                                      == actors["admin"].user_id))  # fmt: skip
    assert "delete" in set(audit)


@pytest.mark.parametrize(
    ("key", "value"),
    [("rate.vat", "20"), ("rate.vat", "NaN"), ("rate.vat", "1e-3"), ("rate.vat", "-0.1"),
     ("rate.vat", ""), ("rate.vat", "0.1234567"), ("assistant.max_rows", "0"),
     ("assistant.max_rows", "2.5"), ("assistant.enabled", "belki"),
     ("supplier.criteria", "Kalite Puanı"), ("supplier.criteria", ""), ("yok.anahtar", "1")],
)  # fmt: skip
async def test_bad_values(api: AsyncClient, actors: dict[str, Any], key: str, value: str) -> None:
    await login(api, "admin@example.com")
    r = await api.put(f"{ADMIN}/settings", json={"key": key, "value": value})
    assert r.status_code == 409 and code(r) == "invalid_setting"


async def test_only_administrators(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "pm@example.com")
    for path in ("settings", "modules", "approval-rules"):
        assert (await api.get(f"{ADMIN}/{path}")).status_code == 403, path
    r = await api.post("/api/v1/cost-codes", json={"code": "X", "name": "Örnek"})
    assert r.status_code == 403


async def test_module_switch(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    off = {"name": "schedule", "enabled": False}
    assert (await api.put(f"{ADMIN}/modules", json=off)).status_code == 204
    states = {m["name"]: m["enabled"] for m in (await api.get(f"{ADMIN}/modules")).json()}
    assert states["schedule"] is False and states["contract"] is True
    assert "schedule" not in (await api.get("/api/v1/shell")).json()["modules"]
    assert "schedule.delay_threshold" not in await values(api)
    assert (await api.put(f"{ADMIN}/modules", json=off | {"enabled": True})).status_code == 204
    assert "schedule" in (await api.get("/api/v1/shell")).json()["modules"]
    assert (await api.put(f"{ADMIN}/modules", json=off | {"name": "yok"})).status_code == 404


async def test_approval_rules(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    path = f"{ADMIN}/approval-rules"
    rules = [
        {"sequence": 1, "role": "approver", "min_amount": None, "max_amount": "1000.00"},
        {"sequence": 1, "role": "admin", "min_amount": "1000.00", "max_amount": None},
    ]
    body = {"doc_type": "contract.claim", "rules": rules}
    assert (await api.put(path, json=body)).status_code == 204
    plans = {p["doc_type"]: p for p in (await api.get(path)).json()}
    assert plans["contract.claim"]["rules"] == rules
    offered = {r["code"] for r in plans["contract.claim"]["roles"]}
    assert "approver" in offered and "viewer" not in offered
    assert plans["procurement.request"]["has_amount"] is False
    for bad in (
        {"doc_type": "yok.belge", "rules": []},
        {"doc_type": "procurement.request", "rules": rules},  # it could never be submitted
        {"doc_type": "contract.claim", "rules": [rules[0], rules[0]]},
        {"doc_type": "contract.claim", "rules": [rules[0] | {"role": "yok"}]},
        {"doc_type": "contract.claim", "rules": [rules[0] | {"min_amount": "2000"}]},
    ):
        r = await api.put(path, json=bad)
        assert r.status_code == 409 and code(r) == "invalid_rules", bad
    assert {p["doc_type"]: p for p in (await api.get(path)).json()} == plans
    assert (await api.put(path, json=body | {"rules": []})).status_code == 204


async def test_cost_codes(api: AsyncClient, session: AsyncSession, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    path = "/api/v1/cost-codes"

    async def add(c: str, parent: str | None = None) -> str:
        r = await api.post(path, json={"code": c, "name": f"Örnek {c}", "parent_id": parent})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    root, other = await add("KOK"), await add("KOK2")
    child = await add("KOK.1", root)
    leaf = await add("KOK.1.1", child)
    assert code(await api.post(path, json={"code": "kok", "name": "x"})) == "duplicate_code"
    assert code(await api.patch(f"{path}/{child}", json={"parent_id": leaf})) == "invalid_parent"
    assert code(await api.patch(f"{path}/{child}", json={"parent_id": None})) == "invalid_parent"
    assert code(await api.patch(f"{path}/{root}", json={"parent_id": other})) == "invalid_parent"
    moved = await api.patch(f"{path}/{child}", json={"parent_id": other, "name": "Örnek yeni"})
    assert (moved.json()["parent_id"], moved.json()["name"]) == (other, "Örnek yeni")
    assert code(await api.delete(f"{path}/{child}")) == "in_use"
    assert (await api.delete(f"{path}/{leaf}")).status_code == 204
    assert (await api.delete(f"{path}/{child}")).status_code == 204


async def test_upgrade_does_not_bring_a_deleted_cost_code_back(session: AsyncSession) -> None:
    load_modules()
    made = await seed(session, org_slug="ayar", org_name="Örnek")
    first = (await session.scalars(select(CostCode).where(CostCode.org_id == made.org.id))).first()
    assert first is not None
    await session.delete(first)
    await session.flush()
    assert (await seed(session, org_slug="ayar", org_name="Örnek")).created == 0


def test_every_setting_and_module_has_a_label() -> None:
    reg = load_modules()
    keys = [f"setting.{s.key}" for s in CORE_SETTINGS]
    keys += [f"setting.{s.key}" for _, s in reg.settings()]
    keys += [m.label_key for m in reg.modules.values()]
    keys += [d.label_key for d in reg.document_types()]
    for lang in ("tr", "en"):
        catalog = json.loads((WEB_I18N / f"{lang}.json").read_text(encoding="utf-8"))
        assert [k for k in keys if k not in catalog] == []


def test_manifest_settings_are_checked() -> None:
    def manifest(name: str, *settings: Setting) -> Manifest:
        return Manifest(name=name, version="0", label_key="x", settings=settings)

    good = Setting("demo.limit", "int", "5")
    reg = Registry()
    reg.register(manifest("demo", good))
    with pytest.raises(ManifestError, match="already registered"):
        reg.register(manifest("other", good))
    for bad in (Setting("limit", "int", "5"), Setting("demo.x", "text", "5"),
                Setting("demo.x", "int", "a"), Setting("demo.x", "rate", "5")):  # fmt: skip
        with pytest.raises(ManifestError):
            Registry().register(manifest("demo", bad))


async def test_a_new_rate_changes_only_later_claims(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    """D-037: stored figures stay, whatever the settings become."""
    base = "/api/v1/contract/contracts"
    await login(api, "editor@example.com")
    body = {
        "project_id": str(actors["project"].id), "number": "ORAN-1", "amount": "250000.00",
        "party_id": str(actors["contract"].party_id),
    }  # fmt: skip
    contract = (await api.post(base, json=body)).json()["id"]

    async def claim(day: str) -> dict[str, Any]:
        r = await api.post(
            f"{base}/{contract}/claims", json={"period_end": day, "gross": "1000.00"}
        )
        assert r.status_code == 201, r.text
        return r.json()["claim"]

    old = await claim("2026-10-31")
    assert old["retention"] == "50.00"
    await login(api, "admin@example.com")
    change = {"key": "rate.retention", "value": "0.1", "project_id": body["project_id"]}
    assert (await api.put(f"{ADMIN}/settings", json=change)).status_code == 204
    await login(api, "editor@example.com")
    assert (await claim("2026-11-30"))["retention"] == "100.00"
    session.expire_all()
    again = (await api.get(f"/api/v1/contract/claims/{old['id']}")).json()["claim"]
    assert (again["retention"], again["payable"]) == ("50.00", old["payable"])

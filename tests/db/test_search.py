"""Record search and the project figures: only what the caller may read."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Party, Project
from buildowl.core.search import fold
from buildowl.core.users import create_user
from buildowl.modules.finance.models import Cheque
from tests.db.approval_fixtures import submitted
from tests.db.fixtures import login

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"


def test_fold_ignores_turkish_letters() -> None:
    assert fold(" İNŞAAT Işık ") == "insaat isik"


async def _records(session: AsyncSession, actors: dict[str, Any]) -> tuple[Project, Project]:
    """A cheque in the actors' project, one in another project, one without a project."""
    here: Project = actors["project"]
    other = Project(org_id=here.org_id, code="P999", name="Diğer proje")
    firm = Party(org_id=here.org_id, name="Örnek İnşaat", tax_no="1234567890")
    session.add_all([other, firm])
    await session.flush()
    session.add_all([
        Cheque(org_id=here.org_id, project_id=project, direction="issued", bank="Örnek Banka",
               cheque_no=number, drawer="Örnek", party_id=firm.id, due_date=date(2027, 1, 1),
               amount=Decimal("987654.32"), status="issued")
        for project, number in ((here.id, "ÇK-1"), (other.id, "ÇK-2"), (None, "ÇK-3"))
    ])  # fmt: skip
    await session.flush()
    return here, other


async def _titles(api: AsyncClient, q: str) -> set[str]:
    got = await api.get("/api/v1/shell/search", params={"q": q})
    assert got.status_code == 200, got.text
    assert "987654" not in got.text  # never an amount
    return {h["title"] for h in got.json()}


async def test_search_keeps_to_permissions(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    here, _ = await _records(session, actors)
    doc = await submitted(session, actors, "1000.00")
    assert doc.number
    await create_user(session, here.org_id, email="money@example.com", display_name="M",
                      password=PASSWORD, project_roles=((here.id, "finance"),))  # fmt: skip
    await create_user(session, here.org_id, email="site@example.com", display_name="S",
                      password=PASSWORD, org_roles=("site",))  # fmt: skip

    await login(api, "admin@example.com")
    assert await _titles(api, "çk-") == {"ÇK-1", "ÇK-2", "ÇK-3"}
    assert await _titles(api, "ck-2") == {"ÇK-2"}
    assert "Örnek İnşaat" in await _titles(api, "ornek ins")
    assert await _titles(api, "12345678") == {"Örnek İnşaat"}
    assert doc.number in await _titles(api, doc.number)
    assert await _titles(api, "ç") == set()  # too short
    assert await _titles(api, "%_") == set()  # not a wildcard

    await login(api, "money@example.com")  # finance in one project
    assert await _titles(api, "çk-") == {"ÇK-1"}
    await login(api, "site@example.com")
    assert await _titles(api, "çk-") == set()
    assert doc.number not in await _titles(api, doc.number)


async def test_project_figures_keep_to_permissions(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    here, other = await _records(session, actors)

    async def figures(project: Project, status: int = 200) -> Any:
        got = await api.get(f"/api/v1/shell/projects/{project.id}/overview")
        assert got.status_code == status, got.text
        return got.json()

    await login(api, "admin@example.com")
    metrics = {m["key"]: m for m in await figures(other)}
    assert metrics["contract.overview.amount"]["value"] == "0.00"
    assert metrics["contract.overview.warnings"] == {
        "key": "contract.overview.warnings", "kind": "count", "value": 0, "alert": False,
    }  # fmt: skip

    await login(api, "pm@example.com")  # a role in one project only
    assert await figures(here)
    await figures(other, 404)

    await create_user(session, here.org_id, email="site@example.com", display_name="S",
                      password=PASSWORD, org_roles=("site",))  # fmt: skip
    await login(api, "site@example.com")  # reads no contracts, budgets or amounts
    assert all(m["key"].startswith("schedule.") for m in await figures(here))

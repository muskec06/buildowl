from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.models import Parameter, Party
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.modules.assistant import service
from buildowl.modules.assistant.service import Masker, Settings, shrink


def test_shrink_cuts_nested_lists_and_says_where() -> None:
    data = {"groups": [{"rows": list(range(5))} for _ in range(4)], "n": 1}
    out, notes = shrink(data, 3)
    assert len(out["groups"]) == 3 and out["groups"][0]["rows"] == [0, 1, 2]
    assert notes == ["groups: 3/4", "groups[0].rows: 3/5", "groups[1].rows: 3/5",
                     "groups[2].rows: 3/5"]  # fmt: skip
    assert shrink([1, 2], 3) == ([1, 2], [])


def test_masker_round_trip_longest_name_first() -> None:
    names = ["Örnek Yapı", "Örnek Yapı Elektrik"] + [f"Örnek Firma {i}" for i in range(10)]
    m = Masker({n: f"Firma-{i + 1}" for i, n in enumerate(names)})
    masked = m.mask({"label": "Örnek Yapı Elektrik", "rows": ["Örnek Yapı borcu"], "n": 5})
    assert masked == {"label": "Firma-2", "rows": ["Firma-1 borcu"], "n": 5}
    assert m.unmask("Firma-12 ve Firma-1 ile Firma-2") == (
        "Örnek Firma 9 ve Örnek Yapı ile Örnek Yapı Elektrik"
    )
    assert Masker().mask("Örnek Yapı") == "Örnek Yapı"


@pytest.mark.db
async def test_settings_masker_and_permission(session: AsyncSession) -> None:
    load_modules()
    org = (await seed(session)).org
    assert await service.load_settings(session, org.id) == Settings()
    session.add_all([
        Parameter(org_id=org.id, key="assistant.enabled", value="1"),
        Parameter(org_id=org.id, key="assistant.max_rows", value="20"),
        Parameter(org_id=org.id, key="assistant.daily_limit_user", value="çok"),
        Party(org_id=org.id, name="Örnek Beton"), Party(org_id=org.id, name="AB"),
        Party(org_id=org.id, name="Örnek Asansör"),
    ])  # fmt: skip
    await session.flush()
    s = await service.load_settings(session, org.id)
    assert (s.enabled, s.max_rows, s.daily_limit_user) == (True, 20, 30)
    m = await service.masker_for(session, org.id)
    assert m.aliases == {"Örnek Asansör": "Firma-1", "Örnek Beton": "Firma-2"}  # "AB" too short

    nobody = ServiceContext(org.id, uuid.uuid4())
    with pytest.raises(PermissionDenied):
        await service.available_tools(session, nobody)
    with pytest.raises(PermissionDenied):
        await service.run_tool(session, nobody, "contract.warnings", {}, settings=s)
    scoped = {uuid.uuid4(): frozenset({"assistant.use"})}
    project_user = ServiceContext(org.id, uuid.uuid4(), project_permissions=scoped)
    assert service.allowed(project_user)

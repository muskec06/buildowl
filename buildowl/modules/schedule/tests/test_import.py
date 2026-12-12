from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.modules.schedule.msproject import ProjectXmlError, parse
from tests.db.fixtures import login

URL = "/api/v1/schedule"
SAMPLE = (Path(__file__).parents[4] / "tests" / "fixtures" / "ornek_is_plani.xml").read_bytes()


def test_parse_sample() -> None:
    plan = parse(SAMPLE)
    assert plan.start == date(2027, 1, 4)
    tasks = {t.code: t for t in plan.tasks if t.code}
    assert [t.code for t in plan.tasks] == ["1", "1.1", "1.2", "1.3", "1.4", ""]
    assert tasks["1"].summary and tasks["1.1"].parent_code == "1"
    assert (tasks["1.1"].duration, tasks["1.2"].duration, tasks["1.4"].duration) == (3, 4, 0)
    assert tasks["1.1"].baseline_finish == date(2027, 1, 5)  # baseline 0 only
    assert tasks["1.3"].name == "Örnek perde duvarı"
    assert plan.tasks[-1].error == "schedule_import_no_code"
    assert [(x.predecessor, x.successor, x.kind, x.lag) for x in plan.links] == [
        ("1.1", "1.2", "FS", 0), ("1.2", "1.3", "SS", 1), ("1.3", "1.4", "FF", 0),
    ]  # fmt: skip
    assert plan.link_errors == [("1.3", "schedule_import_sf_link")]


def test_parse_refuses_other_files() -> None:
    with pytest.raises(ProjectXmlError):
        parse(b"not xml")
    with pytest.raises(ProjectXmlError):
        parse(b"<Other/>")
    bomb = (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]>'
            b'<Project xmlns="http://schemas.microsoft.com/project">&a;</Project>')  # fmt: skip
    with pytest.raises(ProjectXmlError):
        parse(bomb)


@pytest.mark.db
async def test_import_preview_apply_and_again(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    pid = str(actors["project"].id)
    await login(api, "editor@example.com")
    files = {"file": ("ornek.xml", SAMPLE, "application/xml")}

    preview = await api.post(f"{URL}/import", params={"project_id": pid}, files=files)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["dry_run"] is True and body["cycle"] is False
    assert body["counts"] == {"create": 12, "error": 2}  # 5 items + 4 activities + 3 links
    assert (await api.get(f"{URL}/plan", params={"project_id": pid})).json()["activities"] == []

    applied = await api.post(f"{URL}/import", params={"project_id": pid, "dry_run": "false"},
                             files=files)  # fmt: skip
    assert applied.status_code == 200, applied.text
    plan = (await api.get(f"{URL}/plan", params={"project_id": pid})).json()
    acts = {a["code"]: a for a in plan["activities"]}
    assert list(acts) == ["1.1", "1.2", "1.3", "1.4"]
    assert plan["start_date"] == "2027-01-04" and len(plan["dependencies"]) == 3
    assert (acts["1.1"]["planned_start"], acts["1.1"]["planned_finish"]) == (
        "2027-01-04",
        "2027-01-06",
    )
    assert acts["1.2"]["planned_start"] == "2027-01-07"
    assert acts["1.1"]["baseline_finish"] == "2027-01-05"
    items = (await api.get(f"/api/v1/projects/{pid}/work-items")).json()
    by_code = {w["code"]: w for w in items}
    assert by_code["1.1"]["parent_id"] == by_code["1"]["id"]
    assert acts["1.1"]["work_item_id"] == by_code["1.1"]["id"]

    # Same file again: everything matched by code, nothing duplicated.
    again = (await api.post(f"{URL}/import", params={"project_id": pid}, files=files)).json()
    assert again["counts"] == {"update": 9, "unchanged": 3, "error": 2}
    await api.post(f"{URL}/import", params={"project_id": pid, "dry_run": "false"}, files=files)
    plan = (await api.get(f"{URL}/plan", params={"project_id": pid})).json()
    assert len(plan["activities"]) == 4 and len(plan["dependencies"]) == 3

    # A link the file closes into a loop is refused as a whole.
    looped = SAMPLE.replace(
        b"<UID>2</UID><ID>2</ID>",
        b"<UID>2</UID><ID>2</ID><PredecessorLink><PredecessorUID>5</PredecessorUID></PredecessorLink>",
    )
    files = {"file": ("ornek.xml", looped, "application/xml")}
    check = (await api.post(f"{URL}/import", params={"project_id": pid}, files=files)).json()
    assert check["cycle"] is True
    refused = await api.post(f"{URL}/import", params={"project_id": pid, "dry_run": "false"},
                             files=files)  # fmt: skip
    assert refused.json()["detail"]["code"] == "schedule_cycle"

    bad = await api.post(f"{URL}/import", params={"project_id": pid},
                         files={"file": ("x.xml", b"<x/>", "application/xml")})  # fmt: skip
    assert bad.json()["detail"]["code"] == "schedule_import_invalid"

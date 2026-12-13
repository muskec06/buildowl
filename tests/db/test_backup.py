from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.engine import URL

from buildowl.core import backup, files, verify
from buildowl.core.backup import BackupError, create_backup, fingerprints, prune, restore_backup
from buildowl.core.context import ServiceContext
from buildowl.core.db import make_engine, make_sessionmaker
from buildowl.core.modules import load_modules
from buildowl.core.permissions import AMOUNTS_READ, FILES_WRITE
from buildowl.core.seed import seed
from buildowl.core.storage import LocalDiskStore
from buildowl.modules.contract.xlsx_import import import_workbook
from tests.db.fixtures import BASE_URL, _admin, alembic_config

pytestmark = pytest.mark.db

SIMPLE = Path(__file__).resolve().parents[2] / "examples" / "Sozlesme_Takip_Basit_Ornek_Veri.xlsx"


def _db(suffix: str) -> URL:
    return BASE_URL.set(database=f"{BASE_URL.database}_bk_{suffix}")


@pytest.fixture
def databases(test_database: str) -> Iterator[tuple[URL, URL]]:
    del test_database  # PostgreSQL is reachable
    src, dst = _db("src"), _db("dst")
    for url in (src, dst):
        asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        asyncio.run(_admin(f'CREATE DATABASE "{url.database}"'))
    cfg = alembic_config()
    cfg.attributes["database_url"] = src.render_as_string(hide_password=False)
    command.upgrade(cfg, "head")
    yield src, dst
    for url in (src, dst):
        asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))


@pytest.fixture
async def source(databases: tuple[URL, URL], tmp_path: Path) -> AsyncIterator[LocalDiskStore]:
    """Committed sample data and one attachment in the source database."""
    src, _ = databases
    store = LocalDiskStore(tmp_path / "store-src")
    reg = load_modules()
    engine = make_engine(src.render_as_string(hide_password=False))
    async with make_sessionmaker(engine)() as session, session.begin():
        result = await seed(session)
        perms = frozenset(p.name for p in reg.get("contract").permissions)
        ctx = ServiceContext(
            org_id=result.org.id,
            user_id=None,
            org_permissions=perms | {AMOUNTS_READ, FILES_WRITE},
        )
        report = await import_workbook(
            session, ctx, SIMPLE, result.project.id, date(2026, 12, 9), approve=True
        )
        assert report.ok
        await files.upload(
            session, ctx, store, filename="ornek.pdf", data=b"%PDF-1.4 ornek",
            project_id=result.project.id,
        )  # fmt: skip
    await engine.dispose()
    yield store


async def test_backup_restore_round_trip(
    databases: tuple[URL, URL], source: LocalDiskStore, tmp_path: Path
) -> None:
    src, dst = databases
    root = tmp_path / "backups"
    folder = await create_backup(
        root, url=src, store=source, now=datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
    )
    assert folder.name == "buildowl-20261209T100000Z"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["tables"]["contract_contract"][0] == 8
    assert manifest["tables"]["contract_claim"][0] == 50
    assert [f["size"] for f in manifest["files"]] == [len(b"%PDF-1.4 ornek")]

    target = LocalDiskStore(tmp_path / "store-dst")
    assert await restore_backup(folder, url=dst, store=target) == 1
    assert (await fingerprints(dst))[1] == (await fingerprints(src))[1]
    key = manifest["files"][0]["key"]
    assert await target.get(key) == b"%PDF-1.4 ornek"

    with pytest.raises(BackupError, match="not empty"):
        await restore_backup(folder, url=dst, store=target)


async def test_unverified_or_damaged_backups_are_refused(
    databases: tuple[URL, URL], source: LocalDiskStore, tmp_path: Path
) -> None:
    src, dst = databases
    folder = await create_backup(tmp_path / "b", url=src, store=source)
    (folder / "manifest.json").unlink()
    with pytest.raises(BackupError, match="not a verified backup"):
        await restore_backup(folder, url=dst, store=None)

    good = await create_backup(
        tmp_path / "c", url=src, store=source, now=datetime(2026, 12, 9, 11, tzinfo=UTC)
    )
    manifest = json.loads((good / "manifest.json").read_text(encoding="utf-8"))
    manifest["tables"]["contract_claim"][0] = 49  # pretend the dump lost a row
    (good / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(BackupError, match="contract_claim"):
        await restore_backup(good, url=dst, store=None)


def test_prune_keeps_newest_verified(tmp_path: Path) -> None:
    for stamp, verified in (("20261201T000000Z", True), ("20261202T000000Z", True),
                            ("20261203T000000Z", False), ("20261204T000000Z", True)):  # fmt: skip
        folder = tmp_path / f"{backup.PREFIX}{stamp}"
        folder.mkdir()
        if verified:
            (folder / backup.MANIFEST).write_text("{}")
    removed = prune(tmp_path, keep=2)
    assert sorted(p.name[-16:] for p in removed) == ["20261201T000000Z", "20261203T000000Z"]
    assert sorted(p.name[-16:] for p in tmp_path.iterdir()) == [
        "20261202T000000Z",
        "20261204T000000Z",
    ]


async def test_newer_pg_restore_is_refused(
    databases: tuple[URL, URL], monkeypatch: pytest.MonkeyPatch
) -> None:
    src, _ = databases

    async def newer(cmd: object) -> int:
        return 99

    monkeypatch.setattr(backup, "_major", newer)
    with pytest.raises(BackupError, match="pg_restore 99 cannot restore into PostgreSQL 16"):
        await backup.check_client(src)


@pytest.mark.slow
async def test_move_drill_between_two_databases(
    databases: tuple[URL, URL], source: LocalDiskStore, tmp_path: Path
) -> None:
    """docs/TASIMA.md end to end: report on the old server, back up, restore on the new one,
    verify against the backup and the old report; then a lost file and a changed row show."""
    src, dst = databases
    head = (await fingerprints(src))[0]
    old_report = await verify.report(src, source, head)
    assert old_report.ok and old_report.files == 1
    assert old_report.amounts["contract_claim.gross"] != "0.00"
    saved = verify.Report.from_json(old_report.to_json())

    folder = await create_backup(tmp_path / "backups", url=src, store=source)
    target = LocalDiskStore(tmp_path / "store-new")
    assert await restore_backup(folder, url=dst, store=target) == 1

    new = await verify.report(dst, target, head)
    verify.compare(new, folder)
    verify.compare(new, saved)
    assert new.ok, new.mismatches
    assert new.amounts == old_report.amounts

    key = (await backup.referenced_files(dst))[0][0]
    (tmp_path / "store-new" / key).unlink()
    engine = make_engine(dst.render_as_string(hide_password=False))
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE contract_claim SET gross = gross + 1"))
    await engine.dispose()
    broken = verify.compare(await verify.report(dst, target, head), saved)
    assert broken.missing_files == [key]
    assert any(m.startswith("table contract_claim:") for m in broken.mismatches)
    assert any(m.startswith("total contract_claim.gross:") for m in broken.mismatches)
    assert not broken.ok

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from buildowl.core.api.observe import request_id
from buildowl.core.ops import (
    Code,
    Facts,
    Finding,
    Severity,
    Thresholds,
    evaluate,
    latest_backup,
    percent,
)

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def _facts(**kw: object) -> Facts:
    base: dict[str, object] = {
        "now": NOW, "database_ok": True, "storage_ok": True, "revision": "0027", "head": "0027",
        "backup_at": NOW - timedelta(hours=3), "backup_bytes": 10, "errors_24h": 0,
        "disk_free_percent": {"files": Decimal("40.0"), "backups": Decimal("55.5")},
    }  # fmt: skip
    return Facts(**(base | kw))  # type: ignore[arg-type]


def test_healthy_server_has_no_findings() -> None:
    assert evaluate(_facts(), Thresholds()) == []


def test_each_rule() -> None:
    limits = Thresholds()
    assert evaluate(_facts(database_ok=False, revision=None), limits) == [
        Finding(Code.DATABASE_DOWN, Severity.CRITICAL)
    ]
    assert evaluate(_facts(storage_ok=False), limits)[0].code is Code.STORAGE_DOWN
    assert evaluate(_facts(scanner_ok=False), limits) == [
        Finding(Code.SCANNER_DOWN, Severity.CRITICAL)
    ]
    assert evaluate(_facts(revision="0026"), limits)[0].code is Code.MIGRATION_PENDING
    assert evaluate(_facts(backup_at=None), limits) == [
        Finding(Code.BACKUP_MISSING, Severity.CRITICAL)
    ]
    # no backup folder on this server (development): backups are not judged
    assert evaluate(_facts(backup_at=None, backups_watched=False), limits) == []
    stale = evaluate(_facts(backup_at=NOW - timedelta(hours=27)), limits)
    assert stale == [Finding(Code.BACKUP_STALE, Severity.WARNING)]
    older = evaluate(_facts(backup_at=NOW - timedelta(hours=53)), limits)
    assert older == [Finding(Code.BACKUP_STALE, Severity.CRITICAL)]
    disk = evaluate(
        _facts(disk_free_percent={"files": Decimal("9.9"), "backups": Decimal("4")}), limits
    )
    assert disk == [
        Finding(Code.DISK_LOW, Severity.CRITICAL, "backups"),
        Finding(Code.DISK_LOW, Severity.WARNING, "files"),
    ]
    assert evaluate(_facts(errors_24h=21), limits) == [Finding(Code.ERRORS_HIGH, Severity.WARNING)]
    assert evaluate(_facts(errors_24h=21), Thresholds(errors_max_24h=Decimal(50))) == []


def test_critical_findings_come_first() -> None:
    found = evaluate(_facts(errors_24h=99, storage_ok=False), Thresholds())
    assert [f.severity for f in found] == [Severity.CRITICAL, Severity.WARNING]


def test_percent_rounds_half_up() -> None:
    assert percent(1, 3) == Decimal("33.3")
    assert percent(1, 8) == Decimal("12.5")
    assert percent(5, 0) == Decimal(0)


def test_latest_backup_skips_unfinished(tmp_path: Path) -> None:
    assert latest_backup(tmp_path / "none") is None
    good = tmp_path / "buildowl-20261212T020000Z"
    good.mkdir()
    (good / "db.dump").write_bytes(b"x" * 100)
    manifest = {"created_at": "2026-12-12T02:00:00+00:00", "files": [{"size": 23}]}
    (good / "manifest.json").write_text(json.dumps(manifest))
    (tmp_path / "buildowl-20261213T020000Z").mkdir()  # newer but unfinished: no manifest
    assert latest_backup(tmp_path) == (datetime(2026, 12, 12, 2, 0, tzinfo=UTC), 123)


def test_request_id_accepts_only_safe_values() -> None:
    assert request_id("abc-123_x.y") == "abc-123_x.y"
    assert len(request_id("bad id\nInjected: 1")) == 32
    assert len(request_id(None)) == 32

"""Operations checks (D-129): facts about the running server and the rules that judge them.

`evaluate` is pure (facts + thresholds -> findings); `collect` gathers the facts: database,
file store, migration revision, the newest verified backup, free disk, 5xx answers of the
last 24 hours. `buildowl ops-check` and `/api/v1/admin/status` share both. `alert` notifies
the users who may read the system status, once a day per set of findings.
"""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from pathlib import Path

from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import antivirus, config
from buildowl.core.backup import DUMP, MANIFEST, PREFIX
from buildowl.core.db import utcnow
from buildowl.core.models import (
    Notification,
    Org,
    Parameter,
    RequestError,
    RolePermission,
    User,
    UserRole,
)
from buildowl.core.permissions import SYSTEM_READ
from buildowl.core.storage import ObjectNotFound, ObjectStore

OPS_ALERT = "ops.alert"  # = notifications.OPS_ALERT
ERROR_WINDOW = timedelta(hours=24)
ERROR_RETENTION = timedelta(days=30)
ALERT_EVERY = timedelta(hours=24)


class Severity(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"


class Code(StrEnum):
    DATABASE_DOWN = "database_down"
    STORAGE_DOWN = "storage_down"
    SCANNER_DOWN = "scanner_down"
    MIGRATION_PENDING = "migration_pending"
    BACKUP_MISSING = "backup_missing"
    BACKUP_STALE = "backup_stale"
    DISK_LOW = "disk_low"
    ERRORS_HIGH = "errors_high"


@dataclass(frozen=True, slots=True)
class Finding:
    code: Code
    severity: Severity
    subject: str = ""  # e.g. which disk ("files" / "backups")


@dataclass(frozen=True, slots=True)
class Thresholds:
    """Parameters `ops.backup_max_age_hours`, `ops.disk_min_free_percent`,
    `ops.errors_max_24h` (org level) override these defaults."""

    backup_max_age_hours: Decimal = Decimal(26)
    disk_min_free_percent: Decimal = Decimal(10)
    errors_max_24h: Decimal = Decimal(20)


@dataclass(frozen=True, slots=True)
class Facts:
    now: datetime
    database_ok: bool
    storage_ok: bool
    scanner_ok: bool = True  # also when virus scanning is off
    revision: str | None = None
    head: str | None = None
    backup_at: datetime | None = None
    backup_bytes: int | None = None
    backups_watched: bool = True  # False: no backup folder on this server (development)
    disk_free_percent: dict[str, Decimal] = field(default_factory=dict[str, Decimal])
    errors_24h: int | None = None


def percent(free: int, total: int) -> Decimal:
    if total <= 0:
        return Decimal(0)
    return (Decimal(free) * 100 / Decimal(total)).quantize(Decimal("0.1"), ROUND_HALF_UP)


def evaluate(facts: Facts, limits: Thresholds) -> list[Finding]:
    """Findings, critical first; empty when all is well."""
    found: list[Finding] = []
    if not facts.database_ok:
        found.append(Finding(Code.DATABASE_DOWN, Severity.CRITICAL))
    if not facts.storage_ok:
        found.append(Finding(Code.STORAGE_DOWN, Severity.CRITICAL))
    if not facts.scanner_ok:  # no file is accepted until it answers
        found.append(Finding(Code.SCANNER_DOWN, Severity.CRITICAL))
    if facts.database_ok and facts.head is not None and facts.revision != facts.head:
        found.append(Finding(Code.MIGRATION_PENDING, Severity.CRITICAL))
    for subject, free in sorted(facts.disk_free_percent.items()):
        if free < limits.disk_min_free_percent:
            severity = (
                Severity.CRITICAL if free < limits.disk_min_free_percent / 2 else Severity.WARNING
            )
            found.append(Finding(Code.DISK_LOW, severity, subject))
    if facts.backups_watched:
        if facts.backup_at is None:
            found.append(Finding(Code.BACKUP_MISSING, Severity.CRITICAL))
        else:
            age = Decimal((facts.now - facts.backup_at).total_seconds()) / 3600
            if age > limits.backup_max_age_hours:
                severity = (
                    Severity.CRITICAL if age > 2 * limits.backup_max_age_hours else Severity.WARNING
                )
                found.append(Finding(Code.BACKUP_STALE, severity))
    if facts.errors_24h is not None and facts.errors_24h > limits.errors_max_24h:
        found.append(Finding(Code.ERRORS_HIGH, Severity.WARNING))
    return sorted(found, key=lambda f: f.severity != Severity.CRITICAL)


# --- facts -------------------------------------------------------------------------------


def migration_head() -> str | None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(Config(str(config.alembic_ini()))).get_current_head()


def latest_backup(root: Path) -> tuple[datetime, int] | None:
    """Newest verified backup (a folder with a manifest): when and how big (dump + files)."""
    if not root.is_dir():
        return None
    for folder in sorted(root.glob(f"{PREFIX}*"), reverse=True):
        manifest = folder / MANIFEST
        if not manifest.is_file():
            continue  # unfinished or failed
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            at = datetime.fromisoformat(data["created_at"])
        except (ValueError, KeyError):
            continue
        dump = folder / DUMP
        size = (dump.stat().st_size if dump.is_file() else 0) + sum(
            int(f.get("size", 0)) for f in data.get("files", [])
        )
        return at.astimezone(UTC), size
    return None


def _disks() -> dict[str, Path]:
    paths: dict[str, Path] = {}
    if config.storage_backend() == "local":
        paths["files"] = config.storage_path()
    paths["backups"] = config.backup_path()
    return {k: p for k, p in paths.items() if p.exists()}


async def collect(session: AsyncSession, store: ObjectStore, now: datetime | None = None) -> Facts:
    moment = now or utcnow()
    try:
        await store.get("ops-probe")  # a read tells a missing bucket from a missing object
        storage_ok = True
    except ObjectNotFound:
        storage_ok = True
    except Exception:  # any backend failure means "down"
        storage_ok = False
    scanner_ok = await antivirus.available()
    disk = {
        name: percent(usage.free, usage.total)
        for name, usage in ((n, shutil.disk_usage(p)) for n, p in _disks().items())
    }
    backup_root = config.backup_path()
    latest = latest_backup(backup_root)
    base = Facts(
        now=moment, database_ok=False, storage_ok=storage_ok, scanner_ok=scanner_ok,
        disk_free_percent=disk,
        backup_at=latest[0] if latest else None, backup_bytes=latest[1] if latest else None,
        backups_watched=backup_root.is_dir(),
    )  # fmt: skip
    try:
        revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
        errors = await session.scalar(
            select(func.count())
            .select_from(RequestError)
            .where(RequestError.at >= moment - ERROR_WINDOW)
        )
    except Exception:
        return base
    return Facts(
        now=moment, database_ok=True, storage_ok=storage_ok, scanner_ok=scanner_ok,
        revision=revision,
        head=migration_head(), backup_at=base.backup_at, backup_bytes=base.backup_bytes,
        backups_watched=base.backups_watched, disk_free_percent=disk, errors_24h=int(errors or 0),
    )  # fmt: skip


async def thresholds(session: AsyncSession) -> Thresholds:
    """Org-level `ops.*` parameters of the (single) org; defaults otherwise."""
    rows = await session.execute(
        select(Parameter.key, Parameter.value).where(
            Parameter.key.startswith("ops."), Parameter.project_id.is_(None)
        )
    )
    values: dict[str, Decimal] = {}
    for key, value in rows:
        try:
            values[key.removeprefix("ops.")] = Decimal(value)
        except ArithmeticError:
            continue
    known = {k: v for k, v in values.items() if k in Thresholds.__dataclass_fields__}
    return Thresholds(**known)


# --- 5xx bookkeeping ---------------------------------------------------------------------


async def record_error(
    session: AsyncSession, method: str, path: str, status: int, request_id: str
) -> None:
    await session.execute(
        insert(RequestError).values(
            at=utcnow(),
            method=method[:10],
            path=path[:200],
            status=status,
            request_id=request_id[:64],
        )
    )


async def prune_errors(session: AsyncSession, now: datetime | None = None) -> None:
    cutoff = (now or utcnow()) - ERROR_RETENTION
    await session.execute(delete(RequestError).where(RequestError.at < cutoff))


# --- alerts ------------------------------------------------------------------------------


async def _watchers(session: AsyncSession, org_id: uuid.UUID) -> list[uuid.UUID]:
    rows = await session.scalars(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(RolePermission, RolePermission.role_id == UserRole.role_id)
        .where(User.org_id == org_id, User.is_active, RolePermission.permission == SYSTEM_READ)
        .distinct()
    )
    return list(rows)


def signature(findings: list[Finding]) -> str:
    return ",".join(sorted(f"{f.code}:{f.subject}" if f.subject else str(f.code) for f in findings))


async def alert(session: AsyncSession, findings: list[Finding], now: datetime | None = None) -> int:
    """In-app notice (and any other channel) to every system watcher of every org; the same
    set of findings is not repeated within a day. Returns how many notices went out."""
    from buildowl.core import notifications

    if not findings:
        return 0
    moment = now or utcnow()
    codes = signature(findings)
    sent = 0
    for org_id in await session.scalars(select(Org.id)):
        recent = await session.scalar(
            select(Notification.id).where(
                Notification.org_id == org_id, Notification.kind == OPS_ALERT,
                Notification.created_at >= moment - ALERT_EVERY,
                Notification.params["codes"].as_string() == codes,
            ).limit(1)
        )  # fmt: skip
        if recent is not None:
            continue
        users = await _watchers(session, org_id)
        params = {"codes": codes, "count": len(findings)}
        sent += len(await notifications.notify(session, org_id, users, OPS_ALERT, params=params))
    return sent


async def check(
    session: AsyncSession, store: ObjectStore, *, notify: bool = False
) -> list[Finding]:
    """`buildowl ops-check`: evaluate, prune old 5xx rows, optionally alert; commits."""
    facts = await collect(session, store)
    if not facts.database_ok:
        return evaluate(facts, Thresholds())
    findings = evaluate(facts, await thresholds(session))
    await prune_errors(session, facts.now)
    if notify:
        await alert(session, findings, facts.now)
    await session.commit()
    return findings

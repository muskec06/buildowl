"""/api/v1/admin: server status for administrators (ops, D-129)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from buildowl.core import config, ops
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.context import require

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


class FindingOut(BaseModel):
    code: str
    severity: str
    subject: str


class SystemStatusOut(BaseModel):
    version: str
    checked_at: datetime
    database_ok: bool
    storage_ok: bool
    revision: str | None
    head: str | None
    backup_at: datetime | None
    backup_bytes: int | None
    backups_watched: bool
    disk_free_percent: dict[str, Decimal]
    errors_24h: int | None
    thresholds: dict[str, Decimal]
    findings: list[FindingOut]


@router.get("/status")
async def system_status(request: Request, session: SessionDep, ctx: ContextDep) -> SystemStatusOut:
    require(ctx, ops.SYSTEM_READ)
    facts = await ops.collect(session, request.app.state.store)
    limits = await ops.thresholds(session)
    findings = ops.evaluate(facts, limits)
    return SystemStatusOut(
        version=config.version(), checked_at=facts.now, database_ok=facts.database_ok,
        storage_ok=facts.storage_ok, revision=facts.revision, head=facts.head,
        backup_at=facts.backup_at, backup_bytes=facts.backup_bytes,
        backups_watched=facts.backups_watched, disk_free_percent=facts.disk_free_percent,
        errors_24h=facts.errors_24h,
        thresholds={k: getattr(limits, k) for k in limits.__dataclass_fields__},
        findings=[
            FindingOut(code=f.code, severity=f.severity, subject=f.subject) for f in findings
        ],
    )  # fmt: skip

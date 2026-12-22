"""Idempotent seed data: one org, one project, base roles, units (cost code roots), rates."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.claim import (
    DEFAULT_OVERHEAD_RATE,
    DEFAULT_RETENTION_RATE,
    DEFAULT_STAMP_RATE,
    DEFAULT_VAT_RATE,
    DEFAULT_WITHHOLDING_RATE,
)
from buildowl.core.models import CostCode, Org, OrgModule, Parameter, Project, Role, RolePermission
from buildowl.core.permissions import CORE_PERMISSIONS
from buildowl.core.registry import Registry, registry

ROLE_NAMES: tuple[tuple[str, str], ...] = (
    ("viewer", "Görüntüleyici"),
    ("editor", "Düzenleyici"),
    ("approver", "Onaylayıcı"),
    ("finance", "Finans"),
    ("purchasing", "Satınalma"),
    ("site", "Şantiye"),
    ("admin", "Yönetici"),
)
UNITS: tuple[tuple[str, str], ...] = (("INS", "İnşaat"), ("MEK", "Mekanik"), ("ELK", "Elektrik"))
DEFAULT_RATES: dict[str, str] = {
    "rate.retention": str(DEFAULT_RETENTION_RATE),
    "rate.overhead": str(DEFAULT_OVERHEAD_RATE),
    "rate.vat": str(DEFAULT_VAT_RATE),
    "rate.withholding": str(DEFAULT_WITHHOLDING_RATE),
    "rate.stamp": str(DEFAULT_STAMP_RATE),
}


@dataclass(frozen=True)
class SeedResult:
    org: Org
    project: Project
    created: int


async def seed(
    session: AsyncSession,
    *,
    org_slug: str = "default",
    org_name: str = "Örnek Kuruluş",
    project_code: str = "P001",
    project_name: str = "Örnek Proje",
    reg: Registry = registry,
) -> SeedResult:
    created = 0

    org = await session.scalar(select(Org).where(Org.slug == org_slug))
    if org is None:
        org = Org(slug=org_slug, name=org_name)
        session.add(org)
        await session.flush()
        created += 1

    project = await session.scalar(
        select(Project).where(Project.org_id == org.id, Project.code == project_code)
    )
    if project is None:
        project = Project(org_id=org.id, code=project_code, name=project_name)
        session.add(project)
        created += 1

    roles = {r.code: r for r in await session.scalars(select(Role).where(Role.org_id == org.id))}
    for code, name in ROLE_NAMES:
        if code not in roles:
            roles[code] = Role(org_id=org.id, code=code, name=name)
            session.add(roles[code])
            created += 1
    await session.flush()

    # Default grants and module switches come from manifests of registered modules.
    grants = reg.default_grants()
    for permission in CORE_PERMISSIONS:
        for role_code in permission.roles:
            grants[role_code].add(permission.name)
    for code, permissions in grants.items():
        role = roles[code]
        have = set(
            await session.scalars(
                select(RolePermission.permission).where(RolePermission.role_id == role.id)
            )
        )
        for perm in sorted(permissions - have):
            session.add(RolePermission(role_id=role.id, permission=perm))
            created += 1
    switched = set(
        await session.scalars(select(OrgModule.module).where(OrgModule.org_id == org.id))
    )
    for name in sorted(set(reg.modules) - switched):
        session.add(OrgModule(org_id=org.id, module=name, enabled=True))
        created += 1

    # Only a new organization: a cost code the administrator deleted stays deleted.
    codes = set(await session.scalars(select(CostCode.code).where(CostCode.org_id == org.id)))
    for order, (code, name) in enumerate(UNITS):
        if not codes:
            session.add(CostCode(org_id=org.id, code=code, name=name, sort_order=order))
            created += 1

    keys = set(
        await session.scalars(
            select(Parameter.key).where(Parameter.org_id == org.id, Parameter.project_id.is_(None))
        )
    )
    for key, value in DEFAULT_RATES.items():
        if key not in keys:
            session.add(Parameter(org_id=org.id, project_id=None, key=key, value=value))
            created += 1

    await session.flush()
    return SeedResult(org=org, project=project, created=created)

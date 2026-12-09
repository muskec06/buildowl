"""Service context and the single permission check (permission + project scope).

Faz 1 (01-kimlik-rol) fills the context from the login session; services only call `require`.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field

from buildowl.core.audit import acting_as


class PermissionDenied(PermissionError):
    pass


class NotFound(LookupError):
    pass


class Conflict(Exception):
    """A business rule refuses the request (HTTP 409 with `code`); modules subclass it."""

    code = "conflict"


@dataclass(frozen=True, slots=True)
class ServiceContext:
    """Who is acting, in which org. `org_permissions` apply to every project of the org;
    `project_permissions` only to the listed project."""

    org_id: uuid.UUID
    user_id: uuid.UUID | None = None
    org_permissions: frozenset[str] = frozenset()
    project_permissions: dict[uuid.UUID, frozenset[str]] = field(
        default_factory=dict[uuid.UUID, frozenset[str]]
    )

    def can(self, permission: str, project_id: uuid.UUID | None = None) -> bool:
        if permission in self.org_permissions:
            return True
        if project_id is None:
            return False
        return permission in self.project_permissions.get(project_id, frozenset())

    def __or__(self, other: ServiceContext) -> ServiceContext:
        """Union of permissions (same org and user as self); for tests and system jobs."""
        projects = dict(self.project_permissions)
        for pid, perms in other.project_permissions.items():
            projects[pid] = projects.get(pid, frozenset()) | perms
        return ServiceContext(
            org_id=self.org_id,
            user_id=self.user_id,
            org_permissions=self.org_permissions | other.org_permissions,
            project_permissions=projects,
        )

    @contextmanager
    def acting(self) -> Generator[None]:
        """Attribute audit log rows written inside the block to this user."""
        with acting_as(self.user_id):
            yield


def require(ctx: ServiceContext, permission: str, project_id: uuid.UUID | None = None) -> None:
    if not ctx.can(permission, project_id):
        raise PermissionDenied(
            f"{permission} required" + (f" on {project_id}" if project_id else "")
        )


def check_org(ctx: ServiceContext, org_id: uuid.UUID) -> None:
    """A record from another org is reported as missing (no existence leak)."""
    if org_id != ctx.org_id:
        raise NotFound("record not found")

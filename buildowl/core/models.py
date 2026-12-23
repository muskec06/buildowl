"""Core (platform) tables. Table names are prefixed `core_`; modules use `<module>_`."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from buildowl.core.db import Base, IdMixin, OrgScoped, TimestampMixin, utcnow

JSONType = JSON().with_variant(JSONB(), "postgresql")


class Org(IdMixin, TimestampMixin, Base):
    __tablename__ = "core_org"

    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    locale: Mapped[str] = mapped_column(String(10), default="tr-TR", server_default="tr-TR")
    timezone: Mapped[str] = mapped_column(
        String(64), default="Europe/Istanbul", server_default="Europe/Istanbul"
    )


class Project(OrgScoped, Base):
    __tablename__ = "core_project"
    __table_args__ = (UniqueConstraint("org_id", "code"),)

    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class User(OrgScoped, Base):
    __tablename__ = "core_user"
    __table_args__ = (Index("uq_core_user_email_lower", func.lower(text("email")), unique=True),)

    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str] = mapped_column(String(200))
    locale: Mapped[str | None] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Credentials: `info={"secret": True}` columns are redacted in the audit log.
    password_hash: Mapped[str | None] = mapped_column(String(255), info={"secret": True})
    # sealed (core/auth/secretbox.py)
    totp_secret: Mapped[str | None] = mapped_column(String(255), info={"secret": True})
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    failed_logins: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    locked_until: Mapped[datetime | None]
    last_login_at: Mapped[datetime | None]
    # Incremented on logout-everywhere / password change: older session tokens stop working.
    token_version: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    # The password came from an administrator: nothing else works until the user replaces it.
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    reset_requested_at: Mapped[datetime | None]  # last "forgot my password" mail (throttle)


class Role(OrgScoped, Base):
    """A role is a set of permission names; permission names are declared in module manifests."""

    __tablename__ = "core_role"
    __table_args__ = (UniqueConstraint("org_id", "code"),)

    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))


class RolePermission(Base):
    __tablename__ = "core_role_permission"

    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_role.id", ondelete="CASCADE"), primary_key=True
    )
    permission: Mapped[str] = mapped_column(String(128), primary_key=True)


class UserRole(OrgScoped, Base):
    """Org-wide role assignment."""

    __tablename__ = "core_user_role"
    __table_args__ = (UniqueConstraint("user_id", "role_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_role.id", ondelete="CASCADE"))


class ProjectMember(OrgScoped, Base):
    """Project-scoped role assignment; a user may hold different roles in different projects."""

    __tablename__ = "core_project_member"
    __table_args__ = (UniqueConstraint("project_id", "user_id", "role_id"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_user.id", ondelete="CASCADE"), index=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_role.id", ondelete="CASCADE"))


class Parameter(OrgScoped, Base):
    """Key/value settings at org level (project_id NULL) or project level; values are text."""

    __tablename__ = "core_parameter"
    __table_args__ = (
        UniqueConstraint("org_id", "project_id", "key", postgresql_nulls_not_distinct=True),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_project.id", ondelete="CASCADE")
    )
    key: Mapped[str] = mapped_column(String(128))
    value: Mapped[str] = mapped_column(Text)


class Party(OrgScoped, Base):
    """Company card: subcontractor, supplier, cheque counterparty — roles are tags."""

    __tablename__ = "core_party"

    name: Mapped[str] = mapped_column(String(300))
    tax_no: Mapped[str | None] = mapped_column(String(20))
    roles: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), default=list, server_default=text("'{}'")
    )
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(320))
    address: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)


class CostCode(OrgScoped, Base):
    """Cost type tree (İnşaat / Mekanik / Elektrik / Genel gider ...); roots are the 'units'."""

    __tablename__ = "core_cost_code"
    __table_args__ = (UniqueConstraint("org_id", "code"),)

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(200))
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))


class Location(OrgScoped, Base):
    """Block / floor / section tree within a project."""

    __tablename__ = "core_location"
    __table_args__ = (UniqueConstraint("project_id", "code"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="CASCADE"), index=True
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_location.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str | None] = mapped_column(String(32))
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))


class WorkItem(OrgScoped, Base):
    """Work item linking schedule, progress, photos, cost and contract lines."""

    __tablename__ = "core_work_item"
    __table_args__ = (UniqueConstraint("project_id", "code"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_project.id", ondelete="CASCADE"), index=True
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_work_item.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(300))
    unit: Mapped[str | None] = mapped_column(String(16))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 3))
    weight: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    cost_code_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_cost_code.id", ondelete="RESTRICT")
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_location.id", ondelete="RESTRICT")
    )


class RecoveryCode(OrgScoped, Base):
    """Signs its user in once when the phone is lost (core/auth/second_factor.py)."""

    __tablename__ = "core_recovery_code"
    __table_args__ = (UniqueConstraint("user_id", "digest"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    digest: Mapped[str] = mapped_column(String(64), info={"secret": True})
    used_at: Mapped[datetime | None]


class AuditLog(Base):
    """Append-only (UPDATE/DELETE blocked by a database trigger)."""

    __tablename__ = "core_audit_log"
    __table_args__ = (
        Index("ix_core_audit_log_entity", "entity", "entity_id"),
        # The log screen: newest first, of one person or one record type.
        Index("ix_core_audit_log_at", "org_id", "at", "id"),
        Index("ix_core_audit_log_user", "org_id", "user_id", "at", "id"),
        Index("ix_core_audit_log_type", "org_id", "entity", "at", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    org_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(16))
    entity: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str] = mapped_column(String(64))
    changes: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())


class OrgModule(Base):
    """Per-org module switch; a disabled module's menu, endpoints and handlers are hidden."""

    __tablename__ = "core_org_module"

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_org.id", ondelete="CASCADE"), primary_key=True
    )
    module: Mapped[str] = mapped_column(String(32), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class Document(OrgScoped, Base):
    """Status, number and tags of one module record (`entity_id` in the type's table)."""

    __tablename__ = "core_document"
    __table_args__ = (
        UniqueConstraint("doc_type", "entity_id"),
        UniqueConstraint("org_id", "number"),
        Index("ix_core_document_type_status", "org_id", "doc_type", "status"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    doc_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    number: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft")
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), default=list, server_default=text("'{}'")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    submitted_at: Mapped[datetime | None]
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    approved_at: Mapped[datetime | None]
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cancelled_at: Mapped[datetime | None]
    status_note: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))  # approval amount at submit
    approval_round: Mapped[int] = mapped_column(default=0, server_default="0")


class NumberSeries(Base):
    """Last issued number per org, prefix and year; incremented atomically (upsert)."""

    __tablename__ = "core_number_series"

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_org.id", ondelete="CASCADE"), primary_key=True
    )
    prefix: Mapped[str] = mapped_column(String(8), primary_key=True)
    year: Mapped[int] = mapped_column(primary_key=True)
    last_value: Mapped[int] = mapped_column(default=0)


class DocumentComment(OrgScoped, Base):
    __tablename__ = "core_document_comment"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_document.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    body: Mapped[str] = mapped_column(Text)


class DocumentLink(OrgScoped, Base):
    """Directed link between documents: e.g. new claim --replaces--> cancelled claim,
    order --derived_from--> request, payment --pays--> claim."""

    __tablename__ = "core_document_link"
    __table_args__ = (UniqueConstraint("source_id", "target_id", "kind"),)

    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_document.id", ondelete="CASCADE"), index=True
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_document.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(32))


class Attachment(OrgScoped, Base):
    """A file attached to a document, to a module record (`entity`, `entity_id`; D-109) or,
    with neither, to a project.

    Bytes live in the object store under a content-addressed key; the same content is stored
    once per org and attached once per target (sha256)."""

    __tablename__ = "core_attachment"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "project_id",
            "document_id",
            "entity",
            "entity_id",
            "sha256",
            postgresql_nulls_not_distinct=True,
            name="uq_core_attachment_target_sha256",
        ),
        CheckConstraint(
            "(entity IS NULL) = (entity_id IS NULL) AND (entity IS NULL OR document_id IS NULL)",
            name="one_target",
        ),
        Index("ix_core_attachment_org_sha", "org_id", "sha256"),
        Index("ix_core_attachment_entity", "entity", "entity_id"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_project.id", ondelete="RESTRICT"), index=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_document.id", ondelete="RESTRICT"), index=True
    )
    entity: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[uuid.UUID | None]
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(200))
    thumbnail_key: Mapped[str | None] = mapped_column(String(200))
    width: Mapped[int | None]
    height: Mapped[int | None]
    taken_at: Mapped[datetime | None]
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class ApprovalRule(OrgScoped, Base):
    """One approval step of a document type, required when the document amount is in range.

    A rule applies when `min_amount < amount <= max_amount` (NULL = unbounded). Rules with the
    same `sequence` form one step any of their roles can decide; steps run in sequence order."""

    __tablename__ = "core_approval_rule"
    __table_args__ = (
        UniqueConstraint("org_id", "doc_type", "sequence", "role_id"),
        CheckConstraint("sequence > 0", name="sequence_positive"),
        CheckConstraint(
            "min_amount IS NULL OR max_amount IS NULL OR min_amount < max_amount",
            name="amount_range",
        ),
    )

    doc_type: Mapped[str] = mapped_column(String(64))
    sequence: Mapped[int]
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_role.id", ondelete="RESTRICT"))
    min_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    max_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))


class ApprovalStep(OrgScoped, Base):
    """A step of one submission (`round`) of a document, planned from the rules at submit.

    `role_ids` empty = any holder of the type's approve permission."""

    __tablename__ = "core_approval_step"
    __table_args__ = (UniqueConstraint("document_id", "round", "sequence"),)

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_document.id", ondelete="RESTRICT"), index=True
    )
    round: Mapped[int]
    sequence: Mapped[int]
    role_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # The approver a deputy decided for (core/delegations.py); empty: in their own right.
    on_behalf_of: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    decided_at: Mapped[datetime | None]
    note: Mapped[str | None] = mapped_column(Text)


class ApprovalDelegation(OrgScoped, Base):
    """`delegate_id` decides approval steps for `user_id` from `starts_on` to `ends_on`
    (org days, both included) unless ended earlier."""

    __tablename__ = "core_approval_delegation"
    __table_args__ = (
        CheckConstraint("starts_on <= ends_on", name="dates"),
        CheckConstraint("user_id <> delegate_id", name="two_people"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_user.id", ondelete="RESTRICT"), index=True
    )
    delegate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("core_user.id", ondelete="RESTRICT"), index=True
    )
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    note: Mapped[str | None] = mapped_column(String(500))
    ended_at: Mapped[datetime | None]


class Notification(OrgScoped, Base):
    """In-app notification. Text comes from i18n: `kind` is the key, `params` its values."""

    __tablename__ = "core_notification"
    __table_args__ = (
        Index("ix_core_notification_user_updated", "user_id", "updated_at", "id"),
        Index("ix_core_notification_unread", "user_id", postgresql_where=text("read_at IS NULL")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(64))
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("core_document.id", ondelete="CASCADE")
    )
    params: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    read_at: Mapped[datetime | None]


class NotificationPreference(OrgScoped, Base):
    """Per user, kind and channel opt-out (no row = enabled)."""

    __tablename__ = "core_notification_preference"
    __table_args__ = (UniqueConstraint("user_id", "kind", "channel"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(64))
    channel: Mapped[str] = mapped_column(String(32))
    enabled: Mapped[bool] = mapped_column(Boolean)


class ReminderSent(OrgScoped, Base):
    """A due date already announced (core/reminders.py); a changed date is announced again."""

    __tablename__ = "core_reminder"
    __table_args__ = (UniqueConstraint("org_id", "entity_id", "code", "stage", "due"),)

    code: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    stage: Mapped[str] = mapped_column(String(8))  # soon | late
    due: Mapped[date]


class PushDevice(OrgScoped, Base):
    """A phone that receives push notifications for a user (D-140). A token belongs to one
    user: registering it again moves it (shared phone, new login)."""

    __tablename__ = "core_push_device"
    __table_args__ = (UniqueConstraint("token"), Index("ix_core_push_device_user", "user_id"))

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    platform: Mapped[str] = mapped_column(String(16))  # android | ios
    token: Mapped[str] = mapped_column(String(512), info={"secret": True})
    last_seen_at: Mapped[datetime] = mapped_column(default=utcnow)


class IdempotencyRecord(OrgScoped, Base):
    """Stored response of a write request sent with an `Idempotency-Key` header."""

    __tablename__ = "core_idempotency"
    __table_args__ = (UniqueConstraint("user_id", "key"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(128))
    method: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(String(300))
    request_hash: Mapped[str] = mapped_column(String(64))
    status_code: Mapped[int]
    response: Mapped[Any] = mapped_column(JSONType)


class SavedView(OrgScoped, Base):
    """A user's named list view (filters, sort, columns, density) for one list key."""

    __tablename__ = "core_saved_view"
    __table_args__ = (UniqueConstraint("user_id", "list_key", "name"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("core_user.id", ondelete="CASCADE"))
    list_key: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    state: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)


class RequestError(Base):
    """A 5xx answer (ops, D-129): written best-effort with a plain INSERT (not audited),
    counted by `buildowl ops-check`, pruned after 30 days. No request body, no personal data."""

    __tablename__ = "core_request_error"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(index=True)
    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(String(200))
    status: Mapped[int]
    request_id: Mapped[str] = mapped_column(String(64))

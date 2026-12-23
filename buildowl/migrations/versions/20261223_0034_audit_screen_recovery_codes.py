"""audit log indexes for its screen; single-use recovery codes

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-23 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LOG = "core_audit_log"
CODES = "core_recovery_code"


def upgrade() -> None:
    op.create_index("ix_core_audit_log_at", LOG, ["org_id", "at", "id"])
    op.create_index("ix_core_audit_log_user", LOG, ["org_id", "user_id", "at", "id"])
    op.create_index("ix_core_audit_log_type", LOG, ["org_id", "entity", "at", "id"])
    op.drop_index("ix_core_audit_log_org_id", table_name=LOG)  # covered by the first one
    now = sa.text("now()")
    op.create_table(
        CODES,
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.ForeignKeyConstraint(
            ["org_id"], ["core_org.id"], name=op.f(f"fk_{CODES}_org_id_core_org"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["core_user.id"], name=op.f(f"fk_{CODES}_user_id_core_user"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{CODES}")),
        sa.UniqueConstraint("user_id", "digest", name=op.f(f"uq_{CODES}_user_id_digest")),
    )  # fmt: skip
    op.create_index(op.f(f"ix_{CODES}_org_id"), CODES, ["org_id"])


def downgrade() -> None:
    op.drop_table(CODES)
    op.create_index("ix_core_audit_log_org_id", LOG, ["org_id"])
    for name in ("type", "user", "at"):
        op.drop_index(f"ix_core_audit_log_{name}", table_name=LOG)

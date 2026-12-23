"""reminders: due dates already announced (core/reminders.py)

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-23 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    now = sa.text("now()")
    op.create_table(
        "core_reminder",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.String(length=8), nullable=False),
        sa.Column("due", sa.Date(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["core_org.id"],
            name=op.f("fk_core_reminder_org_id_core_org"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_core_reminder")),
        sa.UniqueConstraint(
            "org_id", "entity_id", "code", "stage", "due", name=op.f("uq_core_reminder_org_id")
        ),
    )
    op.create_index(op.f("ix_core_reminder_org_id"), "core_reminder", ["org_id"])


def downgrade() -> None:
    op.drop_table("core_reminder")

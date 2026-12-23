"""approval delegation: deputies, and on whose behalf a step was decided

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-23 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "core_approval_delegation"


def upgrade() -> None:
    op.add_column("core_approval_step", sa.Column("on_behalf_of", sa.Uuid(), nullable=True))
    now = sa.text("now()")
    op.create_table(
        TABLE,
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("delegate_id", sa.Uuid(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.CheckConstraint("starts_on <= ends_on", name=op.f(f"ck_{TABLE}_dates")),
        sa.CheckConstraint("user_id <> delegate_id", name=op.f(f"ck_{TABLE}_two_people")),
        sa.ForeignKeyConstraint(
            ["org_id"], ["core_org.id"], name=op.f(f"fk_{TABLE}_org_id_core_org"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["core_user.id"], name=op.f(f"fk_{TABLE}_user_id_core_user"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["delegate_id"], ["core_user.id"], name=op.f(f"fk_{TABLE}_delegate_id_core_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
    )  # fmt: skip
    for column in ("org_id", "user_id", "delegate_id"):
        op.create_index(op.f(f"ix_{TABLE}_{column}"), TABLE, [column])


def downgrade() -> None:
    op.drop_table(TABLE)
    op.drop_column("core_approval_step", "on_behalf_of")

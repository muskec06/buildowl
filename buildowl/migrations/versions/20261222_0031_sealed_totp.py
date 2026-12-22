"""sealed_totp: one-time password seeds are stored encrypted (core/auth/secretbox.py)

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-22 23:50:00
"""

from collections.abc import Callable, Sequence

import sqlalchemy as sa
from alembic import op

from buildowl.core.auth import totp

revision: str = "0031"
down_revision: str | None = "0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

USER = sa.table("core_user", sa.column("id", sa.Uuid()), sa.column("totp_secret", sa.String()))


def _rewrite(change: Callable[[str], str]) -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.select(USER.c.id, USER.c.totp_secret).where(USER.c.totp_secret.is_not(None))
    )
    for user_id, secret in rows.all():
        connection.execute(
            sa.update(USER).where(USER.c.id == user_id).values(totp_secret=change(secret))
        )


def upgrade() -> None:
    op.alter_column("core_user", "totp_secret", type_=sa.String(255))
    _rewrite(totp.seal)


def downgrade() -> None:
    _rewrite(totp.unseal)
    op.alter_column("core_user", "totp_secret", type_=sa.String(64))

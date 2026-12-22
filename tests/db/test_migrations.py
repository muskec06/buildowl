from __future__ import annotations

import asyncio

import pytest
from alembic import command
from sqlalchemy import text

from buildowl.core.auth import totp
from buildowl.core.db import make_engine
from tests.db.fixtures import alembic_config

pytestmark = pytest.mark.db


async def _tables(url: str) -> set[str]:
    engine = make_engine(url)
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        names = {r[0] for r in rows}
    await engine.dispose()
    return names - {"alembic_version"}


def test_upgrade_downgrade_upgrade(test_database: str) -> None:
    cfg = alembic_config()
    assert "core_org" in asyncio.run(_tables(test_database))
    command.downgrade(cfg, "base")
    assert asyncio.run(_tables(test_database)) == set()
    command.upgrade(cfg, "head")
    tables = asyncio.run(_tables(test_database))
    assert {
        "core_org",
        "core_project",
        "core_user",
        "core_role",
        "core_role_permission",
        "core_user_role",
        "core_project_member",
        "core_parameter",
        "core_party",
        "core_cost_code",
        "core_location",
        "core_work_item",
        "core_audit_log",
    } <= tables


async def _sql(url: str, *statements: str) -> str | None:
    """Runs them; the first column of the last one, if it returns rows."""
    engine = make_engine(url)
    async with engine.begin() as conn:
        for statement in statements:
            result = await conn.execute(text(statement))
    await engine.dispose()
    return result.scalar() if result.returns_rows else None


def test_stored_totp_secrets_are_sealed_and_still_work(test_database: str) -> None:
    cfg = alembic_config()
    secret = totp.new_secret()
    code = totp.current_code(secret)
    command.downgrade(cfg, "0030")
    org, user = "00000000-0000-0000-0000-0000000000a1", "00000000-0000-0000-0000-0000000000a2"
    read = f"SELECT totp_secret FROM core_user WHERE id = '{user}'"
    try:
        asyncio.run(_sql(
            test_database,
            f"INSERT INTO core_org (id, name, slug) VALUES ('{org}', 'Örnek', 'eski')",
            "INSERT INTO core_user (id, org_id, email, display_name, totp_secret, totp_enabled) "
            f"VALUES ('{user}', '{org}', 'eski@example.com', 'Örnek', '{secret}', true)",
        ))  # fmt: skip
        command.upgrade(cfg, "head")
        stored = asyncio.run(_sql(test_database, read))
        assert stored and secret not in stored
        assert totp.verify_stored(stored, code)
        command.downgrade(cfg, "0030")
        assert asyncio.run(_sql(test_database, read)) == secret
    finally:
        command.upgrade(cfg, "head")
        asyncio.run(_sql(test_database, f"DELETE FROM core_user WHERE id = '{user}'",
                         f"DELETE FROM core_org WHERE id = '{org}'"))  # fmt: skip

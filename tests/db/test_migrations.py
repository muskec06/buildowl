from __future__ import annotations

import asyncio

import pytest
from alembic import command
from sqlalchemy import text

from buildowl.core.db import make_engine
from tests.db.conftest import alembic_config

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

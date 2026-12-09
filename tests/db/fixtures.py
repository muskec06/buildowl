"""Database tests run against a throwaway PostgreSQL database (`<db>_test`).

Locally they are skipped when PostgreSQL is unreachable (run scripts/setup.sh); with
BUILDOWL_REQUIRE_DB=1 (CI) an unreachable database is an error.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Iterator

import asyncpg  # pyright: ignore[reportMissingTypeStubs]
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import audit  # noqa: F401  (register audit listener)
from buildowl.core.config import alembic_ini, database_url
from buildowl.core.db import make_engine

BASE_URL = make_url(database_url())
TEST_URL = BASE_URL.set(database=f"{BASE_URL.database}_test")


async def _admin(sql: str) -> None:
    conn = await asyncpg.connect(
        user=BASE_URL.username,
        password=BASE_URL.password,
        host=BASE_URL.host,
        port=BASE_URL.port or 5432,
        database="postgres",
    )
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


def alembic_config() -> Config:
    cfg = Config(str(alembic_ini()))
    cfg.attributes["database_url"] = TEST_URL.render_as_string(hide_password=False)
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def test_database() -> Iterator[str]:
    name = TEST_URL.database
    try:
        asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        asyncio.run(_admin(f'CREATE DATABASE "{name}"'))
    except (OSError, asyncpg.PostgresError) as exc:  # pyright: ignore[reportAttributeAccessIssue]
        if os.environ.get("BUILDOWL_REQUIRE_DB") == "1":
            raise
        pytest.skip(f"PostgreSQL unavailable ({exc}); run scripts/setup.sh")
    command.upgrade(alembic_config(), "head")
    yield TEST_URL.render_as_string(hide_password=False)
    asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


@pytest.fixture
async def session(test_database: str) -> AsyncIterator[AsyncSession]:
    """A session whose work is rolled back after each test."""
    engine = make_engine(test_database)
    async with engine.connect() as conn:
        trans = await conn.begin()
        async with AsyncSession(
            bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as s:
            yield s
        await trans.rollback()
    await engine.dispose()

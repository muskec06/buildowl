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
from httpx import ASGITransport, AsyncClient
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
        try:
            await conn.execute(sql)
        except asyncpg.InsufficientPrivilegeError:
            # An autovacuum worker is there: FORCE may not end it, a plain drop does.
            await conn.execute(sql.removesuffix(" WITH (FORCE)"))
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
def committed_url(test_database: str) -> Iterator[str]:
    """An own, migrated, empty database for tests that need real commits (concurrency)."""
    del test_database  # PostgreSQL is reachable
    url = BASE_URL.set(database=f"{BASE_URL.database}_committed")
    asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
    asyncio.run(_admin(f'CREATE DATABASE "{url.database}"'))
    cfg = alembic_config()
    cfg.attributes["database_url"] = url.render_as_string(hide_password=False)
    command.upgrade(cfg, "head")
    yield url.render_as_string(hide_password=False)
    asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))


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


@pytest.fixture
async def api(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """HTTP client on the app, sharing the test session (rolled back after the test)."""
    from buildowl.app import create_app
    from buildowl.core.api.deps import get_session
    from buildowl.core.storage import MemoryStore

    app = create_app(store=MemoryStore())

    async def override() -> AsyncIterator[AsyncSession]:
        # A savepoint per request: an error rolls back that request only, like production.
        nested = await session.begin_nested()
        try:
            yield session
            await session.flush()
            await nested.commit()
        except BaseException:
            await nested.rollback()
            raise

    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        yield client


async def login(client: AsyncClient, email: str, password: str = "uzun-ve-guclu-parola") -> None:
    await client.post("/api/v1/auth/logout")
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text

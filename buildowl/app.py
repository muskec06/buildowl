"""FastAPI application factory (`buildowl api`)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from buildowl.core import audit, config, documents, mail, push  # noqa: F401  (register flush listeners)
from buildowl.core.api import admin, auth, files, notifications, observe, reference, shell, views
from buildowl.core.api import documents as documents_api
from buildowl.core.api.common import install_errors, module_gate
from buildowl.core.db import make_engine, make_sessionmaker
from buildowl.core.modules import load_modules
from buildowl.core.registry import resolve
from buildowl.core.storage import ObjectStore, make_store


def create_app(engine: AsyncEngine | None = None, store: ObjectStore | None = None) -> FastAPI:
    reg = load_modules()
    own_engine = engine is None
    db = engine or make_engine()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        if own_engine:
            await db.dispose()

    app = FastAPI(title="BuildOwl", version=config.version(), lifespan=lifespan)
    app.state.sessionmaker = make_sessionmaker(db)
    app.state.store = store or make_store()
    mail.install()
    push.install()
    observe.install(app)
    app.include_router(admin.router)
    app.include_router(auth.router)
    app.include_router(files.router)
    app.include_router(notifications.router)
    app.include_router(documents_api.router)
    app.include_router(shell.router)
    app.include_router(views.router)
    app.include_router(reference.router)
    install_errors(app)
    for manifest in reg.modules.values():  # disabled modules answer 404 (module_gate)
        if manifest.router:
            app.include_router(
                resolve(manifest.router), dependencies=[Depends(module_gate(manifest.name))]
            )

    @app.get("/api/v1/health", tags=["meta"])
    async def health(response: Response) -> dict[str, str]:
        """Public liveness: the database answers (no details, D-129)."""
        try:
            async with app.state.sessionmaker() as session:
                await session.execute(text("SELECT 1"))
        except Exception:
            response.status_code = 503
            return {"status": "down", "version": config.version()}
        return {"status": "ok", "version": config.version()}

    return app

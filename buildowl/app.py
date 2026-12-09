"""FastAPI application factory (`buildowl api`)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from buildowl import __version__
from buildowl.core import audit, documents  # noqa: F401  (register flush listeners)
from buildowl.core.api import auth, files, notifications, reference, shell, views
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

    app = FastAPI(title="BuildOwl", version=__version__, lifespan=lifespan)
    app.state.sessionmaker = make_sessionmaker(db)
    app.state.store = store or make_store()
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
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return app

"""Request observation (D-129): `X-Request-ID`, one JSON log line per request (when
BUILDOWL_LOG_FORMAT=json) and best-effort bookkeeping of 5xx answers for ops checks.

Logged: request id, method, path (no query string), status, duration, user/org id. Never
bodies, query strings, cookies or e-mail addresses."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from buildowl.core import config, ops
from buildowl.core.db import utcnow

log = logging.getLogger("buildowl.request")
_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def request_id(incoming: str | None) -> str:
    """The proxy's id when it looks safe, else a fresh one."""
    return incoming if incoming and _ID.match(incoming) else uuid.uuid4().hex


async def _record(app: FastAPI, method: str, path: str, status: int, rid: str) -> None:
    maker: async_sessionmaker[AsyncSession] = app.state.sessionmaker
    try:
        async with maker() as session:
            await ops.record_error(session, method, path, status, rid)
            await session.commit()
    except Exception:  # the database may be the very thing that is down
        log.warning("could not record a %s answer", status)


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def observe(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        rid = request_id(request.headers.get("x-request-id"))
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            path = request.url.path
            if status >= 500:
                await _record(request.app, request.method, path, status, rid)
            if config.log_json():
                user = getattr(request.state, "user_id", None)
                org = getattr(request.state, "org_id", None)
                line = {
                    "ts": utcnow().isoformat(), "level": "error" if status >= 500 else "info",
                    "request_id": rid, "method": request.method, "path": path,
                    "status": status, "ms": round((time.perf_counter() - started) * 1000, 1),
                    "user_id": str(user) if user else None, "org_id": str(org) if org else None,
                }  # fmt: skip
                print(json.dumps(line), flush=True)

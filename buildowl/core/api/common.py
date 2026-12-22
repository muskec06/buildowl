"""Shared HTTP building blocks (PROJECT.md section 4, API):

- error codes: domain exceptions -> status + `{"detail": {"code": ...}}` (`install_errors`)
- cursor pages: `Page[T]`, `encode_cursor` / `decode_cursor` (keyset on `updated_at, id`);
  lists with a filter and sort (`core/listing.py`): `page_start`, `list_out`
- `Idempotency-Key` on write endpoints (`IdempotencyDep`): a repeated request returns the
  stored response; the same key with another body is refused
- module gate: a disabled module's endpoints answer 404 (`module_gate`)
"""

from __future__ import annotations

import base64
import hashlib
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from buildowl.core.antivirus import FileInfected, ScanUnavailable
from buildowl.core.api.deps import SessionDep, UserDep
from buildowl.core.approvals import AmountRequired, NotEligible, SegregationOfDuties
from buildowl.core.auth.passwords import WeakPassword
from buildowl.core.context import Conflict, NotFound, PermissionDenied
from buildowl.core.documents import DocumentLocked, InvalidTransition
from buildowl.core.listing import ListView, Start
from buildowl.core.models import IdempotencyRecord
from buildowl.core.modules import enabled_modules
from buildowl.core.xlsx import XLSX_MEDIA_TYPE, ExportTooLarge

MAX_PAGE = 200

# Most specific first: Starlette picks the handler by the exception's MRO.
ERRORS: tuple[tuple[type[Exception], int, str], ...] = (
    (NotFound, status.HTTP_404_NOT_FOUND, "not_found"),
    (SegregationOfDuties, status.HTTP_403_FORBIDDEN, "segregation_of_duties"),
    (NotEligible, status.HTTP_403_FORBIDDEN, "not_eligible"),
    (PermissionDenied, status.HTTP_403_FORBIDDEN, "forbidden"),
    (InvalidTransition, status.HTTP_409_CONFLICT, "invalid_transition"),
    (DocumentLocked, status.HTTP_409_CONFLICT, "document_locked"),
    (FileInfected, status.HTTP_422_UNPROCESSABLE_CONTENT, "file_infected"),
    (ScanUnavailable, status.HTTP_503_SERVICE_UNAVAILABLE, "scan_unavailable"),
    (ExportTooLarge, status.HTTP_422_UNPROCESSABLE_CONTENT, "export_too_large"),
    (AmountRequired, status.HTTP_422_UNPROCESSABLE_CONTENT, "amount_required"),
    (WeakPassword, status.HTTP_422_UNPROCESSABLE_CONTENT, "weak_password"),
)


class ApiError(Exception):
    """Raise from services/endpoints for a coded error that has no domain exception."""

    def __init__(self, status_code: int, code: str) -> None:
        super().__init__(code)
        self.status_code, self.code = status_code, code


class _Replay(Exception):
    def __init__(self, status_code: int, body: Any) -> None:
        self.status_code, self.body = status_code, body


def _handler(
    code_status: int, code: str
) -> Callable[[Request, Exception], Awaitable[JSONResponse]]:
    async def handle(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": {"code": code}}, status_code=code_status)

    return handle


def install_errors(app: FastAPI) -> None:
    for exc, code_status, code in ERRORS:
        app.add_exception_handler(exc, _handler(code_status, code))

    async def conflict(_request: Request, exc: Exception) -> JSONResponse:
        code = exc.code if isinstance(exc, Conflict) else "conflict"
        return JSONResponse({"detail": {"code": code}}, status_code=status.HTTP_409_CONFLICT)

    app.add_exception_handler(Conflict, conflict)

    async def api_error(_request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, ApiError)
        return JSONResponse({"detail": {"code": exc.code}}, status_code=exc.status_code)

    async def replay(_request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, _Replay)
        return JSONResponse(
            exc.body, status_code=exc.status_code, headers={"Idempotent-Replay": "true"}
        )

    app.add_exception_handler(ApiError, api_error)
    app.add_exception_handler(_Replay, replay)


# --- Excel files ------------------------------------------------------------------------

XlsxColumns = Annotated[list[str] | None, Query(description="visible column ids, in order")]
XLSX_ROUTE: dict[str, Any] = {
    "response_class": Response,
    "responses": {200: {"content": {XLSX_MEDIA_TYPE: {}}, "description": "Excel workbook"}},
}


def xlsx_response(name: str, data: bytes) -> Response:
    return Response(
        data, media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )  # fmt: skip


# --- cursor pages ----------------------------------------------------------------------


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None


def encode_cursor(updated_at: datetime, id_: uuid.UUID) -> str:
    raw = f"{updated_at.isoformat()}|{id_}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        at, id_ = raw.split("|")
        return datetime.fromisoformat(at), uuid.UUID(id_)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_cursor") from exc


def page_start(cursor: str | None, view: ListView) -> Start | None:
    """Where the page begins; a cursor of another order is refused."""
    if cursor is None:
        return None
    if not view.sort:
        return decode_cursor(cursor)
    if not cursor.isascii() or not cursor.isdigit() or len(cursor) > 9:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_cursor")
    return int(cursor)


class _Changed(Protocol):
    @property
    def id(self) -> uuid.UUID: ...
    @property
    def changed_at(self) -> datetime: ...


def list_out[T: _Changed](
    items: list[T], view: ListView, start: Start | None, *, more: bool
) -> Page[T]:
    """The page with the cursor of the next one (`more`: there are further rows)."""
    if not more:
        return Page(items=items, next_cursor=None)
    if view.sort:
        offset = start if isinstance(start, int) else 0
        return Page(items=items, next_cursor=str(offset + len(items)))
    last = items[-1]
    return Page(items=items, next_cursor=encode_cursor(last.changed_at, last.id))


def require_aware(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "timezone_required")
    return value


# --- idempotency -----------------------------------------------------------------------


class Idempotency:
    def __init__(self, record: IdempotencyRecord | None, session: Any) -> None:
        self._record, self._session = record, session

    async def remember[R](self, status_code: int, response: R) -> R:
        """Store the response of this request (same transaction as the write)."""
        if self._record is not None:
            self._record.status_code = status_code
            self._record.response = jsonable_encoder(response)
            self._session.add(self._record)
            await self._session.flush()
        return response


async def _body(request: Request) -> bytes:
    """Raw body, or for multipart (parsed before dependencies run) a digest of the form."""
    content_type = request.headers.get("content-type", "")
    if not content_type.startswith("multipart/form-data"):
        return await request.body()
    form = await request.form()  # cached by Starlette: the endpoint's parse
    parts = hashlib.sha256()
    for name, value in sorted(form.multi_items(), key=lambda item: item[0]):
        parts.update(name.encode() + b"=")
        if isinstance(value, str):
            parts.update(value.encode())
        else:
            parts.update((value.filename or "").encode() + b":")
            parts.update(await value.read())
            await value.seek(0)
        parts.update(b"\n")
    return parts.hexdigest().encode()


async def idempotency(request: Request, session: SessionDep, user: UserDep) -> Idempotency:
    key = request.headers.get("Idempotency-Key")
    if not key:
        return Idempotency(None, session)
    if len(key) > 128:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_idempotency_key")
    body = await _body(request)
    digest = hashlib.sha256(
        request.method.encode() + b" " + request.url.path.encode() + b"\n" + body
    ).hexdigest()
    found = await session.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == user.id, IdempotencyRecord.key == key
        )
    )
    if found is not None:
        if found.request_hash != digest:
            raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "idempotency_key_reused")
        raise _Replay(found.status_code, found.response)
    record = IdempotencyRecord(
        org_id=user.org_id, user_id=user.id, key=key, method=request.method,
        path=request.url.path[:300], request_hash=digest, status_code=0, response=None,
    )  # fmt: skip
    return Idempotency(record, session)


IdempotencyDep = Annotated[Idempotency, Depends(idempotency)]


# --- module gate -----------------------------------------------------------------------


def module_gate(name: str) -> Callable[..., Awaitable[None]]:
    async def gate(session: SessionDep, user: UserDep) -> None:
        if name not in await enabled_modules(session, user.org_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "module_disabled"})

    return gate

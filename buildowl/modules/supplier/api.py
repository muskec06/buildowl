"""supplier HTTP endpoints under /api/v1/supplier/. Company cards themselves are written at
/api/v1/parties (core)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from buildowl.core.api.common import (
    XLSX_ROUTE,
    IdempotencyDep,
    XlsxColumns,
    xlsx_response,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.modules.supplier import list_export, service
from buildowl.modules.supplier.schemas import (
    ContactIn,
    ContactOut,
    EvaluationIn,
    EvaluationSummary,
    ProfileIn,
    ProfileOut,
    SupplierDetail,
    SupplierDocumentIn,
    SupplierDocumentOut,
    SupplierFilter,
    SupplierListFilter,
    SupplierRow,
)

router = APIRouter(prefix="/api/v1/supplier", tags=["supplier"])


@router.get("/suppliers")
async def list_suppliers(
    session: SessionDep, ctx: ContextDep, filters: Annotated[SupplierFilter, Query()]
) -> list[SupplierRow]:
    return await service.list_suppliers(session, ctx, filters)


@router.get("/suppliers/{party_id}")
async def get_supplier(party_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> SupplierDetail:
    return await service.get_supplier(session, ctx, party_id)


@router.put("/suppliers/{party_id}/profile")
async def put_profile(
    party_id: uuid.UUID, data: ProfileIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ProfileOut:  # fmt: skip
    return await idem.remember(200, await service.put_profile(session, ctx, party_id, data))


@router.post("/suppliers/{party_id}/contacts", status_code=status.HTTP_201_CREATED)
async def add_contact(
    party_id: uuid.UUID, data: ContactIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ContactOut:  # fmt: skip
    return await idem.remember(201, await service.add_contact(session, ctx, party_id, data))


@router.put("/contacts/{contact_id}")
async def update_contact(
    contact_id: uuid.UUID, data: ContactIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ContactOut:  # fmt: skip
    return await idem.remember(200, await service.update_contact(session, ctx, contact_id, data))


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(contact_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> Response:
    await service.delete_contact(session, ctx, contact_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/suppliers/{party_id}/documents", status_code=status.HTTP_201_CREATED)
async def add_document(
    party_id: uuid.UUID, data: SupplierDocumentIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> SupplierDocumentOut:  # fmt: skip
    return await idem.remember(201, await service.add_document(session, ctx, party_id, data))


@router.put("/documents/{document_id}")
async def update_document(
    document_id: uuid.UUID, data: SupplierDocumentIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> SupplierDocumentOut:  # fmt: skip
    return await idem.remember(200, await service.update_document(session, ctx, document_id, data))


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> Response:
    await service.delete_document(session, ctx, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/categories")
async def categories(session: SessionDep, ctx: ContextDep) -> list[str]:
    return await service.categories(session, ctx)


@router.get("/suppliers/{party_id}/evaluations")
async def evaluations(
    party_id: uuid.UUID, session: SessionDep, ctx: ContextDep, project_id: uuid.UUID | None = None
) -> EvaluationSummary:
    return await service.evaluations(session, ctx, party_id, project_id)


@router.post("/suppliers/{party_id}/evaluations", status_code=status.HTTP_201_CREATED)
async def add_evaluation(
    party_id: uuid.UUID, data: EvaluationIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> EvaluationSummary:  # fmt: skip
    evaluation = await service.add_evaluation(session, ctx, party_id, data)
    summary = await service.evaluations(session, ctx, party_id, evaluation.project_id)
    return await idem.remember(201, summary)


@router.delete("/evaluations/{evaluation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_evaluation(
    evaluation_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> Response:
    await service.delete_evaluation(session, ctx, evaluation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- list export (the web list view: columns, text filter, sort) ----------------------


@router.get("/export/suppliers.xlsx", **XLSX_ROUTE)
async def export_suppliers(
    session: SessionDep, ctx: ContextDep, filters: Annotated[SupplierListFilter, Query()],
    columns: XlsxColumns = None,
) -> Response:  # fmt: skip
    data = await list_export.suppliers_xlsx(session, ctx, filters, columns=columns)
    return xlsx_response("firmalar.xlsx", data)

"""contract HTTP endpoints under /api/v1/contract/ (mounted from the manifest).

Approve / return / cancel / comments / history are the shared /api/v1/documents endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import ClaimResult
from buildowl.core.api.common import (
    MAX_PAGE,
    ApiError,
    IdempotencyDep,
    Page,
    decode_cursor,
    encode_cursor,
    require_aware,
)
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Org
from buildowl.core.permissions import mask_amounts
from buildowl.core.xlsx import XLSX_MEDIA_TYPE, ExportTooLarge
from buildowl.modules.contract import closeout, list_export, service, summary, xlsx_export
from buildowl.modules.contract.models import Claim, Contract
from buildowl.modules.contract.schemas import (
    ClaimCalcOut,
    ClaimCreate,
    ClaimFilter,
    ClaimOut,
    ClaimPreviewOut,
    ClaimUpdate,
    CloseoutOut,
    CloseoutRecordOut,
    ContractCreate,
    ContractFilter,
    ContractOut,
    ContractSummaryOut,
    ContractUpdate,
    ExtraWorkCreate,
    FinalAccountCreate,
    RetentionReleaseCreate,
)

router = APIRouter(prefix="/api/v1/contract", tags=["contract"])


class ContractDetailOut(BaseModel):
    contract: ContractOut
    document: DocumentOut
    summary: ContractSummaryOut


class CorrectionIn(BaseModel):
    reason: Annotated[str, Field(min_length=1, max_length=2000)]
    changes: ContractUpdate = ContractUpdate()


def _out(ctx: ServiceContext, c: Contract, doc: Document, changed_at: datetime) -> ContractOut:
    out = ContractOut(
        id=c.id, project_id=c.project_id, number=c.number, party_id=c.party_id,
        unit_id=c.unit_id, contract_date=c.contract_date,
        site_handover_date=c.site_handover_date, end_date=c.end_date, amount=c.amount,
        extra_work=c.extra_work, advance=c.advance, barter_amount=c.barter_amount,
        special_terms=c.special_terms, retention_rate=c.retention_rate,
        overhead_rate=c.overhead_rate, vat_rate=c.vat_rate,
        withholding_rate=c.withholding_rate, stamp_rate=c.stamp_rate, document_id=doc.id,
        number_series=doc.number, status=doc.status, changed_at=changed_at,
    )  # fmt: skip
    return mask_amounts(out, ctx, c.project_id)


def _changed(c: Contract, doc: Document) -> datetime:
    return max(c.updated_at, doc.updated_at)


async def _today(session: AsyncSession, ctx: ServiceContext) -> datetime:
    org = await session.get(Org, ctx.org_id)
    return datetime.now(ZoneInfo(org.timezone if org else "Europe/Istanbul"))


@router.get("/contracts")
async def list_contracts(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[ContractFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[ContractOut]:
    require_aware(filters.updated_after)
    after = decode_cursor(cursor) if cursor else None
    rows = await service.list_contracts(session, ctx, filters, after=after, limit=limit + 1)
    items = [_out(ctx, c, d, at) for c, d, at in rows[:limit]]
    more = len(rows) > limit
    return Page(
        items=items,
        next_cursor=encode_cursor(items[-1].changed_at, items[-1].id) if more else None,
    )


@router.post("/contracts", status_code=status.HTTP_201_CREATED)
async def create_contract(
    data: ContractCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> ContractOut:
    contract = await service.create_contract(session, ctx, data)
    _, doc = await service.get_contract(session, ctx, contract.id)
    return await idem.remember(201, _out(ctx, contract, doc, _changed(contract, doc)))


@router.get("/contracts/{contract_id}")
async def get_contract(
    contract_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> ContractDetailOut:
    contract, doc = await service.get_contract(session, ctx, contract_id)
    today = (await _today(session, ctx)).date()
    return ContractDetailOut(
        contract=_out(ctx, contract, doc, _changed(contract, doc)),
        document=await document_out(session, ctx, doc),
        summary=await service.contract_summary(session, ctx, contract_id, today),
    )


@router.patch("/contracts/{contract_id}")
async def update_contract(
    contract_id: uuid.UUID, data: ContractUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ContractOut:  # fmt: skip
    contract = await service.update_contract(session, ctx, contract_id, data)
    _, doc = await service.get_contract(session, ctx, contract.id)
    return await idem.remember(200, _out(ctx, contract, doc, _changed(contract, doc)))


@router.post("/contracts/{contract_id}/submit")
async def submit_contract(
    contract_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_contract(session, ctx, contract_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/contracts/{contract_id}/correct", status_code=status.HTTP_201_CREATED)
async def correct_contract(
    contract_id: uuid.UUID, body: CorrectionIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ContractOut:  # fmt: skip
    new, doc = await service.correct_contract(session, ctx, contract_id, body.changes, body.reason)
    return await idem.remember(201, _out(ctx, new, doc, _changed(new, doc)))


# --- claims ----------------------------------------------------------------------------


class ClaimDetailOut(BaseModel):
    claim: ClaimOut
    document: DocumentOut
    warnings: list[str]


class ClaimCorrectionIn(BaseModel):
    reason: Annotated[str, Field(min_length=1, max_length=2000)]
    changes: ClaimUpdate = ClaimUpdate()


def _claim_out(
    ctx: ServiceContext, c: Claim, doc: Document, changed_at: datetime, contract: Contract
) -> ClaimOut:
    fields = {f: getattr(c, f) for f in ClaimOut.model_fields if hasattr(c, f)}
    out = ClaimOut(
        **fields, document_id=doc.id, number_series=doc.number, status=doc.status,
        changed_at=changed_at, contract_number=contract.number, party_id=contract.party_id,
    )  # fmt: skip
    return mask_amounts(out, ctx, c.project_id)


def _calc_out(ctx: ServiceContext, result: ClaimResult, project_id: uuid.UUID) -> ClaimCalcOut:
    out = ClaimCalcOut(**{f: getattr(result, f) for f in ClaimCalcOut.model_fields})
    return mask_amounts(out, ctx, project_id)


# --- closeout (D-127) ------------------------------------------------------------------


@router.get("/contracts/{contract_id}/closeout")
async def get_closeout(contract_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> CloseoutOut:
    return await closeout.get_closeout(session, ctx, contract_id)


class CloseoutRecordDetailOut(BaseModel):
    record: CloseoutRecordOut
    document: DocumentOut


@router.get("/closeout-records/{entity_id}")
async def get_closeout_record(
    entity_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> CloseoutRecordDetailOut:
    kind, body, contract, doc = await closeout.get_record(session, ctx, entity_id)
    field = {
        service.EXTRA_DOC: "extra_work", service.RELEASE_DOC: "release",
        service.FINAL_DOC: "final_account",
    }[kind]  # fmt: skip
    record = CloseoutRecordOut.model_validate(
        {"kind": kind, "contract_id": contract.id, "contract_number": contract.number,
         "party_id": contract.party_id, field: body}
    )  # fmt: skip
    return CloseoutRecordDetailOut(record=record, document=await document_out(session, ctx, doc))


@router.post("/contracts/{contract_id}/extra-works", status_code=status.HTTP_201_CREATED)
async def create_extra_work(
    contract_id: uuid.UUID, data: ExtraWorkCreate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> CloseoutOut:  # fmt: skip
    await closeout.create_extra_work(session, ctx, contract_id, data)
    return await idem.remember(201, await closeout.get_closeout(session, ctx, contract_id))


@router.post("/extra-works/{extra_id}/submit")
async def submit_extra_work(
    extra_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await closeout.submit_extra_work(session, ctx, extra_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/contracts/{contract_id}/retention-releases", status_code=status.HTTP_201_CREATED)
async def create_release(
    contract_id: uuid.UUID, data: RetentionReleaseCreate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> CloseoutOut:  # fmt: skip
    await closeout.create_release(session, ctx, contract_id, data)
    return await idem.remember(201, await closeout.get_closeout(session, ctx, contract_id))


@router.post("/retention-releases/{release_id}/submit")
async def submit_release(
    release_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await closeout.submit_release(session, ctx, release_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/contracts/{contract_id}/final-account", status_code=status.HTTP_201_CREATED)
async def create_final_account(
    contract_id: uuid.UUID, data: FinalAccountCreate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> CloseoutOut:  # fmt: skip
    await closeout.create_final_account(session, ctx, contract_id, data)
    return await idem.remember(201, await closeout.get_closeout(session, ctx, contract_id))


@router.post("/final-accounts/{account_id}/submit")
async def submit_final_account(
    account_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await closeout.submit_final_account(session, ctx, account_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.get("/claims")
async def list_claims(
    session: SessionDep,
    ctx: ContextDep,
    filters: Annotated[ClaimFilter, Query()],
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE),
) -> Page[ClaimOut]:
    require_aware(filters.updated_after)
    after = decode_cursor(cursor) if cursor else None
    rows = await service.list_claims_page(session, ctx, filters, after=after, limit=limit + 1)
    items = [_claim_out(ctx, c, d, at, k) for c, d, at, k in rows[:limit]]
    more = len(rows) > limit
    return Page(
        items=items,
        next_cursor=encode_cursor(items[-1].changed_at, items[-1].id) if more else None,
    )


@router.post("/contracts/{contract_id}/claims/preview")
async def preview_claim(
    contract_id: uuid.UUID, data: ClaimCreate, session: SessionDep, ctx: ContextDep,
    replaces: uuid.UUID | None = None,
) -> ClaimPreviewOut:  # fmt: skip
    """Calculate without saving; `replaces` = the claim being edited (left out of totals)."""
    contract, _ = await service.get_contract(session, ctx, contract_id)
    today = (await _today(session, ctx)).date()
    result, warnings = await service.preview_claim(session, ctx, contract_id, data, today, replaces)
    return ClaimPreviewOut(result=_calc_out(ctx, result, contract.project_id), warnings=warnings)


@router.post("/contracts/{contract_id}/claims", status_code=status.HTTP_201_CREATED)
async def create_claim(
    contract_id: uuid.UUID, data: ClaimCreate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ClaimDetailOut:  # fmt: skip
    claim = await service.record_claim(session, ctx, contract_id, data)
    return await idem.remember(201, await _claim_detail(session, ctx, claim.id))


async def _claim_detail(
    session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID
) -> ClaimDetailOut:
    claim, doc, contract = await service.get_claim_with_contract(session, ctx, claim_id)
    today = (await _today(session, ctx)).date()
    return ClaimDetailOut(
        claim=_claim_out(ctx, claim, doc, max(claim.updated_at, doc.updated_at), contract),
        document=await document_out(session, ctx, doc),
        warnings=[]  # a cancelled claim is out of every total
        if doc.status == "cancelled"
        else await service.claim_warnings(session, ctx, claim, today),
    )


@router.get("/claims/{claim_id}")
async def get_claim(claim_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> ClaimDetailOut:
    return await _claim_detail(session, ctx, claim_id)


@router.patch("/claims/{claim_id}")
async def update_claim(
    claim_id: uuid.UUID, data: ClaimUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ClaimDetailOut:  # fmt: skip
    await service.update_claim(session, ctx, claim_id, data)
    return await idem.remember(200, await _claim_detail(session, ctx, claim_id))


@router.post("/claims/{claim_id}/submit")
async def submit_claim(
    claim_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_claim(session, ctx, claim_id)
    return await idem.remember(200, await document_out(session, ctx, doc))


@router.post("/claims/{claim_id}/correct", status_code=status.HTTP_201_CREATED)
async def correct_claim(
    claim_id: uuid.UUID, body: ClaimCorrectionIn, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ClaimDetailOut:  # fmt: skip
    new, _ = await service.correct_claim(session, ctx, claim_id, body.changes, body.reason)
    return await idem.remember(201, await _claim_detail(session, ctx, new.id))


# --- summary (same functions as the assistant tools) -----------------------------------


@router.get("/summary")
async def project_summary(
    session: SessionDep, ctx: ContextDep, query: Annotated[summary.SummaryQuery, Query()]
) -> summary.ProjectSummaryOut:
    return await summary.project_summary(session, ctx, query)


@router.get("/summary/monthly")
async def monthly_flow(
    session: SessionDep, ctx: ContextDep, query: Annotated[summary.MonthlyQuery, Query()]
) -> summary.MonthlyFlowOut:
    return await summary.monthly_flow(session, ctx, query)


@router.get("/warnings")
async def contract_warnings(
    session: SessionDep, ctx: ContextDep, query: Annotated[summary.WarningsQuery, Query()]
) -> summary.WarningsOut:
    return await summary.warnings(session, ctx, query)


XLSX = XLSX_MEDIA_TYPE


@router.get(
    "/report.xlsx",
    response_class=Response,
    responses={200: {"content": {XLSX: {}}, "description": "Tracking-list workbook"}},
)
async def tracking_report(
    session: SessionDep, ctx: ContextDep, query: Annotated[summary.WarningsQuery, Query()]
) -> Response:
    """The project in the legacy "Sözleşme ve Hakediş Takip Listesi" layout (D-098)."""
    name, data = await xlsx_export.build_report(
        session, ctx, query.project_id, query.basis, query.today
    )
    return Response(
        data, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


# --- list export (the web list view: columns, text filter, sort) ----------------------

Columns = Annotated[list[str] | None, Query(description="visible column ids, in order")]
Sort = Annotated[list[str] | None, Query(description='"<column>" or "<column>:desc", first wins')]
Lang = Literal["tr", "en"]


def _sort(sort: list[str] | None) -> list[tuple[str, bool]]:
    return [(s.split(":")[0], s.endswith(":desc")) for s in sort or []]


def _xlsx(name: str, data: bytes) -> Response:
    return Response(
        data, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


@router.get(
    "/export/contracts.xlsx",
    response_class=Response,
    responses={200: {"content": {XLSX: {}}, "description": "Contract list workbook"}},
)
async def export_contracts(
    session: SessionDep, ctx: ContextDep, filters: Annotated[ContractFilter, Query()],
    columns: Columns = None, sort: Sort = None, q: str | None = None, lang: Lang = "tr",
) -> Response:  # fmt: skip
    try:
        data = await list_export.contracts_xlsx(
            session, ctx, filters, columns=columns or [], text=q, sort=_sort(sort), locale=lang
        )
    except ExportTooLarge:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "export_too_large") from None
    return _xlsx("sozlesmeler.xlsx", data)


@router.get(
    "/export/claims.xlsx",
    response_class=Response,
    responses={200: {"content": {XLSX: {}}, "description": "Claim list workbook"}},
)
async def export_claims(
    session: SessionDep, ctx: ContextDep, filters: Annotated[ClaimFilter, Query()],
    columns: Columns = None, sort: Sort = None, q: str | None = None, lang: Lang = "tr",
) -> Response:  # fmt: skip
    try:
        data = await list_export.claims_xlsx(
            session, ctx, filters, columns=columns or [], text=q, sort=_sort(sort), locale=lang
        )
    except ExportTooLarge:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "export_too_large") from None
    return _xlsx("hakedisler.xlsx", data)

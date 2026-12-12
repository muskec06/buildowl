"""schedule HTTP endpoints under /api/v1/schedule/."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal, cast

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status

from buildowl.core.api.common import IdempotencyDep
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.config import max_upload_bytes
from buildowl.core.context import ServiceContext
from buildowl.modules.schedule import curve, importer, service
from buildowl.modules.schedule.models import Activity, Dependency
from buildowl.modules.schedule.schemas import (
    ActivityIn,
    ActivityOut,
    ActivityUpdate,
    Basis,
    CurveOut,
    DependencyIn,
    DependencyOut,
    PlanIn,
    PlanOut,
)

router = APIRouter(prefix="/api/v1/schedule", tags=["schedule"])


def _activity_out(a: Activity) -> ActivityOut:
    return ActivityOut.model_validate(a, from_attributes=True)


def _dependency_out(d: Dependency) -> DependencyOut:
    return DependencyOut(id=d.id, predecessor_id=d.predecessor_id, successor_id=d.successor_id,
                         kind=cast(Literal["FS", "SS", "FF"], d.kind), lag=d.lag)  # fmt: skip


async def _plan_out(session: SessionDep, ctx: ServiceContext, project_id: uuid.UUID) -> PlanOut:
    view = await service.get_plan(session, ctx, project_id)
    plan = view.plan
    finishes = [a.planned_finish for a in view.activities if a.planned_finish is not None]
    return PlanOut(
        project_id=project_id, exists=plan is not None,
        start_date=plan.start_date if plan else None,
        finish_date=max(finishes) if finishes else None,
        work_saturday=plan.work_saturday if plan else False,
        holidays=list(plan.holidays) if plan else [],
        baseline_saved_at=plan.baseline_saved_at if plan else None,
        can_write=ctx.can(service.WRITE, project_id),
        activities=[_activity_out(a) for a in view.activities],
        dependencies=[_dependency_out(d) for d in view.dependencies],
    )  # fmt: skip


@router.get("/plan")
async def get_plan(project_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> PlanOut:
    return await _plan_out(session, ctx, project_id)


@router.put("/plan")
async def set_plan(
    data: PlanIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> PlanOut:
    await service.set_plan(session, ctx, data)
    return await idem.remember(200, await _plan_out(session, ctx, data.project_id))


@router.post("/plan/baseline")
async def save_baseline(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> PlanOut:
    await service.save_baseline(session, ctx, project_id)
    return await idem.remember(200, await _plan_out(session, ctx, project_id))


@router.post("/activities", status_code=status.HTTP_201_CREATED)
async def create_activity(
    data: ActivityIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> ActivityOut:
    activity = await service.create_activity(session, ctx, data)
    return await idem.remember(201, _activity_out(activity))


@router.patch("/activities/{activity_id}")
async def update_activity(
    activity_id: uuid.UUID, data: ActivityUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> ActivityOut:  # fmt: skip
    activity = await service.update_activity(session, ctx, activity_id, data)
    return await idem.remember(200, _activity_out(activity))


@router.delete("/activities/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_activity(activity_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> Response:
    await service.delete_activity(session, ctx, activity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/dependencies", status_code=status.HTTP_201_CREATED)
async def add_dependency(
    data: DependencyIn, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DependencyOut:
    dependency = await service.add_dependency(session, ctx, data)
    return await idem.remember(201, _dependency_out(dependency))


@router.delete("/dependencies/{dependency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dependency(
    dependency_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> Response:
    await service.delete_dependency(session, ctx, dependency_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/curve")
async def get_curve(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep, basis: Basis = "week"
) -> CurveOut:
    return await curve.project_curve(session, ctx, project_id, basis)


@router.post("/import")
async def import_plan(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep,
    file: Annotated[UploadFile, File()], dry_run: bool = True,
) -> importer.ImportResult:  # fmt: skip
    """MS Project XML: preview by default; `dry_run=false` applies (rows matched by code)."""
    data = await file.read(max_upload_bytes() + 1)
    if len(data) > max_upload_bytes():
        raise HTTPException(413, detail={"code": "file_too_large"})
    return await importer.import_xml(session, ctx, project_id, data, dry_run=dry_run)

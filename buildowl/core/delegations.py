"""Approval delegation (D-172): someone decides approval steps while the approver is away.

A deputy may decide exactly what the absent approver could decide themselves, on documents the
deputy can read with their own permissions. Nothing else is delegated, and a deputy cannot pass
it on. Segregation of duties covers both people: neither may have prepared the document or
decided an earlier step. The step keeps who decided and on whose behalf (core/approvals.py).

Everybody delegates their own approvals; `core.approvals.manage` also does it for others."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.db import utcnow
from buildowl.core.models import ApprovalDelegation, User
from buildowl.core.orgtime import local_today
from buildowl.core.permissions import APPROVALS_MANAGE, load_context
from buildowl.core.registry import Registry, registry

MAX_DAYS = 366


class DelegationDates(Conflict):
    """Ends before it starts, is already over, or is longer than a year."""

    code = "delegation_dates"


class DelegationOverlap(Conflict):
    """One deputy at a time."""

    code = "delegation_overlap"


class DelegationPerson(Conflict):
    """Not two different active people."""

    code = "delegation_person"


class NothingToDelegate(Conflict):
    """The person approves nothing."""

    code = "nothing_to_delegate"


class DelegationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID | None = None  # the absent approver; default: the caller
    delegate_id: uuid.UUID
    starts_on: date
    ends_on: date
    note: Annotated[str, Field(max_length=500)] | None = None


async def delegators(
    session: AsyncSession, ctx: ServiceContext, reg: Registry = registry
) -> list[ServiceContext]:
    """Contexts of the active users the caller is the deputy of today."""
    if ctx.user_id is None:
        return []
    today = await local_today(session, ctx.org_id)
    users = await session.scalars(
        select(User)
        .join(ApprovalDelegation, ApprovalDelegation.user_id == User.id)
        .where(
            ApprovalDelegation.org_id == ctx.org_id,
            ApprovalDelegation.delegate_id == ctx.user_id,
            ApprovalDelegation.ended_at.is_(None),
            ApprovalDelegation.starts_on <= today,
            ApprovalDelegation.ends_on >= today,
            User.is_active,
        )
        .order_by(User.email)
    )
    return [await load_context(session, user, reg) for user in users.unique().all()]


async def deputies(
    session: AsyncSession, org_id: uuid.UUID, user_ids: list[uuid.UUID]
) -> list[User]:
    """Active users who are today's deputies of any of `user_ids`."""
    today = await local_today(session, org_id)
    rows = await session.scalars(
        select(User)
        .join(ApprovalDelegation, ApprovalDelegation.delegate_id == User.id)
        .where(
            ApprovalDelegation.org_id == org_id,
            ApprovalDelegation.user_id.in_(user_ids),
            ApprovalDelegation.ended_at.is_(None),
            ApprovalDelegation.starts_on <= today,
            ApprovalDelegation.ends_on >= today,
            User.is_active,
        )
        .order_by(User.email)
    )
    return list(rows.unique())


async def _person(session: AsyncSession, ctx: ServiceContext, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None or user.org_id != ctx.org_id:
        raise NotFound("user not found")
    if not user.is_active:
        raise DelegationPerson("inactive user")
    return user


async def create(
    session: AsyncSession, ctx: ServiceContext, data: DelegationIn, reg: Registry = registry
) -> ApprovalDelegation:
    from buildowl.core import notifications  # late: it imports approvals, which imports this

    owner_id = data.user_id or ctx.user_id
    if owner_id is None:
        raise NotFound("user not found")
    if owner_id != ctx.user_id:
        require(ctx, APPROVALS_MANAGE)
    owner = await _person(session, ctx, owner_id)
    delegate = await _person(session, ctx, data.delegate_id)
    if owner.id == delegate.id:
        raise DelegationPerson("same person")
    today = await local_today(session, ctx.org_id)
    days = (data.ends_on - data.starts_on).days
    if days < 0 or days > MAX_DAYS or data.ends_on < today:
        raise DelegationDates("invalid period")
    rights = await load_context(session, owner, reg)
    everywhere = rights.org_permissions.union(*rights.project_permissions.values())
    if not everywhere & {t.approve for t in reg.document_types()}:
        raise NothingToDelegate("the user approves nothing")
    # One change of a person's delegations at a time.
    await session.execute(select(User.id).where(User.id == owner.id).with_for_update())
    overlap = await session.scalar(
        select(ApprovalDelegation.id).where(
            ApprovalDelegation.user_id == owner.id,
            ApprovalDelegation.ended_at.is_(None),
            ApprovalDelegation.starts_on <= data.ends_on,
            ApprovalDelegation.ends_on >= data.starts_on,
        ).limit(1)
    )  # fmt: skip
    if overlap is not None:
        raise DelegationOverlap("another deputy in this period")
    row = ApprovalDelegation(
        org_id=ctx.org_id, user_id=owner.id, delegate_id=delegate.id,
        starts_on=data.starts_on, ends_on=data.ends_on, note=(data.note or "").strip() or None,
    )  # fmt: skip
    with ctx.acting():
        session.add(row)
        await session.flush()
    await notifications.notify(
        session, ctx.org_id, [delegate.id], notifications.APPROVAL_DELEGATED,
        params={"name": owner.display_name, "from": f"{data.starts_on:%d.%m.%Y}",
                "to": f"{data.ends_on:%d.%m.%Y}", "path": "/approvals"},
    )  # fmt: skip
    return row


async def end(
    session: AsyncSession, ctx: ServiceContext, delegation_id: uuid.UUID
) -> ApprovalDelegation:
    """Ends it now; decisions already made stay."""
    row = await session.get(ApprovalDelegation, delegation_id)
    if row is None:
        raise NotFound("delegation not found")
    check_org(ctx, row.org_id)
    if row.user_id != ctx.user_id:
        require(ctx, APPROVALS_MANAGE)
    if row.ended_at is None:
        with ctx.acting():
            row.ended_at = utcnow()
            await session.flush()
    return row


async def listing(
    session: AsyncSession, ctx: ServiceContext, *, everyone: bool = False
) -> list[tuple[ApprovalDelegation, str, str]]:
    """(delegation, approver's name, deputy's name), latest first: the caller's own on either
    side, or (approval managers) all of the organization."""
    owner, deputy = aliased(User), aliased(User)
    query = (
        select(ApprovalDelegation, owner.display_name, deputy.display_name)
        .join(owner, owner.id == ApprovalDelegation.user_id)
        .join(deputy, deputy.id == ApprovalDelegation.delegate_id)
        .where(ApprovalDelegation.org_id == ctx.org_id)
        .order_by(ApprovalDelegation.starts_on.desc(), ApprovalDelegation.id)
        .limit(200)
    )
    if everyone:
        require(ctx, APPROVALS_MANAGE)
    else:
        query = query.where(
            or_(
                ApprovalDelegation.user_id == ctx.user_id,
                ApprovalDelegation.delegate_id == ctx.user_id,
            )
        )
    return [(d, a, b) for d, a, b in (await session.execute(query)).all()]


async def people(session: AsyncSession, ctx: ServiceContext) -> list[tuple[uuid.UUID, str]]:
    """Active users of the organization, to pick from."""
    rows = await session.execute(
        select(User.id, User.display_name)
        .where(User.org_id == ctx.org_id, User.is_active)
        .order_by(User.display_name, User.id)
    )
    return [(i, name) for i, name in rows.all()]

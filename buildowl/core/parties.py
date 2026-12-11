"""Company cards (core `Party`): one record per firm, roles are tags (subcontractor, supplier ...).

Names are unique in the org, case and surrounding space ignored. Modules extend a card with
their own tables (supplier profile ...) and never write `core_party` themselves.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.models import Party
from buildowl.core.permissions import PARTIES_READ, PARTIES_WRITE

PartyRole = Literal["subcontractor", "supplier", "consultant", "client", "other"]


Email = Annotated[str, Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class DuplicatePartyName(Conflict):
    code = "duplicate_party_name"


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("roles", check_fields=False)
    @classmethod
    def _unique_roles(cls, roles: list[PartyRole] | None) -> list[PartyRole] | None:
        return None if roles is None else sorted(set(roles))


class PartyCreate(_Input):
    name: Annotated[str, Field(min_length=1, max_length=300)]
    roles: list[PartyRole] = Field(default_factory=list[PartyRole])
    tax_no: Annotated[str, Field(max_length=20)] | None = None
    phone: Annotated[str, Field(max_length=50)] | None = None
    email: Email | None = None
    address: Annotated[str, Field(max_length=2000)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None


class PartyUpdate(_Input):
    """PATCH: only the fields sent change; null clears an optional field."""

    name: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    roles: list[PartyRole] | None = None
    tax_no: Annotated[str, Field(max_length=20)] | None = None
    phone: Annotated[str, Field(max_length=50)] | None = None
    email: Email | None = None
    address: Annotated[str, Field(max_length=2000)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None


async def _check_name(
    session: AsyncSession, ctx: ServiceContext, name: str, exclude: uuid.UUID | None = None
) -> None:
    query = select(Party.id).where(
        Party.org_id == ctx.org_id, func.lower(func.trim(Party.name)) == name.strip().lower()
    )
    if exclude is not None:
        query = query.where(Party.id != exclude)
    if await session.scalar(query.limit(1)) is not None:
        raise DuplicatePartyName(name)


async def get_party(session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID) -> Party:
    """Full card (contact details): needs core.parties.read."""
    require(ctx, PARTIES_READ)
    party = await session.get(Party, party_id)
    if party is None:
        raise NotFound("party not found")
    check_org(ctx, party.org_id)
    return party


async def create_party(session: AsyncSession, ctx: ServiceContext, data: PartyCreate) -> Party:
    require(ctx, PARTIES_WRITE)
    await _check_name(session, ctx, data.name)
    party = Party(org_id=ctx.org_id, **data.model_dump())
    with ctx.acting():
        session.add(party)
        await session.flush()
    return party


async def update_party(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID, data: PartyUpdate
) -> Party:
    require(ctx, PARTIES_WRITE)
    party = await get_party(session, ctx, party_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name") is None:
        changes.pop("name", None)  # the name cannot be cleared
    if changes.get("roles") is None:
        changes.pop("roles", None)
    if "name" in changes:
        await _check_name(session, ctx, changes["name"], exclude=party.id)
    with ctx.acting():
        for key, value in changes.items():
            setattr(party, key, value)
        await session.flush()
    return party

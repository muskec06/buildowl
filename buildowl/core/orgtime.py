"""Org-local calendar day (stored times are UTC; business days follow the org time zone)."""

from __future__ import annotations

import uuid
from datetime import date
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.db import utcnow
from buildowl.core.models import Org

DEFAULT_TZ = "Europe/Istanbul"


async def local_today(session: AsyncSession, org_id: uuid.UUID) -> date:
    org = await session.get(Org, org_id)
    return utcnow().astimezone(ZoneInfo(org.timezone if org else DEFAULT_TZ)).date()

"""The user list as Excel, as the web shows it (core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import accounts
from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import Spec, list_xlsx
from buildowl.core.listing import ListView
from buildowl.core.models import Org, Project
from buildowl.core.xlsx import Row

COLUMNS: Spec = {
    "display_name": ("admin.users.name", "text"),
    "email": ("admin.users.email", "text"),
    "access": ("admin.users.access", "text"),
    "status": ("admin.users.status", "text"),
    "totp": ("admin.users.totp", "text"),
    "last_login_at": ("admin.users.last_login", "date"),
}


async def accounts_xlsx(
    session: AsyncSession, ctx: ServiceContext, view: ListView,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = view.lang
    found = await accounts.list_accounts(session, ctx)
    roles = {r.code: r.name for r in await accounts.list_roles(session, ctx)}
    projects = await session.execute(
        select(Project.id, Project.code).where(Project.org_id == ctx.org_id)
    )
    project_codes = {i: code for i, code in projects}
    org = await session.get_one(Org, ctx.org_id)
    zone = ZoneInfo(org.timezone)

    def role(code: str) -> str:
        key = f"role.{code}"
        text = translate(key, lang)
        return roles.get(code, code) if text == key else text

    def status(a: accounts.Account) -> str:
        state = ("locked" if a.locked else "active") if a.user.is_active else "closed"
        return translate(f"admin.users.status.{state}", lang)

    rows: list[Row] = [
        {
            "display_name": a.user.display_name,
            "email": a.user.email,
            "access": ", ".join(
                [role(r) for r in a.roles]
                + [
                    f"{project_codes.get(p.project_id, '?')}: {role(p.role)}"
                    for p in a.project_roles
                ]
            ),
            "status": status(a),
            "totp": translate(f"admin.users.totp.{'on' if a.user.totp_enabled else 'off'}", lang),
            "last_login_at": a.user.last_login_at.astimezone(zone).date()
            if a.user.last_login_at
            else None,
        }
        for a in found
    ]
    return await list_xlsx(
        "admin.users", COLUMNS, rows, columns=columns, amounts=True, lang=lang, view=view
    )

"""Assistant tool `assistant.screens`: the screens the caller can open (usage help, D-136).

Module screens come from the enabled modules' menus (manifest), core screens from a short
fixed list; labels in both languages so the model answers with the menu names users see."""

from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.modules import enabled_modules
from buildowl.core.registry import registry

# (path, label key, permission or "" for everyone)
CORE_SCREENS: tuple[tuple[str, str, str], ...] = (
    ("/", "assistant.screen.home", ""),
    ("/approvals", "assistant.screen.approvals", ""),
    ("/account", "assistant.screen.account", ""),
    ("/settings/notifications", "assistant.screen.prefs", ""),
    ("/structure", "assistant.screen.structure", "core.structure.write"),
    ("/system", "assistant.screen.system", "core.system.read"),
    ("/admin/users", "assistant.screen.users", "core.users.manage"),
    ("/admin/projects", "assistant.screen.projects", "core.projects.manage"),
    ("/admin/settings", "assistant.screen.settings", "core.settings.manage"),
    ("/admin/cost-codes", "assistant.screen.cost_codes", "core.settings.manage"),
    ("/admin/approval-rules", "assistant.screen.approval_rules", "core.approvals.manage"),
    ("/admin/audit", "assistant.screen.audit", "core.audit.read"),
    ("/projects", "assistant.screen.overview", ""),
    ("/admin/modules", "assistant.screen.modules", "core.settings.manage"),
)


class ScreensQuery(BaseModel):
    pass


class ScreenOut(BaseModel):
    path: str
    label_tr: str
    label_en: str
    module: str  # "core" for the shell's own screens


class ScreensOut(BaseModel):
    screens: list[ScreenOut]


def _granted(ctx: ServiceContext, permission: str) -> bool:
    return (
        not permission
        or ctx.can(permission)
        or any(permission in perms for perms in ctx.project_permissions.values())
    )


def _screen(path: str, key: str, module: str) -> ScreenOut:
    return ScreenOut(path=path, label_tr=translate(key, "tr"), label_en=translate(key, "en"),
                     module=module)  # fmt: skip


async def screens(session: AsyncSession, ctx: ServiceContext, _query: ScreensQuery) -> ScreensOut:
    enabled = await enabled_modules(session, ctx.org_id)
    items = [_screen(p, k, "core") for p, k, perm in CORE_SCREENS if _granted(ctx, perm)]
    menus = sorted(
        ((item.order, m.name, item) for m in registry.modules.values() if m.name in enabled
         for item in m.menu if _granted(ctx, item.permission)),
        key=lambda x: (x[0], x[2].key),
    )  # fmt: skip
    items += [_screen(item.path, item.key, name) for _, name, item in menus]
    return ScreensOut(screens=items)

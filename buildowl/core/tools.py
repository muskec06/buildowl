"""Read-only tools declared in manifests (PROJECT.md section 10): one function serves both
its API endpoint and the assistant (Faz 11). Tools run with the caller's context; the
service behind each tool checks permissions and masks amounts as usual."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import NotFound, ServiceContext
from buildowl.core.modules import enabled_modules
from buildowl.core.registry import AssistantTool, Registry, registry, resolve

__all__ = ["call_tool", "describe_tools"]


async def _available(
    session: AsyncSession, ctx: ServiceContext, reg: Registry
) -> dict[str, AssistantTool]:
    enabled = await enabled_modules(session, ctx.org_id, reg)
    return {t.name: t for m in reg.modules.values() if m.name in enabled for t in m.assistant_tools}


def _visible(ctx: ServiceContext, tool: AssistantTool) -> bool:
    return ctx.can(tool.permission) or any(
        tool.permission in perms for perms in ctx.project_permissions.values()
    )


async def describe_tools(
    session: AsyncSession, ctx: ServiceContext, reg: Registry = registry
) -> list[dict[str, Any]]:
    """Tools the caller may use: name, description key, JSON schemas of input and output."""
    result: list[dict[str, Any]] = []
    for tool in (await _available(session, ctx, reg)).values():
        if not _visible(ctx, tool):
            continue
        result.append(
            {
                "name": tool.name,
                "description_key": tool.description_key,
                "input_schema": resolve(tool.input_model).model_json_schema(),
                "output_schema": resolve(tool.output_model).model_json_schema(),
                "web_path": tool.web_path,
            }
        )
    return sorted(result, key=lambda t: t["name"])


async def call_tool(
    session: AsyncSession,
    ctx: ServiceContext,
    name: str,
    args: dict[str, Any],
    reg: Registry = registry,
) -> BaseModel:
    """Validate `args` with the tool's input model and run it (pydantic errors propagate)."""
    tool = (await _available(session, ctx, reg)).get(name)
    if tool is None or not _visible(ctx, tool):
        raise NotFound(f"tool {name!r}")
    model: type[BaseModel] = resolve(tool.input_model)
    result: BaseModel = await resolve(tool.handler)(session, ctx, model.model_validate(args))
    return result

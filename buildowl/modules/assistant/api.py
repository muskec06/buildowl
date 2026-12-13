"""assistant HTTP endpoints under /api/v1/assistant/ (D-134)."""

from __future__ import annotations

from fastapi import APIRouter, status

from buildowl.core.api.common import ApiError
from buildowl.core.api.deps import ContextDep, SessionDep, UserDep
from buildowl.core.context import ServiceContext
from buildowl.core.models import Org, User
from buildowl.modules.assistant import chat, report, service
from buildowl.modules.assistant.providers import ProviderError, get_provider
from buildowl.modules.assistant.schemas import (
    ChatIn,
    ChatOut,
    ReportIn,
    ReportOut,
    ReportSectionOut,
    ToolLink,
    UsageOut,
)

router = APIRouter(prefix="/api/v1/assistant", tags=["assistant"])


async def _usage(session: SessionDep, ctx: ServiceContext) -> UsageOut:
    settings = await service.load_settings(session, ctx.org_id)
    today = await chat.usage(session, ctx, settings)
    return UsageOut(
        enabled=settings.enabled,
        available=get_provider() is not None,
        day=today.day,
        user_questions=today.user_questions,
        user_limit=today.user_limit,
        org_questions=today.org_questions,
        org_limit=today.org_limit,
        input_tokens=today.input_tokens,
        output_tokens=today.output_tokens,
    )


@router.get("/usage", response_model=UsageOut)
async def get_usage(session: SessionDep, ctx: ContextDep) -> UsageOut:
    return await _usage(session, ctx)


async def _locale(session: SessionDep, ctx: ServiceContext, user: User) -> str:
    locale = user.locale
    if locale is None:
        org = await session.get(Org, ctx.org_id)
        locale = org.locale if org is not None else "tr"
    return locale


@router.post("/chat", response_model=ChatOut)
async def post_chat(body: ChatIn, session: SessionDep, ctx: ContextDep, user: UserDep) -> ChatOut:
    locale = await _locale(session, ctx, user)
    try:
        answer = await chat.ask(
            session, ctx, body.question,
            provider=get_provider(), locale=locale[:2], project_id=body.project_id,
            history=[(h.role, h.text) for h in body.history],
        )  # fmt: skip
    except chat.AssistantOff:
        raise ApiError(status.HTTP_409_CONFLICT, "assistant_off") from None
    except chat.LimitReached as exc:
        raise ApiError(status.HTTP_429_TOO_MANY_REQUESTS, f"assistant_limit_{exc.scope}") from None
    except ProviderError:
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "assistant_provider") from None
    return ChatOut(
        answer=answer.text,
        tools=[ToolLink(**t) for t in answer.tools],
        unverified=answer.unverified,
        truncated=answer.truncated,
        stopped=answer.stopped,
        usage=await _usage(session, ctx),
    )


@router.post("/report", response_model=ReportOut)
async def post_report(
    body: ReportIn, session: SessionDep, ctx: ContextDep, user: UserDep
) -> ReportOut:
    """Period report draft (D-137); not saved."""
    if body.period_to < body.period_from:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_period")
    try:
        draft = await report.draft_report(
            session, ctx, body.project_id, body.period_from, body.period_to,
            locale=(await _locale(session, ctx, user))[:2],
            provider=get_provider() if body.summary else None, summary=body.summary,
        )  # fmt: skip
    except chat.AssistantOff:
        raise ApiError(status.HTTP_409_CONFLICT, "assistant_off") from None
    except chat.LimitReached as exc:
        raise ApiError(status.HTTP_429_TOO_MANY_REQUESTS, f"assistant_limit_{exc.scope}") from None
    except ProviderError:
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "assistant_provider") from None
    return ReportOut(
        title=draft.title,
        period_from=draft.period_from,
        period_to=draft.period_to,
        sections=[
            ReportSectionOut(key=s.key, title=s.title, lines=s.lines, web_path=s.web_path)
            for s in draft.sections
        ],
        summary=draft.summary,
        unverified=draft.unverified,
    )

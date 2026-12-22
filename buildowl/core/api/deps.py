"""FastAPI dependencies: database session per request, current user, service context."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from buildowl.core.auth import tokens
from buildowl.core.context import ServiceContext
from buildowl.core.models import User
from buildowl.core.permissions import load_context


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One transaction per request: committed on success, rolled back on error."""
    maker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with maker() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


# scope="function": the transaction ends before the response (and background tasks) go out. The
# default ("request") commits after them: a failed commit would still answer 200 (D-142).
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]


def unauthorized(code: str = "not_authenticated") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail={"code": code})


async def current_user(request: Request, session: SessionDep) -> User:
    token = request.cookies.get(tokens.COOKIE_NAME)
    if not token:
        raise unauthorized()
    try:
        claims = tokens.decode(token)
    except tokens.InvalidToken:
        raise unauthorized("invalid_session") from None
    user = await session.get(User, claims.user_id)
    if (
        user is None
        or not user.is_active
        or user.org_id != claims.org_id
        or user.token_version != claims.version
    ):
        raise unauthorized("invalid_session")
    request.state.user_id, request.state.org_id = user.id, user.org_id  # request log (ops)
    return user


UserDep = Annotated[User, Depends(current_user)]


async def current_context(user: UserDep, session: SessionDep) -> ServiceContext:
    if user.must_change_password:  # only the auth API works until the password is replaced
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "password_change_required"})
    return await load_context(session, user)


ContextDep = Annotated[ServiceContext, Depends(current_context)]

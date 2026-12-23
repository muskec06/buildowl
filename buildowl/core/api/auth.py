"""/api/v1/auth: login (password + TOTP, or OIDC), logout, profile and language, TOTP
enrolment, password change, forgotten password (core/auth/recovery.py).

Errors carry codes (`{"detail": {"code": ...}}`); the web app translates them (i18n).
"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from buildowl.core.api.common import ApiError
from buildowl.core.api.deps import SessionDep, UserDep, unauthorized
from buildowl.core.audit import acting_as, record_event
from buildowl.core.auth import oidc, passwords, recovery, second_factor, tokens, totp
from buildowl.core.auth.provider import AuthError, AuthFailure, Credentials, provider
from buildowl.core.config import cookie_secure, public_url
from buildowl.core.models import User
from buildowl.core.permissions import load_context

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(_In):
    email: str = Field(max_length=320)
    password: str = Field(max_length=512)
    otp: str | None = Field(default=None, max_length=40)  # app code or recovery code


class CodeIn(_In):
    code: str = Field(max_length=10)


class SecondFactorIn(_In):
    password: str = Field(max_length=512)
    code: str = Field(max_length=40)  # app code or recovery code


class PasswordIn(_In):
    current_password: str = Field(max_length=512)
    new_password: str = Field(max_length=512)


class ForgotIn(_In):
    email: str = Field(max_length=320)


class ResetIn(_In):
    token: str = Field(max_length=2000)
    new_password: str = Field(max_length=512)


class OwnSettingsIn(_In):
    """Own settings; name and e-mail are changed by an administrator."""

    locale: Literal["tr", "en"]


class AuthConfigOut(BaseModel):
    password_reset: bool  # the login screen offers "forgot my password"


class UserOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    email: str
    display_name: str
    locale: str | None
    totp_enabled: bool
    has_password: bool  # false: signs in with the company account only
    must_change_password: bool  # every other endpoint answers 403 until it is replaced


class MeOut(UserOut):
    recovery_codes_left: int
    permissions: list[str]
    project_permissions: dict[uuid.UUID, list[str]]


class RecoveryCodesOut(BaseModel):
    codes: list[str]  # shown once


class TotpSetupOut(BaseModel):
    secret: str
    uri: str


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id, org_id=user.org_id, email=user.email, display_name=user.display_name,
        locale=user.locale, totp_enabled=user.totp_enabled,
        has_password=user.password_hash is not None,
        must_change_password=user.must_change_password,
    )  # fmt: skip


def _set_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        tokens.COOKIE_NAME,
        tokens.issue(user.id, user.org_id, user.token_version),
        max_age=int(tokens.SESSION_TTL.total_seconds()),
        httponly=True,
        secure=cookie_secure(),
        samesite="lax",
        path="/",
    )


@router.post("/login")
async def login(data: LoginIn, response: Response, session: SessionDep) -> UserOut:
    try:
        user = await provider.authenticate(
            session, Credentials(data.email, data.password, data.otp)
        )
    except AuthError as exc:
        await session.commit()  # keep the failed-attempt counter and the audit row
        code = status.HTTP_423_LOCKED if exc.reason is AuthFailure.LOCKED else 401
        raise HTTPException(code, detail={"code": exc.reason.value}) from None
    _set_cookie(response, user)
    return _user_out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, user: UserDep, session: SessionDep) -> None:
    record_event(
        session, action="logout", entity="core_user", entity_id=str(user.id),
        org_id=user.org_id, user_id=user.id,
    )  # fmt: skip
    response.delete_cookie(tokens.COOKIE_NAME, path="/")


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(response: Response, user: UserDep, session: SessionDep) -> None:
    """Invalidate every session of this user (all devices)."""
    with acting_as(user.id):
        user.token_version += 1
        await session.flush()
    response.delete_cookie(tokens.COOKIE_NAME, path="/")


@router.get("/me")
async def me(user: UserDep, session: SessionDep) -> MeOut:
    ctx = await load_context(session, user)
    return MeOut(
        **_user_out(user).model_dump(),
        recovery_codes_left=await second_factor.left(session, user) if user.totp_enabled else 0,
        permissions=sorted(ctx.org_permissions),
        project_permissions={k: sorted(v) for k, v in ctx.project_permissions.items()},
    )


@router.patch("/me")
async def update_me(data: OwnSettingsIn, user: UserDep, session: SessionDep) -> UserOut:
    with acting_as(user.id):
        user.locale = data.locale
        await session.flush()
    return _user_out(user)


async def _confirm_identity(data: SecondFactorIn, user: User, session: SessionDep) -> None:
    if not user.totp_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "totp_not_enabled"})
    if not passwords.verify_password(
        user.password_hash, data.password
    ) or not await second_factor.verify(session, user, data.code):
        raise unauthorized("invalid_credentials")


@router.post("/totp/setup")
async def totp_setup(user: UserDep, session: SessionDep) -> TotpSetupOut:
    if user.totp_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "totp_already_enabled"})
    secret = totp.new_secret()
    with acting_as(user.id):
        user.totp_secret = totp.seal(secret)
        await session.flush()
    return TotpSetupOut(secret=secret, uri=totp.provisioning_uri(secret, user.email))


@router.post("/totp/confirm")
async def totp_confirm(data: CodeIn, user: UserDep, session: SessionDep) -> RecoveryCodesOut:
    """Turns two-step verification on; the answer holds the recovery codes."""
    if user.totp_enabled or not user.totp_secret:
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "totp_not_pending"})
    if not totp.verify_stored(user.totp_secret, data.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail={"code": "invalid_totp"})
    with acting_as(user.id):
        user.totp_enabled = True
        return RecoveryCodesOut(codes=await second_factor.new_codes(session, user))


@router.post("/totp/disable")
async def totp_disable(data: SecondFactorIn, user: UserDep, session: SessionDep) -> UserOut:
    with acting_as(user.id):
        await _confirm_identity(data, user, session)
        await second_factor.turn_off(session, user)
    return _user_out(user)


@router.post("/totp/recovery-codes")
async def new_recovery_codes(
    data: SecondFactorIn, user: UserDep, session: SessionDep
) -> RecoveryCodesOut:
    """New codes in place of the old ones, used or lost."""
    with acting_as(user.id):
        await _confirm_identity(data, user, session)
        return RecoveryCodesOut(codes=await second_factor.new_codes(session, user))


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    data: PasswordIn, response: Response, user: UserDep, session: SessionDep
) -> None:
    if not passwords.verify_password(user.password_hash, data.current_password):
        raise unauthorized("invalid_credentials")
    if data.new_password == data.current_password:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "same_password")
    new_hash = passwords.hash_password(data.new_password)
    with acting_as(user.id):
        user.password_hash = new_hash
        user.must_change_password = False
        user.token_version += 1  # other devices are signed out
        await session.flush()
    _set_cookie(response, user)


@router.get("/config")
async def auth_config() -> AuthConfigOut:
    """Public: what the login screen offers."""
    return AuthConfigOut(password_reset=recovery.available())


FORGOT_SECONDS = 0.4  # every answer takes this long, whether or not a mail goes out


@router.post("/password/forgot", status_code=status.HTTP_204_NO_CONTENT)
async def forgot_password(data: ForgotIn, session: SessionDep) -> None:
    """Always 204: the answer does not say whether the account exists."""
    if not recovery.available():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "password_reset_off"})
    started = time.monotonic()
    await recovery.request_reset(session, data.email)
    await session.commit()  # gives the connection back before the wait
    await asyncio.sleep(max(0.0, FORGOT_SECONDS - (time.monotonic() - started)))


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(data: ResetIn, session: SessionDep) -> None:
    try:
        await recovery.reset(session, data.token, data.new_password)
    except tokens.InvalidToken:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid_reset_token") from None


# --- OpenID Connect (D-128) -------------------------------------------------------------


class OidcConfigOut(BaseModel):
    enabled: bool
    label: str | None = None


def _redirect_uri(request: Request) -> str:
    base = public_url() or str(request.base_url).rstrip("/")
    return f"{base}/api/v1/auth/oidc/callback"


def _settings() -> oidc.Settings:
    settings = oidc.Settings.from_env()
    if settings is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "oidc_disabled"})
    return settings


@router.get("/oidc/config")
async def oidc_config() -> OidcConfigOut:
    """Public: whether the login screen shows the single sign-on button."""
    settings = oidc.Settings.from_env()
    if settings is None:
        return OidcConfigOut(enabled=False)
    return OidcConfigOut(enabled=True, label=settings.label)


@router.get("/oidc/start")
async def oidc_start(request: Request, next: str | None = None) -> RedirectResponse:
    """Send the browser to the identity provider; the flow's secrets wait in a cookie."""
    settings = _settings()
    try:
        doc = await oidc.discover(settings)
    except oidc.OidcError as exc:
        return RedirectResponse(f"/?sso_error={exc.code}", status.HTTP_303_SEE_OTHER)
    flow = oidc.new_flow(next)
    url = oidc.authorization_url(settings, doc, flow, _redirect_uri(request))
    response = RedirectResponse(url, status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        oidc.FLOW_COOKIE, oidc.flow_cookie(flow),
        max_age=int(oidc.FLOW_TTL.total_seconds()), httponly=True, secure=cookie_secure(),
        samesite="lax", path="/api/v1/auth/oidc",
    )  # fmt: skip
    return response


@router.get("/oidc/callback")
async def oidc_callback(
    request: Request, session: SessionDep, code: str | None = None, state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:  # fmt: skip
    """The provider sends the browser back here; success sets the session cookie."""
    settings = _settings()
    try:
        if error or not code:
            raise oidc.OidcError("oidc_denied")
        flow = oidc.read_flow(request.cookies.get(oidc.FLOW_COOKIE), state)
        doc = await oidc.discover(settings)
        token = await oidc.exchange(settings, doc, code, flow, _redirect_uri(request))
        claims = await oidc.verify_id_token(settings, doc, token, flow.nonce)
        user = await oidc.sign_in(session, settings, claims)
    except oidc.OidcError as exc:
        await session.commit()  # keep the audit row of a refused sign-in
        response = RedirectResponse(f"/?sso_error={exc.code}", status.HTTP_303_SEE_OTHER)
    else:
        response = RedirectResponse(flow.next_path, status.HTTP_303_SEE_OTHER)
        _set_cookie(response, user)
    response.delete_cookie(oidc.FLOW_COOKIE, path="/api/v1/auth/oidc")
    return response

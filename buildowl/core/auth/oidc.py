"""OpenID Connect sign-in (D-128): authorization code flow with PKCE, state and nonce.

The identity provider (Microsoft Entra, Google Workspace, Keycloak, ...) is set in the
environment (`config.oidc_settings`). Users are matched by e-mail; a user is created on first
sign-in only when `BUILDOWL_OIDC_AUTO_CREATE=1` and the domain is allowed (no roles: an admin
grants them). Local password sign-in stays available. Every attempt is audited.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, cast
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import config
from buildowl.core.audit import acting_as, record_event
from buildowl.core.db import utcnow
from buildowl.core.models import Org, User

FLOW_COOKIE = "bo_oidc"
FLOW_TTL = timedelta(minutes=10)
_FLOW_AUDIENCE = "buildowl-oidc-flow"
CACHE_SECONDS = 3600
ALGORITHMS = ("RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512")
LEEWAY = 60  # seconds of clock skew tolerated on exp / iat


class OidcError(Exception):
    """A refused sign-in; `code` goes to the login screen (i18n `error.<code>`)."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code


@dataclass(frozen=True, slots=True)
class Settings:
    issuer: str
    client_id: str
    client_secret: str
    label: str
    allowed_domains: tuple[str, ...]
    auto_create: bool
    org_id: uuid.UUID | None

    @classmethod
    def from_env(cls) -> Settings | None:
        raw = config.oidc_settings()
        if raw is None:
            return None
        domains = tuple(d.strip().lower() for d in raw["allowed_domains"].split(",") if d.strip())
        return cls(
            issuer=raw["issuer"], client_id=raw["client_id"],
            client_secret=raw["client_secret"], label=raw["label"], allowed_domains=domains,
            auto_create=raw["auto_create"] == "1",
            org_id=uuid.UUID(raw["org_id"]) if raw["org_id"] else None,
        )  # fmt: skip


@dataclass(frozen=True, slots=True)
class Flow:
    state: str
    nonce: str
    verifier: str
    next_path: str


@dataclass(frozen=True, slots=True)
class Claims:
    subject: str
    email: str
    name: str


# --- HTTP (replaceable in tests: no network) ------------------------------------------

client_factory: Callable[[], httpx.AsyncClient] = lambda: httpx.AsyncClient(timeout=10)  # noqa: E731
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def clear_cache() -> None:
    _cache.clear()


async def _get_json(url: str, *, fresh: bool = False) -> dict[str, Any]:
    hit = _cache.get(url)
    if hit is not None and not fresh and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    try:
        async with client_factory() as client:
            response = await client.get(url)
            response.raise_for_status()
            body = cast(dict[str, Any], response.json())
    except (httpx.HTTPError, ValueError) as exc:
        raise OidcError("oidc_provider", f"GET {url}: {exc}") from None
    _cache[url] = (time.monotonic(), body)
    return body


async def discover(settings: Settings) -> dict[str, Any]:
    doc = await _get_json(f"{settings.issuer}/.well-known/openid-configuration")
    if str(doc.get("issuer", "")).rstrip("/") != settings.issuer:
        raise OidcError("oidc_provider", "issuer in the discovery document does not match")
    return doc


# --- the flow --------------------------------------------------------------------------


def safe_next(path: str | None) -> str:
    """Only same-site paths: "/contract" yes; "//evil", "https://..." or "\\x" no."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    return path


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def new_flow(next_path: str | None) -> Flow:
    return Flow(
        state=secrets.token_urlsafe(24), nonce=secrets.token_urlsafe(24),
        verifier=secrets.token_urlsafe(48), next_path=safe_next(next_path),
    )  # fmt: skip


def challenge(verifier: str) -> str:
    return _b64(hashlib.sha256(verifier.encode()).digest())


def authorization_url(settings: Settings, doc: dict[str, Any], flow: Flow, redirect: str) -> str:
    query = urlencode({
        "response_type": "code", "client_id": settings.client_id, "redirect_uri": redirect,
        "scope": "openid email profile", "state": flow.state, "nonce": flow.nonce,
        "code_challenge": challenge(flow.verifier), "code_challenge_method": "S256",
    })  # fmt: skip
    return f"{doc['authorization_endpoint']}?{query}"


def flow_cookie(flow: Flow) -> str:
    """The flow's secrets, signed with the session key; lives in an HttpOnly cookie."""
    now = int(time.time())
    payload = {
        "aud": _FLOW_AUDIENCE, "iat": now, "exp": now + int(FLOW_TTL.total_seconds()),
        "state": flow.state, "nonce": flow.nonce, "verifier": flow.verifier,
        "next": flow.next_path,
    }  # fmt: skip
    return jwt.encode(payload, config.secret_key(), algorithm="HS256")


def read_flow(cookie: str | None, state: str | None) -> Flow:
    if not cookie or not state:
        raise OidcError("oidc_state")
    try:
        data = jwt.decode(
            cookie, config.secret_key(), algorithms=["HS256"], audience=_FLOW_AUDIENCE
        )
    except jwt.PyJWTError:
        raise OidcError("oidc_state") from None
    if not secrets.compare_digest(str(data["state"]), state):
        raise OidcError("oidc_state")
    return Flow(data["state"], data["nonce"], data["verifier"], safe_next(data["next"]))


async def exchange(
    settings: Settings, doc: dict[str, Any], code: str, flow: Flow, redirect: str
) -> str:
    """Code → ID token at the token endpoint (client_secret_post; PKCE verifier)."""
    form = {
        "grant_type": "authorization_code", "code": code, "redirect_uri": redirect,
        "client_id": settings.client_id, "code_verifier": flow.verifier,
    }  # fmt: skip
    if settings.client_secret:
        form["client_secret"] = settings.client_secret
    try:
        async with client_factory() as client:
            response = await client.post(str(doc["token_endpoint"]), data=form)
            response.raise_for_status()
            token = response.json().get("id_token")
    except (httpx.HTTPError, ValueError) as exc:
        raise OidcError("oidc_exchange", str(exc)) from None
    if not isinstance(token, str):
        raise OidcError("oidc_exchange", "no id_token in the token response")
    return token


async def _signing_key(doc: dict[str, Any], token: str) -> tuple[Any, str]:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise OidcError("oidc_token") from None
    alg, kid = header.get("alg"), header.get("kid")
    if alg not in ALGORITHMS:  # never "none" or a shared-secret algorithm
        raise OidcError("oidc_token", f"algorithm {alg!r} not allowed")
    for fresh in (False, True):  # a rotated key: fetch the set once more
        keys = (await _get_json(str(doc["jwks_uri"]), fresh=fresh)).get("keys", [])
        for raw in keys:
            if kid is None or raw.get("kid") == kid:
                try:
                    return jwt.PyJWK(raw, algorithm=alg).key, alg
                except jwt.PyJWTError:
                    continue
    raise OidcError("oidc_token", "signing key not found")


async def verify_id_token(
    settings: Settings, doc: dict[str, Any], token: str, nonce: str
) -> Claims:
    key, alg = await _signing_key(doc, token)
    try:
        data = jwt.decode(
            token, key, algorithms=[alg], audience=settings.client_id, issuer=settings.issuer,
            leeway=LEEWAY, options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )  # fmt: skip
    except jwt.PyJWTError as exc:
        raise OidcError("oidc_token", str(exc)) from None
    if not secrets.compare_digest(str(data.get("nonce", "")), nonce):
        raise OidcError("oidc_token", "nonce mismatch")
    email = str(data.get("email") or "").strip()
    if not email or data.get("email_verified") is False:
        raise OidcError("oidc_email")
    return Claims(subject=str(data["sub"]), email=email, name=str(data.get("name") or email))


# --- the user --------------------------------------------------------------------------


def _domain_ok(settings: Settings, email: str) -> bool:
    if not settings.allowed_domains:
        return True
    return email.rsplit("@", 1)[-1].lower() in settings.allowed_domains


async def _org_for_new_user(session: AsyncSession, settings: Settings) -> uuid.UUID:
    if settings.org_id is not None:
        return settings.org_id
    orgs = list(await session.scalars(select(Org.id).limit(2)))
    if len(orgs) != 1:
        raise OidcError("oidc_unknown_user", "set BUILDOWL_OIDC_ORG_ID with several orgs")
    return orgs[0]


def _refuse(session: AsyncSession, claims: Claims, reason: str, user: User | None = None) -> None:
    record_event(
        session, action="login_failed", entity="core_user",
        entity_id=str(user.id) if user else claims.email.lower(),
        org_id=user.org_id if user else None, user_id=user.id if user else None,
        changes={"reason": reason, "method": "oidc"},
    )  # fmt: skip
    raise OidcError(reason)


async def sign_in(session: AsyncSession, settings: Settings, claims: Claims) -> User:
    email = claims.email.lower()
    user = await session.scalar(select(User).where(func.lower(User.email) == email))
    if not _domain_ok(settings, email):
        _refuse(session, claims, "oidc_domain", user)
    if user is None:
        if not settings.auto_create or not settings.allowed_domains:
            _refuse(session, claims, "oidc_unknown_user")
        user = User(
            org_id=await _org_for_new_user(session, settings), email=claims.email,
            display_name=claims.name[:200], password_hash=None,
        )  # fmt: skip
        session.add(user)
        await session.flush()
    assert user is not None
    if not user.is_active:
        _refuse(session, claims, "oidc_inactive", user)
    with acting_as(user.id):
        user.failed_logins = 0
        user.last_login_at = utcnow()
        if user.must_change_password:  # a password only the administrator knows: drop it
            user.password_hash, user.must_change_password = None, False
        await session.flush()
        record_event(
            session, action="login", entity="core_user", entity_id=str(user.id),
            org_id=user.org_id, user_id=user.id, changes={"method": "oidc"},
        )  # fmt: skip
    return user

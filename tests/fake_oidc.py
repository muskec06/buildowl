"""A fake OpenID Connect provider for tests and e2e (no network, no real accounts).

pytest drives it through `transport()` (an httpx MockTransport); e2e runs it as a small
HTTP server: `uv run python -m tests.fake_oidc --port 8099 --email e2e@example.com`.
It checks what a real provider would: client id, redirect URI, PKCE verifier and client
secret, and signs ID tokens with a fresh RSA key (RS256)."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

CLIENT_ID = "buildowl-test"
CLIENT_SECRET = "fake-client-secret"  # a test value, not a real credential


@dataclass
class FakeProvider:
    issuer: str = "https://idp.example.com"
    email: str = "kullanici@example.com"
    name: str = "Örnek Kullanıcı"
    email_verified: bool = True
    # per-test tampering of the next ID token: claim overrides, or a foreign signing key
    overrides: dict[str, Any] = field(default_factory=dict[str, Any])
    foreign_key: bool = False
    codes: dict[str, dict[str, str]] = field(default_factory=dict[str, dict[str, str]])

    def __post_init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    # --- endpoints ---------------------------------------------------------------------

    def discovery(self) -> dict[str, Any]:
        return {
            "issuer": self.issuer,
            "authorization_endpoint": f"{self.issuer}/authorize",
            "token_endpoint": f"{self.issuer}/token",
            "jwks_uri": f"{self.issuer}/jwks",
            "response_types_supported": ["code"],
            "id_token_signing_alg_values_supported": ["RS256"],
        }

    def jwks(self) -> dict[str, Any]:
        jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
        return {"keys": [jwk | {"kid": "k1", "use": "sig", "alg": "RS256"}]}

    def authorize(self, query: dict[str, str]) -> str:
        """Signs the configured user in at once; returns where the browser goes next."""
        if query.get("client_id") != CLIENT_ID or query.get("response_type") != "code":
            raise ValueError("bad authorization request")
        if query.get("code_challenge_method") != "S256":
            raise ValueError("PKCE S256 required")
        code = secrets.token_urlsafe(16)
        self.codes[code] = {
            "nonce": query.get("nonce", ""), "challenge": query["code_challenge"],
            "redirect_uri": query["redirect_uri"],
        }  # fmt: skip
        sep = "&" if "?" in query["redirect_uri"] else "?"
        return f"{query['redirect_uri']}{sep}{urlencode({'code': code, 'state': query['state']})}"

    def token(self, form: dict[str, str]) -> tuple[int, dict[str, Any]]:
        grant = self.codes.pop(form.get("code", ""), None)
        if grant is None or form.get("redirect_uri") != grant["redirect_uri"]:
            return 400, {"error": "invalid_grant"}
        if form.get("client_id") != CLIENT_ID or form.get("client_secret") != CLIENT_SECRET:
            return 401, {"error": "invalid_client"}
        digest = hashlib.sha256(form.get("code_verifier", "").encode()).digest()
        if base64.urlsafe_b64encode(digest).rstrip(b"=").decode() != grant["challenge"]:
            return 400, {"error": "invalid_grant"}
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": self.issuer, "aud": CLIENT_ID, "sub": f"sub-{self.email}", "iat": now,
            "exp": now + 300, "nonce": grant["nonce"], "email": self.email,
            "email_verified": self.email_verified, "name": self.name,
        }  # fmt: skip
        claims |= self.overrides
        key = self.other_key if self.foreign_key else self.key
        token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})
        return 200, {"id_token": token, "access_token": "x", "token_type": "Bearer"}

    # --- pytest: an httpx transport ----------------------------------------------------

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path.endswith("/.well-known/openid-configuration"):
                return httpx.Response(200, json=self.discovery())
            if path.endswith("/jwks"):
                return httpx.Response(200, json=self.jwks())
            if path.endswith("/token"):
                form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
                code, body = self.token(form)
                return httpx.Response(code, json=body)
            return httpx.Response(404)

        return httpx.MockTransport(handle)


# --- e2e: a tiny HTTP server ---------------------------------------------------------------


def serve(host: str, port: int, email: str) -> None:
    provider = FakeProvider(issuer=f"http://{host}:{port}", email=email)

    class Handler(BaseHTTPRequestHandler):
        def _json(self, code: int, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if url.path == "/.well-known/openid-configuration":
                return self._json(200, provider.discovery())
            if url.path == "/jwks":
                return self._json(200, provider.jwks())
            if url.path == "/authorize":
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                try:
                    target = provider.authorize(query)
                except (KeyError, ValueError):
                    return self._json(400, {"error": "invalid_request"})
                self.send_response(302)
                self.send_header("Location", target)
                self.end_headers()
                return None
            return self._json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
            if urlparse(self.path).path == "/token":
                return self._json(*provider.token(form))
            return self._json(404, {"error": "not_found"})

        def log_message(self, format: str, *args: Any) -> None:
            pass

    # Another host name (Android emulator) reaches this machine on its loopback address as well.
    bind = host if host == "127.0.0.1" else "0.0.0.0"
    ThreadingHTTPServer((bind, port), Handler).serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8099)
    parser.add_argument("--email", default="kullanici@example.com")
    args = parser.parse_args()
    serve(args.host, args.port, args.email)

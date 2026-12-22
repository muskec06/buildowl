from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from buildowl.core.auth import passwords, secretbox, tokens, totp


def test_password_hash_and_verify() -> None:
    h = passwords.hash_password("correct horse battery")
    assert h.startswith("$argon2id$")
    assert passwords.verify_password(h, "correct horse battery")
    assert not passwords.verify_password(h, "wrong")
    assert not passwords.verify_password(None, "x")
    assert not passwords.verify_password("not-a-hash", "x")
    with pytest.raises(passwords.WeakPassword):
        passwords.hash_password("short")


def test_totp_window() -> None:
    secret = totp.new_secret()
    now = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
    code = totp.current_code(secret, now)
    assert totp.verify(secret, code, now)
    assert totp.verify(secret, code, now + timedelta(seconds=30))  # one step tolerance
    assert not totp.verify(secret, code, now + timedelta(minutes=5))
    assert not totp.verify(secret, "abc", now)
    assert not totp.verify(None, code, now)
    assert "issuer=BuildOwl" in totp.provisioning_uri(secret, "a@example.com")


def test_token_roundtrip_and_tamper() -> None:
    uid, oid = uuid.uuid4(), uuid.uuid4()
    claims = tokens.decode(tokens.issue(uid, oid, 3))
    assert (claims.user_id, claims.org_id, claims.version) == (uid, oid, 3)
    assert claims.expires_at.tzinfo is not None
    token = tokens.issue(uid, oid, 0)
    with pytest.raises(tokens.InvalidToken):
        tokens.decode(token[:-2] + ("aa" if not token.endswith("aa") else "bb"))
    expired = tokens.issue(uid, oid, 0, now=datetime.now(UTC) - timedelta(days=2))
    with pytest.raises(tokens.InvalidToken):
        tokens.decode(expired)


def test_sealed_secrets_need_the_same_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUILDOWL_SECRET_KEY", "a" * 40)
    secret = totp.new_secret()
    stored = totp.seal(secret)
    assert secret not in stored and stored != totp.seal(secret) and len(stored) <= 255
    code = totp.current_code(secret)
    assert totp.verify_stored(stored, code) and not totp.verify_stored(None, code)
    assert not totp.verify_stored(secret, code)  # a plain one is never accepted
    with pytest.raises(secretbox.Unreadable):
        secretbox.unseal(stored, "other")
    monkeypatch.setenv("BUILDOWL_SECRET_KEY", "b" * 40)
    assert not totp.verify_stored(stored, code)

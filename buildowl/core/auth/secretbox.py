"""Secrets the server must read back (one-time password seeds), encrypted in the database
(D-167): a copy of the database or a backup alone does not give them away.

The key is derived from BUILDOWL_SECRET_KEY; changing that key makes the stored secrets
unreadable, and their users enrol again.
"""

from __future__ import annotations

import base64
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from buildowl.core.config import secret_key

PREFIX = "f1:"  # format and key derivation; a later scheme gets its own


class Unreadable(ValueError):
    """Not sealed, damaged, or sealed under another BUILDOWL_SECRET_KEY."""


@lru_cache(maxsize=4)
def _box(key: str, purpose: str) -> Fernet:
    derived = HKDF(
        algorithm=hashes.SHA256(), length=32, salt=None, info=f"buildowl/{purpose}".encode()
    ).derive(key.encode())
    return Fernet(base64.urlsafe_b64encode(derived))


def seal(secret: str, purpose: str) -> str:
    return PREFIX + _box(secret_key(), purpose).encrypt(secret.encode()).decode()


def unseal(stored: str, purpose: str) -> str:
    if not stored.startswith(PREFIX):
        raise Unreadable("not a sealed value")
    try:
        token = stored.removeprefix(PREFIX).encode()
        return _box(secret_key(), purpose).decrypt(token).decode()
    except InvalidToken:
        raise Unreadable("damaged, or sealed under another BUILDOWL_SECRET_KEY") from None

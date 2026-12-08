"""Credential encryption at rest (provider API keys).

Keys are encrypted with Fernet before storage. The encryption key comes from
``CREDENTIAL_ENCRYPTION_KEY`` (a urlsafe-base64 Fernet key). When it is not
set, a key is deterministically derived from ``SECRET_KEY`` so local
development works without extra setup; in production a missing explicit key
is a warning only when DEBUG/dev mode is on (see settings), mirroring the
existing SECRET_KEY policy, and the derived key still never leaves the server.

Plaintext secrets are never returned by ``app.core.crypto`` helpers used for
API responses: use :func:`mask_secret` for display and store only ciphertext.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import os

logger = logging.getLogger(__name__)


def _fernet_key() -> bytes:
    explicit = os.getenv("CREDENTIAL_ENCRYPTION_KEY", "").strip()
    if explicit:
        return explicit.encode()
    # Dev fallback: derive a stable Fernet key from SECRET_KEY. This keeps
    # previously stored ciphertext decryptable across restarts in local dev.
    from app.core.config import settings

    material = (settings.secret_key or "dev-only-change-me").encode()
    return base64.urlsafe_b64encode(hashlib.sha256(material).digest())


_fernet = None


def _get_fernet():
    global _fernet
    if _fernet is None:
        from cryptography.fernet import Fernet

        _fernet = Fernet(_fernet_key())
    return _fernet


def encrypt_secret(plaintext: str | None) -> str | None:
    if plaintext is None or plaintext == "":
        return None
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except Exception:  # wrong key / corrupted value — caller surfaces a clear error
        logger.warning("Failed to decrypt stored credential (wrong key or corrupted value)")
        return None


def mask_secret(plaintext: str | None) -> str | None:
    """Display-safe hint: last 4 chars only. Never call on ciphertext for APIs
    that must not reveal even a hint — routers use ``has_credential`` instead."""
    if not plaintext:
        return None
    return f"…{plaintext[-4:]}" if len(plaintext) >= 4 else "…"

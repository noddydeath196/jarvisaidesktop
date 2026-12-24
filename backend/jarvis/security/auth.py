"""Local communication authentication and secret protection helpers."""

from __future__ import annotations

import hmac
import os
import secrets

from ..configuration.paths import token_path


def get_or_create_token() -> str:
    """Return the per-install backend token.

    Electron passes JARVIS_TOKEN when it starts the backend. When the backend is
    started directly (development), a random token is generated once and kept
    in the user config directory with owner-only permissions.
    """
    env = os.environ.get("JARVIS_TOKEN")
    if env:
        return env
    path = token_path()
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        if len(token) >= 32:
            return token
    token = secrets.token_urlsafe(48)
    path.write_text(token, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return token


def token_matches(candidate: str | None) -> bool:
    if not candidate:
        return False
    expected = get_or_create_token()
    return hmac.compare_digest(candidate, expected)


def load_or_create_local_key() -> bytes:
    """Key used for local encryption of sensitive memory (Windows DPAPI wraps it)."""
    key_file = token_path().parent / ".local_key"
    if key_file.exists():
        return key_file.read_bytes()
    key = secrets.token_bytes(32)
    key_file.write_bytes(key)
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    return key


def mask_secret(value: str) -> str:
    if len(value) <= 4:
        return "****"
    return value[:2] + "****" + value[-2:]

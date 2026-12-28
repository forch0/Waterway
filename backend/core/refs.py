"""Unguessable public references for user-facing identifiers."""

import secrets

_REF_LEN = 20


def generate_public_ref(prefix: str = "") -> str:
    """Return e.g. ``bk_Xk2Qz9...`` — URL-safe, non-sequential, ~120 bits."""
    return f"{prefix}{secrets.token_urlsafe(_REF_LEN)[:_REF_LEN]}"

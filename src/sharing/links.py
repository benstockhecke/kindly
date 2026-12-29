"""
Links with an access code (ADR-0033).

The link carries a random token (256 bits); the database keeps only its
sha256, so a stolen database backup opens no link. The access code (8
characters from an alphabet without look-alikes, about 40 bits) is hashed
like a password and has to be passed on separately, e.g. by phone: a
forwarded or leaked email alone opens nothing. After MAX_CODE_ATTEMPTS
wrong codes the link is locked.
"""

from __future__ import annotations

import hashlib
import secrets

from django.contrib.auth.hashers import check_password, make_password

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def readable(code: str) -> str:
    """ABCD-EFGH: easier to read out and type."""
    return f"{code[:4]}-{code[4:]}"


def normalise(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch in ALPHABET)


def hash_code(code: str) -> str:
    return make_password(normalise(code))


def code_is_right(code: str, hashed: str) -> bool:
    return bool(hashed) and check_password(normalise(code), hashed)

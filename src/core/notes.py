"""
Encryption of diary notes (ADR-0041).

Free text about one's mental health is the most sensitive thing kindly
stores. It is encrypted with ChaCha20-Poly1305 (``cryptography``) under a
key that the web process (to show it to the person) and the worker (for a
future assistant the person switches on) hold, never in plain text in the
database, its backups or the raw data.

The associated data binds every ciphertext to its subject (pseudonym) and
entry, so a ciphertext copied into another row does not decrypt. Not
end-to-end: the server can read the notes. That is deliberate, so that a
future assistant can read them when the person allows it (ADR-0041).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from functools import cache

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from django.conf import settings

CONTEXT = b"kindly/diary-note/v1"


class NoteKeyError(Exception):
    """No key to encrypt or decrypt (not configured for this process)."""


@cache
def _keys(lines: tuple) -> dict:
    keys = {}
    for line in lines:
        raw = base64.urlsafe_b64decode(line)
        if len(raw) != 32:
            raise NoteKeyError("a note key must have 32 bytes")
        keys[hashlib.sha256(raw).hexdigest()[:16]] = raw
    return keys


def _all() -> dict:
    if not settings.KINDLY_NOTE_KEYS:
        raise NoteKeyError("no note key configured")
    return _keys(tuple(settings.KINDLY_NOTE_KEYS))


def _aad(subject_id, ref: str, kid: str) -> bytes:
    return b"|".join([CONTEXT, str(subject_id).encode(), ref.encode(), kid.encode()])


def encrypt(data: dict, *, subject_id, ref: str) -> dict:
    """{"kid", "nonce", "ct"} (base64) for storing in a raw record."""
    kid, key = next(iter(_all().items()))
    nonce = os.urandom(12)
    plaintext = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    ct = ChaCha20Poly1305(key).encrypt(nonce, plaintext, _aad(subject_id, ref, kid))
    return {"kid": kid, "nonce": base64.b64encode(nonce).decode(), "ct": base64.b64encode(ct).decode()}


def encrypt_stable(data: dict, *, subject_id, ref: str) -> dict:
    """Like ``encrypt``, but the same text gives the same box (ADR-0177): the nonce is derived from key, binding and
    text (synthetic IV, as in SIV). For data fetched again and again (a task's title at every sync), so an unchanged
    text does not look changed. It reveals only whether two boxes of the same binding hold the same text."""
    import hmac

    kid, key = next(iter(_all().items()))
    plaintext = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    aad = _aad(subject_id, ref, kid)
    nonce = hmac.new(key, b"stable-nonce|" + aad + b"|" + plaintext, hashlib.sha256).digest()[:12]
    ct = ChaCha20Poly1305(key).encrypt(nonce, plaintext, aad)
    return {"kid": kid, "nonce": base64.b64encode(nonce).decode(), "ct": base64.b64encode(ct).decode()}


def decrypt(box: dict, *, subject_id, ref: str) -> dict:
    key = _all().get(box.get("kid"))
    if key is None:
        raise NoteKeyError("unknown note key")
    plaintext = ChaCha20Poly1305(key).decrypt(
        base64.b64decode(box["nonce"]), base64.b64decode(box["ct"]), _aad(subject_id, ref, box["kid"])
    )
    return json.loads(plaintext)


UNREADABLE = {"unreadable": True}


def is_box(value) -> bool:
    return isinstance(value, dict) and {"kid", "nonce", "ct"} <= set(value)


def for_export(box, *, subject_id, ref: str) -> dict:
    """The content of a box for the person's own export, or {"unreadable": true} with a warning in the
    log (without content): a missing key must show, not end as an empty text (test of 2026-12-07, DB-04)."""
    if not box:
        return {}
    try:
        return decrypt(box, subject_id=subject_id, ref=ref)
    except Exception as error:  # noqa: BLE001
        import logging

        logging.getLogger("kindly.export").warning(
            "export: a box could not be read (%s, %s)", type(error).__name__, ref.split("-")[0]
        )
        return dict(UNREADABLE)

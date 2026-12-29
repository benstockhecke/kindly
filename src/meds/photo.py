"""
The photo of a package (ADR-0064). Untrusted input like a document
(ADR-0044): only JPEG and PNG by their first bytes, decoded and written again
without metadata (place and time of the photo), at most 1600 px on the long
side, then encrypted.
"""

from __future__ import annotations

import base64
import io
import os

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

from core import notes
from documents import store

from .models import MedicationPhoto

LONG_SIDE = 1600
Refused = store.Refused


def _ref(photo) -> str:
    return f"medphoto-{photo.uid}"


def prepared(data: bytes) -> bytes:
    """A JPEG without metadata, not larger than needed to read a package."""
    cleaned, mime = store.cleaned(data)
    if mime == store.PDF:
        raise Refused("type")
    from PIL import Image

    with Image.open(io.BytesIO(cleaned)) as image:
        image = image.convert("RGB")
        image.thumbnail((LONG_SIDE, LONG_SIDE))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=85)
    return out.getvalue()


def attach(med, data: bytes) -> MedicationPhoto:
    """Replace the photo of a medication."""
    jpeg = prepared(data)
    MedicationPhoto.objects.filter(medication=med).delete()
    photo = MedicationPhoto(
        subject_id=med.subject_id, medication=med, mime=store.JPEG, size=len(jpeg), reading={"status": "pending"}
    )  # the worker reads the package (ADR-0065)
    key, nonce = os.urandom(32), os.urandom(12)
    photo.key_box = notes.encrypt({"key": base64.b64encode(key).decode()}, subject_id=med.subject_id, ref=_ref(photo))
    photo.nonce = nonce
    photo.content = ChaCha20Poly1305(key).encrypt(nonce, jpeg, _ref(photo).encode())
    photo.save()
    return photo


def opened(photo) -> bytes:
    box = notes.decrypt(photo.key_box, subject_id=photo.subject_id, ref=_ref(photo))
    key = base64.b64decode(box["key"])
    return ChaCha20Poly1305(key).decrypt(bytes(photo.nonce), bytes(photo.content), _ref(photo).encode())

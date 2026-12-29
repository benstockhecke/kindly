"""
Storing and opening documents (ADR-0044). Files are untrusted input: only
PDF, JPEG and PNG, recognised by their first bytes, never by name; images
are decoded and written again without metadata (place and time of a photo);
PDFs are kept as they are and only opened in the worker.
"""

from __future__ import annotations

import base64
import io
import os

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

from core import notes

MAX_BYTES = 20 * 1024 * 1024
PDF, JPEG, PNG = "application/pdf", "image/jpeg", "image/png"


class Refused(Exception):
    pass


def kind_of(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        return PDF
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    raise Refused("type")


def cleaned(data: bytes) -> tuple[bytes, str]:
    """(bytes to store, media type). Images lose their metadata."""
    if len(data) > MAX_BYTES:
        raise Refused("size")
    mime = kind_of(data)
    if mime == PDF:
        return data, mime
    from PIL import Image, ImageOps

    Image.MAX_IMAGE_PIXELS = 60_000_000  # a large phone photo; more is refused
    try:
        with Image.open(io.BytesIO(data)) as image:
            # Pillow itself refuses only from twice the limit (U-4): checked before anything is decoded
            if image.size[0] * image.size[1] > Image.MAX_IMAGE_PIXELS:
                raise Refused("image")
            image.load()
            image = ImageOps.exif_transpose(image)
            out = io.BytesIO()
            if mime == JPEG:
                image.convert("RGB").save(out, "JPEG", quality=90)
            else:
                image.save(out, "PNG")
    except Exception as exc:  # noqa: BLE001 - any decoding problem: not a picture we keep
        raise Refused("image") from exc
    return out.getvalue(), mime


def _ref(document) -> str:
    return f"document-{document.uid}"


def seal(document, data: bytes, note: str = "") -> None:
    """Encrypt ``data`` into the document (before saving it)."""
    key = os.urandom(32)
    nonce = os.urandom(12)
    document.key_box = notes.encrypt(
        {"key": base64.b64encode(key).decode(), "note": note}, subject_id=document.subject_id, ref=_ref(document)
    )
    document.nonce = nonce
    document.content = ChaCha20Poly1305(key).encrypt(nonce, data, _ref(document).encode())


def opened(document) -> tuple[bytes, str]:
    """(file, note)."""
    box = notes.decrypt(document.key_box, subject_id=document.subject_id, ref=_ref(document))
    key = base64.b64decode(box["key"])
    data = ChaCha20Poly1305(key).decrypt(bytes(document.nonce), bytes(document.content), _ref(document).encode())
    return data, box.get("note", "")


def note_of(document) -> str:
    try:
        return notes.decrypt(document.key_box, subject_id=document.subject_id, ref=_ref(document)).get("note", "")
    except Exception:  # noqa: BLE001
        return ""


def replace_note(document, note: str) -> None:
    box = notes.decrypt(document.key_box, subject_id=document.subject_id, ref=_ref(document))
    box["note"] = note
    document.key_box = notes.encrypt(box, subject_id=document.subject_id, ref=_ref(document))

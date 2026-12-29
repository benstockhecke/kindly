"""
The profile picture (ADR-0032): optional, shown only to the person.

No image library: the file is checked by its first bytes (JPEG, PNG or
WebP only; never SVG, which can carry scripts) and stored without its
metadata. Photos often carry where and when they were taken (EXIF, XMP);
those blocks are cut out, the picture itself stays as it was. The browser
scales it.
"""

from __future__ import annotations

import struct

MAX_BYTES = 2 * 1024 * 1024
TYPES = {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


class PictureError(ValueError):
    pass


def kind_of(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _jpeg(data: bytes) -> bytes:
    """Keep every segment but APP1–APP15 (EXIF, XMP, ...) and comments."""
    out, i = bytearray(b"\xff\xd8"), 2
    while i < len(data):
        if data[i] != 0xFF:
            raise PictureError("broken JPEG")
        marker = data[i + 1]
        if marker == 0xD9:  # end of image
            out += data[i : i + 2]
            break
        if marker == 0xDA:  # start of scan: the picture itself, up to the end
            out += data[i:]
            break
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            out += data[i : i + 2]
            i += 2
            continue
        if i + 4 > len(data):
            raise PictureError("broken JPEG")
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        segment = data[i : i + 2 + length]
        if len(segment) < 2 + length:
            raise PictureError("broken JPEG")
        if not (0xE1 <= marker <= 0xEF or marker == 0xFE):
            out += segment
        i += 2 + length
    return bytes(out)


PNG_DROP = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}


def _png(data: bytes) -> bytes:
    out, i = bytearray(data[:8]), 8
    while i < len(data):
        if i + 8 > len(data):
            raise PictureError("broken PNG")
        length = struct.unpack(">I", data[i : i + 4])[0]
        kind = data[i + 4 : i + 8]
        chunk = data[i : i + 12 + length]
        if len(chunk) < 12 + length:
            raise PictureError("broken PNG")
        if kind not in PNG_DROP:
            out += chunk
        i += 12 + length
        if kind == b"IEND":
            break
    return bytes(out)


def _webp(data: bytes) -> bytes:
    chunks, i = [], 12
    while i < len(data):
        if i + 8 > len(data):
            raise PictureError("broken WebP")
        kind, length = data[i : i + 4], struct.unpack("<I", data[i + 4 : i + 8])[0]
        padded = length + (length & 1)
        chunk = bytearray(data[i : i + 8 + padded])
        if len(chunk) < 8 + length:
            raise PictureError("broken WebP")
        if kind == b"VP8X" and len(chunk) > 8:
            chunk[8] &= ~0x0C & 0xFF  # no EXIF, no XMP any more
        if kind not in (b"EXIF", b"XMP "):
            chunks.append(bytes(chunk))
        i += 8 + padded
    body = b"WEBP" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def clean(data: bytes) -> tuple[bytes, str]:
    """The picture without metadata and its content type; PictureError if it
    is too large or not a JPEG, PNG or WebP."""
    if len(data) > MAX_BYTES:
        raise PictureError("too large")
    kind = kind_of(data)
    if kind is None:
        raise PictureError("not a picture")
    cleaned = {"jpeg": _jpeg, "png": _png, "webp": _webp}[kind](data)
    return cleaned, TYPES[kind]


def initials(user) -> str:
    """One or two letters for the round sign without a picture."""
    name = (user.first_name or "").strip()
    if name:
        parts = name.split()
        return (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper()
    return (getattr(user, "mail_to", "") or user.email or "?")[:1].upper()  # a profile: its sign-in's (ADR-0154)

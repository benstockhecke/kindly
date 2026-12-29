"""
Photos in the chat (request, 2026-12-17: "kamerabilder hochzuladen, entweder direkt per Kamera, aber auch aus der
Galerie"). The page makes them smaller before they leave the phone; here each is opened again and written anew as
JPEG: what is not a picture is refused, and what a camera keeps in the file (the place it was taken, the device)
is gone. Kept encrypted in the person's message like its text (assistant/crypto.py) and gone with it after 90
days; the model sees the pictures of the last few messages, older ones only as "[photo]".
"""

from __future__ import annotations

import base64
import io

MOST = 3  # pictures of one message
MOST_BYTES = 12 * 1024 * 1024  # of one file as it arrives
SIDE = 1568  # longest side: what the models look at without scaling down themselves
QUALITY = 85
MOST_PIXELS = 50_000_000  # a picture larger than this is refused before it is decoded
SHOWN = 6  # the last messages whose pictures the model sees


class NotAPicture(ValueError):
    pass


def cleaned(raw: bytes) -> str:
    """One uploaded picture as base64 JPEG, at most SIDE pixels on its longest side, without its metadata."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    if not raw or len(raw) > MOST_BYTES:
        raise NotAPicture("size")
    try:
        with Image.open(io.BytesIO(raw)) as found:
            if found.format not in ("JPEG", "PNG", "WEBP", "GIF", "MPO"):
                raise NotAPicture("format")
            if found.width * found.height > MOST_PIXELS:
                raise NotAPicture("size")
            picture = ImageOps.exif_transpose(found)  # upright as it was taken, before the metadata goes
            picture.thumbnail((SIDE, SIDE))
            if picture.mode != "RGB":
                picture = picture.convert("RGB")
            out = io.BytesIO()
            picture.save(out, "JPEG", quality=QUALITY, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise NotAPicture("unreadable") from error
    return base64.b64encode(out.getvalue()).decode("ascii")


def of_message(box: dict) -> list[str]:
    """The pictures kept in a message (base64 JPEG)."""
    found = box.get("images")
    return [str(i) for i in found if isinstance(i, str)][:MOST] if isinstance(found, list) else []

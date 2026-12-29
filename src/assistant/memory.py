"""The assistant's memory (ADR-0083, ADR-0087): short sentences about the
person; the person sees, changes and deletes them on the settings page.
They come from two places only (assistant/learning.py): the person's own
words, and insights checked against the person's values."""

from __future__ import annotations

from .crypto import seal, unseal
from .models import Memory

LIMIT = 200  # entries; the oldest go when there are more


def add(subject_id, text: str, origin: str = Memory.PERSON, extra: dict | None = None) -> Memory:
    from django.utils import timezone

    item = Memory(subject_id=subject_id, origin=origin, checked_at=timezone.now() if origin == Memory.DATA else None)
    item.box = seal(item, {"text": text.strip()[:300], **(extra or {})})
    item.save()
    for old in Memory.objects.filter(subject_id=subject_id).order_by("-created_at")[LIMIT:]:
        old.delete()
    return item


def change(subject_id, uid: str, replacement: str = "") -> bool:
    item = Memory.objects.filter(subject_id=subject_id, uid=uid).first() if _is_uuid(uid) else None
    if item is None:
        return False
    from . import digest

    if str(item.uid) in (digest.profile(subject_id).get("ids") or []):
        digest.forget_profile(subject_id)  # nothing in the profile outlives its entry (ADR-0183)
    if replacement.strip():
        # the person's own wording: always word for word, never condensed
        item.box = seal(item, {"text": replacement.strip()[:300], "pinned": True})
        item.save(update_fields=["box", "updated_at"])
    else:
        item.delete()
    return True


def pin(subject_id, uid: str, pinned: bool) -> bool:
    """Pinned: the entry always goes to the assistant word for word, however old (ADR-0183)."""
    item = Memory.objects.filter(subject_id=subject_id, uid=uid).first() if _is_uuid(uid) else None
    if item is None:
        return False
    data = unseal(item)
    data["pinned"] = bool(pinned)
    item.box = seal(item, data)
    item.save(update_fields=["box", "updated_at"])
    return True


def entries(subject_id) -> list[dict]:
    found = []
    for item in Memory.objects.filter(subject_id=subject_id).order_by("created_at"):
        try:
            data = unseal(item)
        except Exception:  # noqa: BLE001 - an unreadable entry is shown as such
            data = {}
        text, pending = data.get("text", ""), bool(data.get("pending"))
        found.append(
            {
                "id": str(item.uid),
                "text": text,
                "at": item.created_at,
                "origin": item.origin,
                "checked_at": item.checked_at,
                "pending": pending,
                "pinned": bool(data.get("pinned")),
            }
        )
    return found


def in_use(subject_id) -> list[dict]:
    """What the assistant gets: insights from the values only once the person kept them (AST-02)."""
    return [e for e in entries(subject_id) if not e["pending"]]


def keep(subject_id, uid: str) -> bool:
    item = Memory.objects.filter(subject_id=subject_id, uid=uid).first() if _is_uuid(uid) else None
    if item is None:
        return False
    data = unseal(item)
    data.pop("pending", None)
    item.box = seal(item, data)
    item.save(update_fields=["box", "updated_at"])
    return True


def _is_uuid(value: str) -> bool:
    import uuid

    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True

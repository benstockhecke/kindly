"""Notes for the one a person shares with (ADR-0051), e.g. what to talk
about in the next session. Encrypted; no answer expected (it is not a chat:
nobody has to react, nobody is on call)."""

from __future__ import annotations

from core import notes as crypto

from .models import ShareNote

MAX = 2000


def ref(note) -> str:
    return f"sharenote-{note.share_id}-{note.created_at.isoformat() if note.created_at else ''}"


def add(share, text: str) -> ShareNote:
    note = ShareNote(subject_id=share.subject_id, share=share, box={})
    note.save()
    note.box = crypto.encrypt({"text": text[:MAX]}, subject_id=share.subject_id, ref=f"sharenote-{note.pk}")
    note.save(update_fields=["box"])
    return note


def text(note) -> str:
    try:
        return crypto.decrypt(note.box, subject_id=note.subject_id, ref=f"sharenote-{note.pk}")["text"]
    except Exception:  # noqa: BLE001
        return "–"


def listed(share_ids, since=None, limit=20) -> list[dict]:
    found = ShareNote.objects.filter(share_id__in=list(share_ids)).order_by("-created_at")
    if since is not None:
        found = found.filter(created_at__gt=since)
    return [{"note": n, "text": text(n), "at": n.created_at, "share_id": n.share_id} for n in found[:limit]]

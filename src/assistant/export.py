"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def assistant(user) -> dict:
    """Chat and memory of the assistant in plain text (ADR-0083); never the API key."""
    from . import advisor, images, memory
    from .crypto import unseal
    from .models import AssistantSettings, Message

    row = AssistantSettings.for_web().filter(subject_id=user.subject_id).first()
    chat = []
    for m in Message.objects.filter(subject_id=user.subject_id).order_by("created_at"):
        try:
            box = unseal(m)
            text, photos = box.get("text", ""), images.of_message(box)
        except Exception:  # noqa: BLE001 - marked, never an empty text (DB-04)
            text, photos = None, []
        chat.append(
            {
                "at": m.created_at,
                "role": m.role,
                "kind": m.kind,
                **({"text": text} if text is not None else {"unreadable": True}),
                # the person's photos, as kept: JPEG in base64 (ADR-0192)
                **({"photos_jpeg_base64": photos} if photos else {}),
            }
        )
    return {
        "provider": row.provider if row else "",
        "areas": row.areas if row else [],
        "memory": [{"text": e["text"], "at": e["at"], "origin": e["origin"]} for e in memory.entries(user.subject_id)],
        "chat": chat,
        # what an outside time advisor asked and what came of it (ADR-0191)
        "time_advisor": [
            {k: (str(v) if k == "at" else v) for k, v in e.items()} for e in advisor.log_for(user.subject_id, days=90)
        ],
    }


def register() -> None:
    export.add("assistant", assistant, order=160)

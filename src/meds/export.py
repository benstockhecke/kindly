"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

import base64

from core.contributions import export


def medications(user) -> list:
    """Medications with their plan and every entry (ADR-0049), decrypted."""
    from .models import Medication, MedicationPhoto
    from .photo import opened
    from .service import effect_text, text

    photos = {p.medication_id: p for p in MedicationPhoto.objects.filter(subject_id=user.subject_id)}

    def picture(m):
        try:
            return base64.b64encode(opened(photos[m.id])).decode() if m.id in photos else ""
        except Exception:  # noqa: BLE001 - marked, never an empty picture (DB-04)
            return {"unreadable": True}

    return [
        {
            **text(m),
            "kind": m.kind,
            "form": m.form,
            "times": m.times,
            "as_needed": m.as_needed,
            "remind": m.remind,
            "start": m.start,
            "end": m.end,
            "package_photo_jpeg": picture(m),
            "events": [
                {
                    "kind": e.kind,
                    "day": e.day,
                    "slot": e.slot,
                    "at": e.at,
                    "strength": e.strength,
                    "text": effect_text(e) if e.kind == "effect" else "",
                }
                for e in m.events.order_by("at")
            ],
        }
        for m in Medication.objects.filter(subject_id=user.subject_id)
    ]


def register() -> None:
    export.add("medications", medications, order=120)

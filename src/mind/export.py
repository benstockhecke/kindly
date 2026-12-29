"""This app's sections of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def notes(user) -> list:
    """Diary notes in plain text (ADR-0041): in raw_records they are encrypted."""
    from .diary import notes_for_export

    return notes_for_export(user.subject_id)


def settings(user) -> dict:
    """Topics, tension limits, own skills and the crisis plan in plain text."""
    from core import notes as boxes

    from .models import MindSettings

    found = MindSettings.objects.filter(subject_id=user.subject_id).first()
    if found is None:
        return {}
    crisis = {}
    if found.crisis:
        try:
            crisis = boxes.decrypt(found.crisis, subject_id=user.subject_id, ref="crisis-plan")
        except Exception:  # noqa: BLE001
            crisis = {"unreadable": True}
    from .skills import name_of

    skills = [{**s, "name": name_of(s, user.subject_id)} if s.get("name") else s for s in found.skills]
    relapse = {}
    if found.relapse:  # the plan for risky moments (Zielgruppen Z10)
        try:
            relapse = boxes.decrypt(found.relapse, subject_id=user.subject_id, ref="relapse-plan")
        except Exception:  # noqa: BLE001
            relapse = {"unreadable": True}
    return {
        "topics": found.topics,
        "zones": found.zones,
        "skills": skills,
        "crisis_plan": crisis,
        "relapse_plan": relapse,
    }


def register() -> None:
    export.add("diary_notes", notes, order=80)
    export.add("diary_settings", settings, order=90)

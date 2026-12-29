"""Appointments that never count as load (request, 2026-12-20: "Zähle Termine, deren Titel mit diesen Wörtern
beginnt, nicht als Belastung … tägliche Routinen, sie finden ohnehin statt und schützen eher Zeit, als dass sie den
Tag verlängern." The person keeps the beginnings, and both assistants may add or take out some on the person's word.

They still hold their time: free times and new entries go around them (planner.slots). Only how full a day is
(external.load, the advisor's check) leaves them out. A beginning matches a title that starts with it, case aside.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from core import notes
from core.routers import DATABASE

MOST = 40  # beginnings per person
LONGEST = 80  # characters of one beginning
WHY = 200  # characters of the reason
BY = ("person", "assistant", "planner")  # who added it: the person, kindly's assistant, their personal assistant
REF = "load-rules"


def _clean(text) -> str:
    return " ".join(str(text or "").split())[:LONGEST]


def rules(subject_id) -> list[dict]:
    """[{"start", "why", "by", "at"}], in the order they were added."""
    from .models import LoadRules

    row = LoadRules.objects.filter(subject_id=subject_id).first()
    if row is None:
        return []
    try:
        found = notes.decrypt(row.box, subject_id=subject_id, ref=REF).get("rules") or []
    except Exception:  # noqa: BLE001 - an unreadable box counts as no rules, never breaks a page
        return []
    return [r for r in found if isinstance(r, dict) and _clean(r.get("start"))]


def beginnings(subject_id) -> tuple[str, ...]:
    """The beginnings, lower case, for str.startswith."""
    return tuple(_clean(r["start"]).lower() for r in rules(subject_id))


def matches(title: str, starts: tuple[str, ...]) -> bool:
    return bool(starts) and _clean(title).lower().startswith(starts)


def _store(subject_id, found: list[dict]) -> None:
    from .models import LoadRules

    box = notes.encrypt({"rules": found}, subject_id=subject_id, ref=REF)
    LoadRules.objects.update_or_create(subject_id=subject_id, defaults={"box": box})


def change(subject_id, add=(), remove=(), why: str = "", by: str = "person") -> dict:
    """Adds and takes out beginnings; one already there keeps its first reason. The answer: what changed and what
    applies now. More than MOST are refused, so a list cannot grow without end."""
    if by not in BY:
        raise ValueError("by")
    adding = [w for w in dict.fromkeys(_clean(w) for w in add or []) if w]
    taking = {_clean(w).lower() for w in remove or [] if _clean(w)}
    with transaction.atomic(using=DATABASE):
        from .models import LoadRules

        LoadRules.objects.select_for_update().filter(subject_id=subject_id).first()
        now = rules(subject_id)
        removed = [r["start"] for r in now if _clean(r["start"]).lower() in taking]
        now = [r for r in now if _clean(r["start"]).lower() not in taking]
        have = {_clean(r["start"]).lower() for r in now}
        added, refused = [], []
        for word in adding:
            if word.lower() in have:
                continue
            if len(now) >= MOST:
                refused.append(word)
                continue
            now.append(
                {
                    "start": word,
                    "why": _clean(why)[:WHY] if why else "",
                    "by": by,
                    "at": timezone.now().date().isoformat(),
                }
            )
            have.add(word.lower())
            added.append(word)
        if added or removed:
            _store(subject_id, now)
    return {"added": added, "removed": removed, "refused_too_many": refused, "rules": now}

"""The diary's lines in "My entries" (health.journal, ADR-0098)."""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

from core.contributions import journal_texts


def exercise(record) -> str:
    from .calm import EXERCISES

    p = record.payload
    found = EXERCISES.get(p.get("exercise"))
    text = f"{found.title if found else ''} · {p.get('minutes') or 0} min".strip(" ·")
    if p.get("before") is not None and p.get("after") is not None:
        text += " · " + str(_("tension %(before)s → %(after)s") % {"before": p["before"], "after": p["after"]})
    return text


def register() -> None:
    journal_texts.add("exercise", exercise)

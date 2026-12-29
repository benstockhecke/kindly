"""
Where a value comes from, as a small mark instead of a word (Ben,
2026-12-07): the source's logo, a pencil for an own entry, a document for a
value taken over from a laboratory report, and a sparkle in addition when AI
was involved (an entry the assistant proposed and the person confirmed). The
name stays as text for screen readers and as a tooltip.
"""

from __future__ import annotations

from django.utils.translation import gettext as _

OWN = "kindly"  # health.manual.SOURCE


def mark(source: str, *, document: bool = False, ai: bool = False) -> dict:
    from sources import modules

    from .views import source_label

    if source == OWN:
        label, icon, logo = (_("From a document"), "file-text", None) if document else (_("Own entry"), "pencil", None)
    else:
        label, icon, logo = source_label(source), None, modules.logo(source)
    return {"label": label, "icon": None if logo else (icon or "plug"), "logo": logo, "ai": ai}


def own_flags(subject_id, pairs) -> dict:
    """{(code, day): (from a document, via the assistant)} for own entries."""
    from .models import Observation

    pairs = set(pairs)
    if not pairs:
        return {}
    found = {}
    rows = Observation.objects.filter(
        subject_id=subject_id, source=OWN, concept_id__in={c for c, _d in pairs}, day__in={d for _c, d in pairs}
    ).values_list("concept_id", "day", "raw_record__payload")
    for code, day, payload in rows:
        if (code, day) in pairs and isinstance(payload, dict):
            old = found.get((code, day), (False, False))
            found[(code, day)] = (old[0] or bool(payload.get("document")), old[1] or payload.get("via") == "assistant")
    return found

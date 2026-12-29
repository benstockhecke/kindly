"""
The list of trainings for the API (ADR-0162; the page: frontend/src/features/training): the trainings the sources
recorded, linked when several recorded the same one (ADR-0016), each with its values per source, and the training
load (fitness, fatigue, form after Banister) with its sentence. Values are raw numbers with what the app needs to
write them; the sentence about the load is the product's statement and comes finished.
"""

from __future__ import annotations

from django.utils import timezone
from django.utils.translation import gettext as _

from .linking import KINDS
from .models import catalogue

SHOWN = 100  # as the page did


def _words(tsb: float, pause: bool = False) -> str:
    """``pause``: the person is ill or just well again (ADR-0179): the numbers are described, nothing asks for
    training."""
    if pause:
        return _("You are ill or just well again: a pause is right now, and fitness comes back.")
    if tsb < -20:
        return _("Clearly tired from the last days: plan an easier day.")
    if tsb < -5:
        return _("You are in training: fatigue above fitness, as it should be in a build-up.")
    if tsb > 15:
        return _("Well rested; fitness falls slowly when training stays away.")
    return _("Balanced.")


def _load(subject_id) -> dict | None:
    from .load import series, svg

    found = series(subject_id, timezone.localdate())
    if not found:
        return None
    from core import circumstances as C

    pause = bool(C.of(subject_id) & {C.ILL, C.RECOVERING})
    return {
        "fitness": found["ctl"],
        "fatigue": found["atl"],
        "form": found["tsb"],
        "words": _words(found["tsb"], pause),
        "by_minutes": found["by_minutes"],
        "chart": svg(found["points"]) or None,
    }


def listing(request) -> dict:
    from .nights import _quantity
    from .views import HISTORY_DAYS, _join_offers, _linked, _members, source_label

    kind = KINDS["training"]
    groups, method, _params = _linked(request, kind, HISTORY_DAYS)
    concepts = catalogue()
    groups = groups[:SHOWN]
    rows = []
    for group in groups:
        parts = []
        for e in sorted(group.episodes, key=lambda e: e.source):
            values = sorted(e.observations.all(), key=lambda o: o.concept_id)
            parts.append(
                {
                    "source": source_label(e.source),
                    "activity": e.detail.get("activity", "") or "",
                    "values": [_quantity(o, concepts) for o in {o.concept_id: o for o in values}.values()],
                }
            )
        rows.append(
            {
                "start": group.start,
                "linked": len(group.episodes) > 1,
                "records": group.records,
                "parts": parts,
                "members": _members(group),
                "join_with": None,
            }
        )
    _join_offers(kind, groups, rows)
    return {
        "method": {"name": str(method.name), "version": method.version},
        "trainings": rows,
        "load": _load(request.user.subject_id),
    }

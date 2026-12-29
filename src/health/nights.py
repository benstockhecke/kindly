"""
The list of nights for the API (ADR-0162; the page: frontend/src/features/night): the nights the sources
recorded, linked when several recorded the same night (ADR-0016), each with its intervals and values per source,
who belongs to the group and the offer to count it as one with the entry before. Values are raw numbers with what
the app needs to write them (unit, decimals, whether a duration or a time of day).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from .linking import CPAP, KINDS
from .models import Episode, Observation, catalogue

DAYS = 120  # as the page did
SHOWN = 14


def _quantity(observation, concepts) -> dict:
    from .views import chart_units

    concept = concepts[observation.concept_id]
    meta = chart_units(concept)
    return {
        "name": concept.name,
        "value": observation.value,
        "unit": meta["unit"],
        "decimals": concept.decimals,
        "duration": meta["duration"],
        "clock": meta["clock"],
    }


def listing(request, limit: int = SHOWN) -> dict:
    from .views import _join_offers, _linked, _members, source_label

    kind = KINDS["sleep"]
    groups, method, _params = _linked(request, kind, DAYS)
    concepts = catalogue()
    subject_id = request.user.subject_id
    cpap_records = {e.raw_record_id for g in groups for e in g.episodes if e.kind_id == CPAP}
    daily = defaultdict(list)  # the CPAP's values of the therapy day, shown with its intervals
    for o in Observation.objects.filter(
        subject_id=subject_id, raw_record_id__in=cpap_records, episode__isnull=True
    ).order_by("concept__name_de"):
        daily[o.raw_record_id].append(o)
    rows = []
    for group in groups:
        by_source = defaultdict(list)
        for e in group.episodes:
            by_source[e.source].append(e)
        parts = []
        for source, episodes in sorted(by_source.items()):
            episodes.sort(key=lambda e: (e.start.timestamp() if e.start else 0, e.raw_record_id))
            values, seen = [], set()
            for e in episodes:
                values += [_quantity(o, concepts) for o in e.observations.all()]
                if e.raw_record_id not in seen:
                    seen.add(e.raw_record_id)
                    values += [_quantity(o, concepts) for o in daily.get(e.raw_record_id, [])]
            total = sum(((e.end - e.start) for e in episodes if e.start and e.end), timedelta(0))
            parts.append(
                {
                    "source": source_label(source),
                    "intervals": [{"start": e.start, "end": e.end} for e in episodes if e.start and e.end],
                    "minutes": round(total.total_seconds() / 60) if total else None,
                    "values": values,
                }
            )
        rows.append(
            {
                "day": group.day,
                "main": bool(group.main),
                "records": group.records,
                "parts": parts,
                "members": _members(group),
                "join_with": None,
            }
        )
    _join_offers(kind, groups, rows)
    limit = max(SHOWN, min(len(rows), limit))
    return {
        "days": DAYS,
        "method": {"name": str(method.name), "version": method.version},
        "has_cpap": Episode.objects.filter(subject_id=subject_id, kind_id=CPAP).exists(),
        "total": len(rows),
        "nights": rows[:limit],
    }

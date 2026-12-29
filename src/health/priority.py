"""
Which source counts when several deliver the same value (ADR-0030).

The basic rule (health/series.py): per day own entries first (ADR-0039),
then the most reliable kind of source, laboratory before medical device
before wearable before app.
Two sources of the same kind (two watches) used to be decided by the name
of the source. A person can set the order per area (sleep, heart, activity
...) instead; it then comes before the basic rule, so it may also put an app
before a medical device (the page says when it does).

Only areas where two sources actually deliver the same value are offered:
anywhere else there is nothing to decide. A change counts backwards: every
daily value, trend and analysis is computed again.
"""

from __future__ import annotations

from collections import defaultdict

from .models import PROVENANCE_ORDER, Concept, Episode, Observation, SourcePriority
from .series import OWN

SLEEP_EPISODE = "kindly:episode.sleep"


def area_of(concept: Concept) -> str:
    """The area a value belongs to (its first area; breathing first, so the
    CPAP's values form their own area)."""
    domains = list(concept.domains or [])
    if "breathing" in domains:
        return "breathing"
    return domains[0] if domains else ""


def stored() -> dict[str, list[str]]:
    """The person's order per area (in their context): {area: [sources]}."""
    order = SourcePriority.objects.values_list("order", flat=True).first()
    return order if isinstance(order, dict) else {}


def for_concepts(concepts: dict, order: dict | None = None) -> dict[str, list[str]]:
    """{concept code: [sources, first first]} for the values whose area has
    an order: the input of series.per_day."""
    order = stored() if order is None else order
    if not order:
        return {}
    return {code: order[area_of(c)] for code, c in concepts.items() if area_of(c) in order}


def _kinds() -> dict[str, str]:
    """The most reliable kind of each source among the person's values."""
    best: dict[str, int] = {}
    for source, provenance in Observation.objects.values_list("source", "provenance").distinct():
        rank = PROVENANCE_ORDER.index(provenance) if provenance in PROVENANCE_ORDER else len(PROVENANCE_ORDER)
        best[source] = min(rank, best.get(source, rank))
    return {s: PROVENANCE_ORDER[r] if r < len(PROVENANCE_ORDER) else "" for s, r in best.items()}


def overlaps(concepts: dict) -> dict[str, list[str]]:
    """{area: [sources]} where at least two sources deliver the same value,
    in the order that counts now (the person's, then the basic rule)."""
    by_concept: dict = defaultdict(set)
    for code, source in Observation.objects.values_list("concept_id", "source").distinct():
        by_concept[code].add(source)
    sleep = set(Episode.objects.filter(kind_id=SLEEP_EPISODE).values_list("source", flat=True).distinct())
    areas: dict = defaultdict(set)
    for code, sources in by_concept.items():
        if len(sources) > 1 and code in concepts and area_of(concepts[code]):
            areas[area_of(concepts[code])] |= sources
    if len(sleep) > 1:
        areas["sleep"] |= sleep
    kinds, order = _kinds(), stored()
    return {area: ordered(sources, order.get(area, []), kinds) for area, sources in areas.items()}


def ordered(sources, chosen: list[str], kinds: dict[str, str]) -> list[str]:
    """The person's order first, the remaining sources by the basic rule."""

    def basic(source):
        kind = kinds.get(source, "")
        return (PROVENANCE_ORDER.index(kind) if kind in PROVENANCE_ORDER else len(PROVENANCE_ORDER), source)

    own = [s for s in sources if s == OWN and s not in chosen]  # own entries first unless placed (ADR-0039)
    return (
        own
        + [s for s in chosen if s in sources]
        + sorted((s for s in sources if s not in chosen and s != OWN), key=basic)
    )


def against_basic_rule(sources: list[str], kinds: dict[str, str]) -> list[tuple[str, str]]:
    """Pairs (earlier, later) where the order puts a less reliable kind of
    source before a more reliable one."""

    def rank(source):
        kind = kinds.get(source, "")
        return PROVENANCE_ORDER.index(kind) if kind in PROVENANCE_ORDER else len(PROVENANCE_ORDER)

    return [(a, b) for i, a in enumerate(sources) for b in sources[i + 1 :] if a != OWN and rank(a) > rank(b)]


def kinds() -> dict[str, str]:
    return _kinds()

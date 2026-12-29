"""
Whole areas or chosen values (ADR-0037). By default a share shows whole
areas. For each area the person may instead tick single values; then only
those are shown of that area, and its raw data not at all. The database
applies the same rule (sharing migration 0007, ``Share.shows``).
"""

from __future__ import annotations

from .domains import DOMAINS


def _concepts() -> list:
    from health.models import Concept

    return list(Concept.objects.all())


def options(share=None, post=None) -> list[dict]:
    """Per area: whether it is limited and its values with a tick, from the
    form just sent, else from the share."""
    limited = set(share.limited_domains if share else [])
    chosen = set(share.only_values if share else [])
    if post is not None:
        limited = {d for d in DOMAINS if post.get(f"limit_{d}")}
        chosen = {c for d in DOMAINS for c in post.getlist(f"value_{d}")}
    by_area: dict[str, list] = {d: [] for d in DOMAINS}
    for concept in _concepts():
        for d in concept.domains or []:
            if d in by_area:
                by_area[d].append(concept)
    return [
        {
            "key": d,
            "label": label,
            "limited": d in limited,
            "values": [
                {"code": c.code, "name": c.name, "checked": c.code in chosen}
                for c in sorted(by_area[d], key=lambda c: c.name.lower())
            ],
        }
        for d, label in DOMAINS.items()
        if by_area[d]
    ]


def read(post, domains) -> tuple[list[str], list[str], list[str]]:
    """(limited areas, chosen values, errors) from the form, for the shared
    areas only. A limited area needs at least one value."""
    from django.utils.translation import gettext as _

    known = {c.code: c for c in _concepts()}
    limited, values, errors = [], set(), []
    for d in sorted(domains):
        if not post.get(f"limit_{d}"):
            continue
        picked = {c for c in post.getlist(f"value_{d}") if c in known and d in (known[c].domains or [])}
        if not picked:
            errors.append(_("%(area)s: tick at least one value, or share the whole area.") % {"area": DOMAINS[d]})
            continue
        limited.append(d)
        values |= picked
    return limited, sorted(values), errors


def follow_modules(subject_id, on: set[str]) -> None:
    """core.modules.modules_changed: an area whose modules are all off leaves
    ``domains`` for ``paused_domains`` (the database's rules then hide it);
    back when one of its modules is on again."""
    from core.modules import paused_areas

    from .models import Share

    paused = paused_areas(on)
    for share in Share.objects.filter(subject_id=subject_id, revoked_at__isnull=True):
        every = list(dict.fromkeys([*share.domains, *share.paused_domains]))
        domains = [d for d in every if d not in paused]
        stopped = [d for d in every if d in paused]
        if domains != share.domains or stopped != share.paused_domains:
            share.domains, share.paused_domains = domains, stopped
            share.save(update_fields=["domains", "paused_domains"])

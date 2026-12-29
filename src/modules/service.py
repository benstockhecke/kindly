"""Switching modules on and off and what follows from it (ADR-0058)."""

from __future__ import annotations

from core.modules import (  # noqa: F401 - asked for by every app, so kept in core (ADR-0098)
    MODULES,
    PACKAGES,
    active,
    closure,
    is_on,
    modules_changed,
    packages_on,
    paused_areas,
)
from core.rls import subject_context

WOMEN = ("cycle", "fertility", "pregnancy", "postpartum", "menopause")


def apply(user, keys) -> list[str]:
    """Store the person's modules and bring everything in line: diary
    topics, women's health, early warning hints, reminders, shared areas.
    Returns the modules now on."""
    from core.modules import allowed_for

    before = set(user.modules or []) if user.modules_chosen else set()
    wanted = set(keys)
    if not user.modules_chosen:  # the first choice keeps the analyses on (request, 2026-12-12; switched off later, off
        wanted.add("analysis")
    # new modules only where allowed (operator switch, condition); one already on stays (Zielgruppen Z10)
    keys = (wanted & before) | allowed_for(user, wanted - before)
    modules = closure(keys)
    user.modules, user.modules_chosen = modules, True
    user.womens_health = any(m in modules for m in WOMEN)
    user.save(update_fields=["modules", "modules_chosen", "womens_health"])
    on = set(modules)
    with subject_context(user.subject_id):
        for follow in modules_changed:  # diary topics, reminders, shared areas
            follow(user.subject_id, on)
    return modules


def _save_packages(user, keys) -> None:
    user.packages = [k for k in PACKAGES if k in keys]
    user.save(update_fields=["packages"])


def add_package(user, key: str) -> list[str]:
    """A package on: all of its building blocks on, also those switched off
    before."""
    packages = packages_on(user) | {key}
    modules = apply(user, set(active(user)) | set(PACKAGES[key].modules))
    _save_packages(user, packages)
    return modules


def held_elsewhere(packages: set[str], key: str) -> set[str]:
    """The building blocks of the person's other packages."""
    return {m for p in packages if p != key and p in PACKAGES for m in PACKAGES[p].modules}


def package_removal(on: set[str], key: str, packages: set[str] | None = None) -> list[str]:
    """What switching a package off takes: its blocks that are on and that
    none of the person's other packages holds (request, 2026-12-05."""
    others = held_elsewhere(packages or set(), key)
    return [m for m in PACKAGES[key].modules if m in on and m not in others]


def remove_package(user, key: str) -> tuple[set[str], set[str]]:
    """Switch a package off. Returns (switched off, stayed on); a block that
    another package holds or another block needs stays."""
    before, packages = active(user), packages_on(user)
    going = package_removal(before, key, packages)
    after = set(apply(user, before - set(going)))
    _save_packages(user, packages - {key})
    return before - after, set(PACKAGES[key].modules) & after


def toggle(user, key: str) -> tuple[bool, set[str]]:
    """One building block on or off (also from a package's card). Off takes
    along the blocks that need it. Returns (now on, also switched off)."""
    before = active(user)
    if key in before:
        going = {key} | {m for m in before if key in MODULES[m].requires}
        apply(user, before - going)
        return False, going - {key}
    apply(user, before | {key})
    return True, set()


def names(keys) -> list[str]:
    return [str(MODULES[k].name) for k in keys if k in MODULES]


def source_name(adapter) -> str:
    return str(getattr(adapter, "short_label", "") or adapter.label)


def fed_by_sources(subject_id) -> dict:
    """ADR-0082: which modules the sources fill, {module: {"mine": [names of
    the person's connected sources], "possible": [names of the others]}}, for
    modules that show data from sources. A data type the person switched off
    does not count."""
    from sources import registry as sources
    from sources.models import SourceConnection

    from .registry import ANY

    connected = {c.source: set(c.switched_off or []) for c in SourceConnection.objects.filter(subject_id=subject_id)}
    offer = []  # (name, domains it brings, connected?)
    listed = [a for a in sources.all_adapters() if getattr(a, "listed", True)]  # not the own entries
    for adapter in sorted(listed, key=source_name):
        off = connected.get(adapter.source, set())
        domains = {d for t in adapter.data_types.values() if t.name not in off for d in t.domains}
        offer.append((source_name(adapter), domains, adapter.source in connected))
    delivered = _delivered(subject_id, connected)
    names = {a.source: source_name(a) for a in listed}
    result = {}
    for module in MODULES.values():
        if not module.data:
            continue
        wanted = set(module.data if module.fed_by is None else module.fed_by)
        if not wanted:
            continue  # lives on what the person enters; sources only add context
        fits = [(name, mine) for name, domains, mine in offer if domains and (ANY in wanted or wanted & domains)]
        mine = [n for n, own in fits if own]
        if module.shows:  # only a few values: filled by a source only if it delivered one of them
            mine = sorted({names[s] for code, s in delivered if code in module.shows and s in names})
        possible = [] if module.shows else [n for n, own in fits if not own]  # no area says it would deliver them
        result[module.key] = {"mine": mine, "possible": possible}
    return result


def _delivered(subject_id, connected) -> set:
    """(code, source) of the values the person's connected sources delivered, for the modules with ``shows``. One
    query, only over those values."""
    from health.models import Observation

    codes = {c for m in MODULES.values() for c in m.shows}
    if not codes or not connected:
        return set()
    return set(
        Observation.objects.filter(subject_id=subject_id, concept_id__in=codes, source__in=list(connected))
        .values_list("concept_id", "source")
        .distinct()
    )


WOMENS_PACKAGES = ("women", "menopause")


def follow_womens_health(sender, instance, update_fields=None, **kwargs) -> None:
    """One switch, not two (FA-03): switching "women's health" off in the profile also switches its packages off;
    their topics would otherwise stay listed and lead nowhere."""
    if (
        instance.womens_health
        or getattr(instance, "acting_for", None) is not None
        or getattr(instance, "_following_womens_health", False)
    ):
        return
    if update_fields is not None and "womens_health" not in update_fields:
        return
    instance._following_womens_health = True  # removing saves the account again
    try:
        for key in WOMENS_PACKAGES:
            if key in (instance.packages or []):
                remove_package(instance, key)
    finally:
        instance._following_womens_health = False

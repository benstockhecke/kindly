"""
The person's profile settings in the data database (core.ProfileSettings,
ADR-0113): read in the person's Row-Level Security context.
"""

from __future__ import annotations

from functools import lru_cache
from zoneinfo import ZoneInfo, available_timezones

from .models import DEFAULT_ZONE, ProfileSettings


@lru_cache(maxsize=1)
def zones() -> list[str]:
    """The IANA zones a person can choose (no legacy aliases like "EST")."""
    return sorted(z for z in available_timezones() if "/" in z and not z.startswith(("Etc/", "SystemV/")))


def settings_of(subject_id) -> ProfileSettings:
    """The stored settings, or the defaults (unsaved)."""
    return ProfileSettings.objects.filter(subject_id=subject_id).first() or ProfileSettings(subject_id=subject_id)


def zone_name(subject_id) -> str:
    name = ProfileSettings.objects.filter(subject_id=subject_id).values_list("time_zone", flat=True).first()
    return name if name in zones() else DEFAULT_ZONE


def zone(subject_id) -> ZoneInfo:
    return ZoneInfo(zone_name(subject_id))


def set_zone(subject_id, name: str) -> None:
    if name not in zones():
        raise ValueError("unknown time zone")
    ProfileSettings.objects.update_or_create(subject_id=subject_id, defaults={"time_zone": name})


FIELDS = ("modules", "packages", "womens_health", "body_formula", "birth_year")


def load(subject_id) -> ProfileSettings:
    """The person's settings. In a request the context is set and one query
    does; elsewhere (a command, another person's settings) the person's own
    context is set for it."""
    from .rls import subject_context

    found = ProfileSettings.objects.filter(subject_id=subject_id).first()
    if found is None:
        with subject_context(subject_id):
            found = ProfileSettings.objects.filter(subject_id=subject_id).first()
    return found or ProfileSettings(subject_id=subject_id)


def store(subject_id, values: dict) -> None:
    from .rls import ensure_subject, subject_context

    ensure_subject(subject_id)
    with subject_context(subject_id):
        ProfileSettings.objects.update_or_create(subject_id=subject_id, defaults=values)

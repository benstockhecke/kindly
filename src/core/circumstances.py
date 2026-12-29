"""
The person's circumstances now (ADR-0179): being ill, pregnant, in the weeks after a birth, working shifts, dividing
one's energy, not yet grown up. Every general suggestion asks here first, because the measurements alone cannot tell
them apart: few steps in a week of flu are no reason to walk more.

Only what the person noted themselves counts; kindly never concludes a circumstance from measurements. The apps
that hold the facts report them (``core.contributions.circumstances``, ADR-0098): illness, women, shifts, energy,
meds.
"""

from __future__ import annotations

from datetime import date

ILL = "ill"  # a phase of being ill is open
RECOVERING = "recovering"  # a phase of being ill ended within the last days
PREGNANT = "pregnant"
POSTPARTUM = "postpartum"  # the first weeks after a birth
SHIFTS = "shifts"  # night shifts or changing shifts in the last weeks
PACING = "pacing"  # the person divides their energy (ME/CFS, Long Covid and the like)
MINOR = "minor"  # under 18: the suggestions are written for adults
PULSE_MEDS = "pulse_meds"  # a medication that slows the pulse (a beta blocker and the like) is in the plan
ALL = (ILL, RECOVERING, PREGNANT, POSTPARTUM, SHIFTS, PACING, MINOR, PULSE_MEDS)
ADULT = 18


def of(subject_id, today: date | None = None) -> frozenset[str]:
    """The circumstances that hold today."""
    from django.utils import timezone

    from . import profile
    from .contributions import circumstances

    today = today or timezone.localdate()
    found = {key for source in circumstances for key in source(subject_id, today)}
    born = profile.load(subject_id).birth_year
    if born and today.year - born < ADULT:  # only the year is known: grown up from the year of the 18th birthday
        found.add(MINOR)
    return frozenset(found) & frozenset(ALL)

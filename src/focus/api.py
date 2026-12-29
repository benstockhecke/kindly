"""
The API of "Today at a glance" (ADR-0162, ADR-0128): the day, the medications of today, the last two weeks side
by side. The logic is the page's (focus.views: glance). Side by side without any rating: whether and how a
medication works is for the person and their doctor.
"""

from __future__ import annotations

from ninja import Router, Schema

router = Router(tags=["focus"])


class FocusItem(Schema):
    time: str
    title: str
    source: str


class FocusMed(Schema):
    label: str
    text: str  # "08:00 ✓ (08:12) · 14:00 –", or "taken at 09:30"


class FocusDay(Schema):
    day: str
    intakes: str
    sleep: str
    resting: str
    mood: str


class FocusCompareRow(Schema):
    text: str  # "Sleep: 7 h 10 min / 6 h 40 min" (days with an intake / without)
    days: str


class FocusCompare(Schema):
    label: str
    rows: list[FocusCompareRow]


class FocusGlance(Schema):
    day: str
    items: list[FocusItem]
    tasks: str  # "3 open · 1 overdue · 2 done"; "" without a task service
    meds: list[FocusMed]
    course: list[FocusDay]
    compare: list[FocusCompare]  # a medical part; empty unless switched on


@router.get("", response=FocusGlance, operation_id="focus_glance")
def glance(request):
    from . import views

    return views.glance(request.user)

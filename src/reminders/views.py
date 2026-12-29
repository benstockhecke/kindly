"""The reminders page (ADR-0048) and marking an occurrence done."""

from __future__ import annotations

from datetime import date, datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core import notes, spa
from core.rls import ensure_subject

from .kinds import KINDS
from .models import DISMISSED, DONE, Reminder
from .service import mark as mark_occurrence
from .service import occurrences

MAX_TIMES = 6
WEEKDAYS = [(0, _("Mo")), (1, _("Tu")), (2, _("We")), (3, _("Th")), (4, _("Fr")), (5, _("Sa")), (6, _("Su"))]


def _times(post) -> list[str]:
    found = []
    for value in post.getlist("time")[:MAX_TIMES]:
        try:
            found.append(datetime.strptime(value, "%H:%M").strftime("%H:%M"))
        except ValueError:
            continue
    return sorted(set(found))


def _weekdays(post) -> list[int]:
    days = sorted({int(d) for d in post.getlist("weekday") if d.isdigit() and int(d) < 7})
    return [] if len(days) == 7 else days


def act(request, post) -> bool:
    """What the reminders page can do, from ``post`` (the form's fields): "add" a reminder, or "toggle" (pause and
    resume), "email" (also by email or not) or "delete" one of the person's own by its uid. False when that
    reminder is not theirs. What there is to say goes to the messages. For the page's forms and the API."""
    subject_id = request.user.subject_id
    action = post.get("action")
    if action == "add":
        kind = post.get("kind")
        times = _times(post)
        title = (post.get("title") or "").strip()[:120]
        if kind not in KINDS or not KINDS[kind].own or not times or (kind == "own" and not title):
            messages.error(request, _("Please choose what to be reminded of and at least one time."))
            return True
        reminder = Reminder(
            subject_id=subject_id,
            kind=kind,
            times=times,
            weekdays=_weekdays(post),
            by_email=post.get("email") == "on",
        )
        if kind == "own":
            reminder.box = notes.encrypt({"title": title}, subject_id=subject_id, ref=f"rem-{reminder.uid}")
        reminder.save()
        messages.success(request, _("The reminder is set."))
        return True
    reminder = _reminder(subject_id, post.get("uid"))
    if reminder is None:
        return False
    if action == "delete":
        reminder.delete()
        messages.success(request, _("The reminder has been removed."))
    elif action == "toggle":
        reminder.active = not reminder.active
        reminder.save(update_fields=["active"])
    elif action == "email":
        reminder.by_email = not reminder.by_email
        reminder.save(update_fields=["by_email"])
    return True


def overview(subject_id) -> dict:
    """The person's reminders, what is due today, and what a new one can be about; for the API."""
    from django.utils import timezone

    rows = []
    names = dict(WEEKDAYS)
    for r in Reminder.objects.filter(subject_id=subject_id).order_by("kind", "created_at"):
        if r.kind not in KINDS:
            continue
        kind = KINDS[r.kind]
        rows.append(
            {
                "uid": str(r.uid),
                "title": str(kind.title(r)),
                "times": list(r.times),
                "days": ", ".join(str(names[d]) for d in r.weekdays) if r.weekdays else str(_("every day")),
                "by_email": r.by_email,
                "active": r.active,
                "own": kind.own,
                "url": kind.url(r),
            }
        )
    day = timezone.localdate()
    return {
        "rows": rows,
        "kinds": [{"key": k.key, "label": str(k.label)} for k in KINDS.values() if k.own],
        "weekdays": [{"day": n, "label": str(label)} for n, label in WEEKDAYS],
        "today": [
            {
                "uid": str(o["uid"]),
                "day": day,
                "time": o["time"],
                "title": str(o["title"]),
                "url": o["url"],
                "state": o["state"],
            }
            for o in occurrences(subject_id, day)
        ],
    }


_PAGE = spa.shell("reminders", _("Reminders"))


@login_required
def index(request):
    """The reminders are a page of the app (ADR-0162). A form posted here, as pages that have not moved do, acts
    the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    if not act(request, request.POST):
        raise Http404
    return redirect("reminders:index")


index.spa_frame = "reminders"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def _reminder(subject_id, uid):
    import uuid

    try:
        return Reminder.objects.filter(subject_id=subject_id, uid=uuid.UUID(str(uid))).first()
    except ValueError:
        return None


def settle(subject_id, uid, day: date, time: str, state: str = DONE) -> bool:
    """One occurrence of a reminder is done or put aside; False when it is not the person's. For the pages and
    the API (reminders/api.py)."""
    reminder = _reminder(subject_id, uid)
    if reminder is None or time not in reminder.times:
        return False
    kind = KINDS.get(reminder.kind)
    if kind and kind.on_done and state == DONE:
        kind.on_done(reminder, day, time)  # e.g. a medication: recorded as taken
        return True
    return mark_occurrence(subject_id, uid, day, time, state)


@login_required
@require_POST
def mark(request):
    """Done or put aside, from the widget "Today" or the reminders page."""
    try:
        day = date.fromisoformat(request.POST.get("day", ""))
    except ValueError:
        day = None
    state = DONE if request.POST.get("state") != "dismissed" else DISMISSED
    if day is not None:
        settle(request.user.subject_id, request.POST.get("uid"), day, request.POST.get("time", ""), state)
    target = request.POST.get("next") or "/"
    return redirect(target if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}) else "/")

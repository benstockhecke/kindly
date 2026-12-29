"""Acute illness (ADR-0164): the page of the app and the logic of its forms, for the page and the API."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject

from . import service as S
from .mappers import GROUPS, LEVELS, TESTS

WARNINGS = {
    "high_fever": gettext_lazy(
        "High fever (39.5 °C or more). If it does not go down or you feel very ill, have it checked by a doctor."
    ),
    "fever_pregnant": gettext_lazy(
        "Fever in pregnancy (38 °C or more): call your doctor or midwife today, also when you otherwise feel well "
        "enough."
    ),
    "fever_days": gettext_lazy("Fever for three days: have it checked by a doctor."),
    "breathing": gettext_lazy(
        "Short of breath or pain when breathing: have it checked by a doctor soon. If you are very short of breath, "
        "call 112."
    ),
    "fluids": gettext_lazy(
        "Much vomiting or diarrhoea: drink enough. If you cannot keep anything down or hardly pass water, have it "
        "checked by a doctor."
    ),
    "long": gettext_lazy("Ill for more than ten days: have it checked by a doctor."),
}


def _day(value, today: date) -> date:
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return today
    return min(max(day, today - timedelta(days=S.BACK_DAYS)), today)


def _short(day: date) -> str:
    return formats.date_format(day, "D d.m.")


def _degrees(value: float) -> str:
    from core.numbers import shown

    return f"{shown(value, 1)} °C"


def _phase(phase: dict | None, today: date) -> dict | None:
    if not phase:
        return None
    last = phase["end"] or today
    days = (last - phase["start"]).days + 1
    if phase["end"] is None:
        title = _("Ill since %(day)s, day %(n)s") % {"day": _short(phase["start"]), "n": days}
    else:
        title = _("Ill from %(first)s to %(last)s") % {"first": _short(phase["start"]), "last": _short(last)}
    return {"start": phase["start"], "end": phase["end"], "open": phase["end"] is None, "title": title}


def _past(subject_id, today: date) -> list[str]:
    found = []
    for p in S.phases(subject_id):
        if p["end"] is None or p["end"] < today - timedelta(days=365):
            continue
        days = (p["end"] - p["start"]).days + 1
        highest = [t["value"] for t in S.temperatures(subject_id, p["start"], p["end"])]
        text = "%s – %s · %s" % (
            formats.date_format(p["start"], "SHORT_DATE_FORMAT"),
            formats.date_format(p["end"], "SHORT_DATE_FORMAT"),
            _("%(n)s days") % {"n": days},
        )
        if highest:
            text += " · " + _("up to %(t)s") % {"t": _degrees(max(highest))}
        found.append(text)
    return found


def _symptom_text(entry: dict) -> str:
    from .mappers import SYMPTOM_NAMES

    parts = [f"{SYMPTOM_NAMES.get(k, k)}: {LEVELS[v]}" for k, v in entry["symptoms"].items() if v > 0]
    parts += [str(TESTS[t]) for t in entry.get("tests") or [] if t in TESTS]
    return ", ".join(parts) or str(_("nothing noted"))


def _records(subject_id, phase: dict | None, today: date) -> list[dict]:
    """The entries of the phase (or of the last two weeks), newest first: symptoms and temperatures, each to change
    or delete (request, 2026-12-13: "Unten in dem Verlauf will ich die Möglichkeit haben, Einträge zu ändern oder zu
    löschen")."""
    first = phase["start"] if phase else today - timedelta(days=S.BACK_DAYS)
    last = (phase["end"] or today) if phase else today
    found = [
        {
            "kind": "symptoms",
            "id": e["id"],
            "day": e["day"],
            "label": _short(e["day"]),
            "at": e.get("at") or "",
            "text": _symptom_text(e),
            "fever": False,
            "value": "",
        }
        for e in S.noted(subject_id, first, last)
    ]
    from core.numbers import shown

    for t in S.temperatures(subject_id, first, last):
        found.append(
            {
                "kind": "temperature",
                "id": str(t["id"]) if t["id"] else "",
                "day": t["day"],
                "label": _short(t["day"]),
                "at": timezone.localtime(t["at"]).strftime("%H:%M") if t["at"] else "",
                "text": _degrees(t["value"]),
                "fever": t["value"] >= S.FEVER,
                "value": shown(t["value"], 1),
            }
        )
    return sorted(found, key=lambda r: (r["day"], r["at"]), reverse=True)


def page(user, wanted: str = "", editing: str = "") -> dict:
    """What the page shows: the phase, the form of the chosen day (or of the entry being changed), the course, the
    entries, the hints, past phases."""
    subject_id = user.subject_id
    today = timezone.localdate()
    day = _day(wanted, today)
    changed = S.entry_of(subject_id, editing) if editing else None
    if changed:
        day = changed["day"]
    phase = S.current(subject_id) or S.phase_of(subject_id, day)
    entry = (
        {"symptoms": changed["symptoms"], "tests": changed.get("tests") or []}
        if changed
        else {"symptoms": {}, "tests": []}
    )
    suggested = []
    if not entry["symptoms"] and phase:
        before = S.entries(subject_id, phase["start"], day - timedelta(days=1))
        if before:
            suggested = sorted(_groups_of(before[max(before)]["symptoms"]))
    names = {key: str(name) for key, (name, _symptoms) in GROUPS.items()}
    course = []
    if phase:
        for row in S.course(subject_id, phase):
            course.append(
                {
                    "day": _short(row["day"]),
                    "groups": [{"key": k, "label": names[k], "level": v} for k, v in row["groups"].items()],
                    "temperature": _degrees(row["temperature"]) if row["temperature"] is not None else "",
                }
            )
    return {
        "today": today,
        "day": day,
        "day_title": "" if day == today else formats.date_format(day, "SHORT_DATE_FORMAT"),
        "phase": _phase(phase, today),
        "groups": [
            {"key": key, "label": str(name), "symptoms": [{"key": k, "label": str(v)} for k, v in symptoms.items()]}
            for key, (name, symptoms) in GROUPS.items()
        ],
        "levels": [{"key": str(k), "label": str(v)} for k, v in LEVELS.items()],
        "tests": [{"key": k, "label": str(v)} for k, v in TESTS.items()],
        "entry": entry,
        "editing": changed["id"] if changed else "",
        "time": (changed.get("at") if changed else "")
        or (timezone.localtime().strftime("%H:%M") if day == today and not changed else ""),
        "suggested": suggested,
        "temperatures": [
            {
                "text": (timezone.localtime(t["at"]).strftime("%H:%M") + " · " if t["at"] else "")
                + _degrees(t["value"]),
                "fever": t["value"] >= S.FEVER,
            }
            for t in S.temperatures(subject_id, day, day)
        ],
        "course": course,
        "records": _records(subject_id, phase, today),
        "past": _past(subject_id, today),
        "warnings": [str(WARNINGS[k]) for k in S.warnings(subject_id, today)],
    }


def _groups_of(symptoms: dict) -> set[str]:
    from .mappers import GROUP_OF

    return {GROUP_OF[k] for k in symptoms}


def act(request, post) -> date:
    """The forms of the page: "start", "end", "reopen", "remove", "day" (symptoms) and "temperature". What there is
    to say goes to the messages; returns the day it was about."""
    from core.numbers import parse_decimal

    subject_id = request.user.subject_id
    today = timezone.localdate()
    day = _day(post.get("day"), today)
    action = post.get("action")
    if action == "start":
        ok = S.start(subject_id, day)
        (messages.success if ok else messages.error)(
            request, _("Get well soon.") if ok else _("There is already a phase of being ill on that day.")
        )
    elif action == "end":
        ok = S.end(subject_id, day)
        (messages.success if ok else messages.error)(
            request, _("Good that you are better.") if ok else _("The end cannot lie before the start.")
        )
    elif action == "reopen":
        if S.reopen(subject_id):
            messages.success(request, _("It goes on."))
    elif action == "remove":
        try:
            first = date.fromisoformat(post.get("start") or "")
        except ValueError:
            return day
        if S.remove(subject_id, first):
            messages.success(request, _("Removed."))
    elif action == "temperature":
        value = parse_decimal(post.get("temperature") or "")
        if value is None or not 34 <= value <= 43:
            messages.error(request, _("Please give the temperature in °C, from 34 to 43."))
            return day
        try:
            at = datetime.strptime(post.get("time") or "", "%H:%M").time()
        except ValueError:
            at = timezone.localtime().time().replace(second=0, microsecond=0)
        moment = datetime.combine(day, at)
        if day == today and moment > timezone.localtime().replace(tzinfo=None):
            messages.error(request, _("The time lies in the future."))
            return day
        from health.own import save

        replaced = post.get("replace") or ""
        if replaced and not _drop_temperature(request, replaced, quiet=True):
            return day
        save(request, "vitals", {S.TEMPERATURE: float(value)}, moment, warn=False)
        if value >= S.FEVER and not S.phase_of(subject_id, day):
            S.start(subject_id, day)
        S.touch(subject_id, day)
        messages.success(request, _("Saved."))
    elif action == "remove_entry":
        if S.remove_entry(subject_id, post.get("entry") or ""):
            messages.success(request, _("The entry has been deleted."))
    elif action == "remove_temperature":
        _drop_temperature(request, post.get("entry") or "")
    elif action in ("day", "", None):
        found = {}
        for key in post.getlist("symptom"):
            level = post.get(f"level_{key}")
            if level in ("0", "1", "2", "3"):
                found[key] = int(level)
        clock = post.get("time") or ""
        if clock:
            try:
                clock = datetime.strptime(clock, "%H:%M").strftime("%H:%M")
            except ValueError:
                from core.said import refuse

                refuse(request, _("Please give the time as hours and minutes."), "time")
                return day
            if day == today and clock > timezone.localtime().strftime("%H:%M"):
                from core.said import refuse

                refuse(request, _("The time lies in the future."), "time")
                return day
        if S.save_day(subject_id, day, found, post.getlist("test"), at=clock, entry_id=post.get("entry") or ""):
            messages.success(request, _("Saved."))
        else:
            messages.error(request, _("Choose at least one symptom."))
    return day


def _drop_temperature(request, pk: str, quiet: bool = False) -> bool:
    """A temperature the person entered, deleted (to change it, it is entered again). Only one of their own
    temperatures: a watch's value stays."""
    from health.models import Observation
    from health.views import drop_own

    if (
        not pk.isdigit()
        or not Observation.objects.filter(
            subject_id=request.user.subject_id, raw_record_id=int(pk), concept_id=S.TEMPERATURE, source=S.SOURCE
        ).exists()
    ):
        return False
    if quiet:
        from health import own

        record = own.entries(request.user.subject_id).filter(pk=int(pk)).first()
        if record is None:
            return False
        record.delete()
        return True
    return drop_own(request, int(pk))


_PAGE = spa.shell("illness", gettext_lazy("Acute complaints"))


def start_card(subject_id) -> dict | None:
    """While the person is ill (an open phase), the start page shows a card that leads straight to the entry
    (request, 2026-12-14: the day of the illness, what was entered today, the hints of this page."""
    from django.urls import reverse
    from django.utils.translation import ngettext

    phase = S.current(subject_id)
    if phase is None:
        return None
    today = timezone.localdate()
    found = [e for e in S.noted(subject_id, today, today)]
    times = sorted(e["at"] for e in found if e.get("at"))
    if not found:
        status = _("Nothing entered today yet.")
    elif times:
        status = ngettext(
            "Entered once today, at %(time)s.", "Entered %(count)s times today, last at %(time)s.", len(found)
        ) % {"count": len(found), "time": times[-1]}
    else:
        status = _("Entered today.")
    measured = S.temperatures(subject_id, today, today)
    if measured:
        last = measured[-1]
        at = timezone.localtime(last["at"]).strftime("%H:%M") if last["at"] else ""
        temperature = (
            _("Temperature %(value)s at %(time)s.") % {"value": _degrees(last["value"]), "time": at}
            if at
            else _("Temperature %(value)s.") % {"value": _degrees(last["value"])}
        )
        status = f"{status} {temperature}"
    page = reverse("illness:index")
    return {
        "heading": _("You are ill: day %(day)s") % {"day": (today - phase["start"]).days + 1},
        "status": status,
        "warnings": [str(WARNINGS[k]) for k in S.warnings(subject_id, today)],
        "symptoms": f"{page}#ill-day",
        "temperature": f"{page}#ill-temperature",
        "page": page,
    }


@login_required
def index(request):
    """The page of acute illness is a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    day = act(request, request.POST)
    return redirect(f"{request.path}?d={day.isoformat()}")


index.spa_frame = "illness"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)

"""Pages of self-care in midlife (ADR-0068): check-ups, blood pressure, men's
health, the sleep diary."""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, pstdev

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.modules import active
from core.numbers import shown
from core.rls import ensure_subject

from . import checkups as C
from . import days as D
from . import pressure as P


def _date(text):
    try:
        return date.fromisoformat(text or "")
    except ValueError:
        return None


def _int(text, low, high):
    try:
        value = int(text)
    except (TypeError, ValueError):
        return None
    return value if low <= value <= high else None


def _steps_note(subject_id) -> str:
    """The steps of sleep care are written for nights the person can arrange themselves (ADR-0179)."""
    from core import circumstances as C

    now = C.of(subject_id)
    if C.SHIFTS in now:
        return str(
            _(
                "You work shifts: a fixed time to get up does not fit a changing plan. Keep the same times within one "
                "kind of shift where you can; the other steps hold as they are."
            )
        )
    if C.POSTPARTUM in now:
        return str(
            _(
                "In the first weeks after a birth the nights follow the baby. The steps are for later; sleep when you can."
            )
        )
    if C.ILL in now:
        return str(_("While you are ill, sleep as much as you need. The steps are for when you are well again."))
    return ""


def _presets(on, module):
    from goals.presets import for_module

    return for_module(on, module) if "goals" in on else []


def _preset_links(on, module) -> list[dict]:
    from django.urls import reverse

    return [
        {"label": str(p.title), "href": f"{reverse('goals:experiments')}?preset={p.key}#new-experiment"}
        for p in _presets(on, module)
    ]


def _short(day) -> str:
    return formats.date_format(day, "SHORT_DATE_FORMAT")


# --- Check-ups -----------------------------------------------------------------------------------


def act_checkups(request, post) -> None:
    """ "done": a check-up was done on a day (not in the future); "birth_year"; "calendar": a reminder to make
    the appointment, into the calendar on a day (not in the past). For the page's forms and the API."""
    user = request.user
    today = timezone.localdate()
    action, key = post.get("action"), post.get("key")
    if action == "done" and key in C.BY_KEY:
        day = min(_date(post.get("day")) or today, today)
        C.save_done(user.subject_id, key, day)
        messages.success(
            request, _("Noted: %(what)s on %(day)s.") % {"what": C.BY_KEY[key].title, "day": day.strftime("%d.%m.%Y")}
        )
    elif action == "birth_year":
        year = _int(post.get("birth_year"), 1900, today.year)
        if year:
            user.birth_year = year
            user.save(update_fields=["birth_year"])
    elif action == "calendar" and key in C.BY_KEY:
        from planner.entry import seal
        from planner.models import PlanEntry

        day = max(_date(post.get("day")) or today, today)
        entry = PlanEntry(subject_id=user.subject_id, day=day, kind="appointment")
        seal(entry, str(C.BY_KEY[key].title), _("Check-up: please make an appointment."))
        entry.save()
        messages.success(request, _("In your calendar on %(day)s.") % {"day": day.strftime("%d.%m.%Y")})


def checkups_data(user) -> dict:
    """The check-ups and vaccinations for the person's age, each with its state in words; for the API. What the
    statutory health insurance pays for (G-BA); kindly does not judge the person's health."""
    from django.utils.translation import ngettext

    today = timezone.localdate()
    on = active(user)
    found = C.overview(
        user.subject_id,
        user.birth_year,
        today,
        women="menopause" in on or "cycle" in on or user.womens_health,
        men="men" in on,
    )

    def row(r) -> dict:
        state, last, following = r["state"], r["last"], r["next"]
        if state == "due":
            said = _("last on %(d)s") % {"d": _short(last)} if last else ""
        elif state == "soon":
            said = _("due again in %(d)s") % {"d": formats.date_format(following, "F Y")}
        elif state == "ok":
            said = _("last on %(d)s · next in %(n)s") % {"d": _short(last), "n": formats.date_format(following, "F Y")}
        else:
            said = _("done on %(d)s") % {"d": _short(last)}
        who = r["c"].who if found["both"] and r["c"].who in ("women", "men") else ""
        return {
            "key": r["c"].key,
            "title": str(r["c"].title),
            "text": str(r["c"].text),
            "who": who,
            "state": state,
            "said": said,
            "plannable": state in ("due", "soon"),
        }

    age = found["age"]
    return {
        "age": age,
        "lead": ""
        if age is None
        else ngettext("At %(age)s: %(n)s check-up is due.", "At %(age)s: %(n)s check-ups are due.", found["due"])
        % {"age": age, "n": found["due"]},
        "checks": [row(r) for r in found["checks"]],
        "vaccines": [row(r) for r in found["vaccines"]],
        "today": today,
    }


_CHECKUPS = spa.shell("checkups", gettext_lazy("Check-ups"))
_PRESSURE = spa.shell("pressure", gettext_lazy("Blood pressure"))
_MEN = spa.shell("men", gettext_lazy("Men's health"))
_SLEEP = spa.shell("sleepdiary", gettext_lazy("Sleep problems"))


@login_required
def checkups(request):
    """The check-ups are a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _CHECKUPS(request)
    act_checkups(request, request.POST)
    return redirect("selfcare:checkups")


@login_required
def checkup_calendar(request):
    """An appointment to make, into the calendar (as in women's health)."""
    if request.method == "POST":
        post = request.POST.copy()
        post["action"] = "calendar"
        act_checkups(request, post)
    return redirect("selfcare:checkups")


# --- Blood pressure ------------------------------------------------------------------------------


def save_pressure(request, post) -> None:
    """A measurement: morning or evening of a day, one or two readings (upper and lower value each)."""
    user = request.user
    today = timezone.localdate()
    day = min(_date(post.get("day")) or today, today)
    slot = post.get("slot") if post.get("slot") in ("morning", "evening") else "morning"
    readings = []
    for i in ("1", "2"):
        systolic, diastolic = _int(post.get(f"sys{i}"), 50, 260), _int(post.get(f"dia{i}"), 30, 160)
        if systolic and diastolic:
            readings.append((systolic, diastolic))
    if readings:
        P.save(user.subject_id, day, slot, readings)
        messages.success(request, _("Saved."))
    else:
        messages.error(request, _("Please enter the upper and the lower value."))


def pressure_data(user) -> dict:
    """Blood pressure for the API: the last seven days morning and evening with the average as the guidelines
    count it, and the last weeks. kindly does not judge the values."""
    from django.utils.translation import ngettext

    from core.medical import allowed

    today = timezone.localdate()
    week = P.week(user.subject_id, today)
    average = week["average"]

    def pair(found) -> str:
        return f"{found['sys']}/{found['dia']}" if found else ""

    note = ""
    if average:
        note = ngettext("average of %(n)s reading", "average of %(n)s readings", average["n"]) % {"n": average["n"]}
        if week.get("left_out"):
            note += " · " + _("without the first day (%(d)s)") % {"d": formats.date_format(week["left_out"], "D j.n.")}
    return {
        "today": today,
        "slot": "morning" if timezone.localtime().hour < P.NOON else "evening",
        "average": pair(average),
        "average_note": note,
        "morning": pair(week.get("morning")),
        "evening": pair(week.get("evening")),
        "days": [
            {
                "day": formats.date_format(d["day"], "D"),
                "morning": pair(d["morning"]),
                "evening": pair(d["evening"]),
            }
            for d in week["days"]
        ],
        "weeks": [
            {
                "span": f"{formats.date_format(w['start'], 'j.n.')}–{formats.date_format(w['end'], 'j.n.')}",
                "value": f"{w['sys']}/{w['dia']}",
                "readings": ngettext("%(n)s reading", "%(n)s readings", w["n"]) % {"n": w["n"]},
            }
            for w in P.weeks(user.subject_id, today)
        ],
        "presets": _preset_links(active(user), "bloodpressure"),
        "threshold": allowed("pressure_threshold", user.subject_id),  # a medical part (ADR-0145)
    }


@login_required
def pressure(request):
    """Blood pressure is a page of the app (ADR-0162); a form posted here saves the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PRESSURE(request)
    save_pressure(request, request.POST)
    return redirect("selfcare:pressure")


# --- Men's health --------------------------------------------------------------------------------

COMPLAINTS = {
    "weak_stream": gettext_lazy("Weak stream"),
    "urgency": gettext_lazy("Sudden urge"),
    "not_empty": gettext_lazy("Bladder not quite empty"),
    "dribbling": gettext_lazy("Dribbling"),
    "pain": gettext_lazy("Pain when passing water"),
}
LEVELS = [
    (0, gettext_lazy("not at all")),
    (1, gettext_lazy("a little")),
    (2, gettext_lazy("fairly")),
    (3, gettext_lazy("fully")),
]
WEEKS = 4


def save_men(request, post) -> date:
    """A day of men's health from the form's fields; the day."""
    today = timezone.localdate()
    day = min(_date(post.get("day")) or today, today)
    D.save(
        request.user.subject_id,
        D.MEN,
        day,
        {
            "nocturia": _int(post.get("nocturia"), 0, 10),
            "erection": _int(post.get("erection"), 0, 3),
            "desire": _int(post.get("desire"), 0, 3),
            "complaints": [c for c in post.getlist("complaint") if c in COMPLAINTS],
        },
    )
    messages.success(request, _("Saved."))
    return day


def men_data(user, wanted: str = "") -> dict:
    """Men's health for the API: the entry of the chosen day and the last four weeks in words."""
    from django.utils.translation import ngettext

    today = timezone.localdate()
    day = min(_date(wanted) or today, today)
    found = D.entries(user.subject_id, D.MEN, today - timedelta(days=7 * WEEKS - 1), today)
    nights = [p["nocturia"] for p in found.values() if isinstance(p.get("nocturia"), (int, float))]
    counted: dict = {}
    for p in found.values():
        for c in p.get("complaints") or []:
            counted[c] = counted.get(c, 0) + 1
    on = active(user)
    entry = D.entry(user.subject_id, D.MEN, day) or {}
    return {
        "day": day,
        "today": today,
        "title": "" if day == today else formats.date_format(day, "l, j. F"),
        "nocturia": entry.get("nocturia"),
        "desire": entry.get("desire"),
        "erection": entry.get("erection"),
        "chosen": list(entry.get("complaints") or []),
        "complaints": [{"key": k, "label": str(v)} for k, v in COMPLAINTS.items()],
        "levels": [{"value": v, "label": str(label)} for v, label in LEVELS],
        "prostate": "men" in on,
        "sexuality": "sexuality" in on,
        "nights": _("Up at night to pass water: %(n)s times on average") % {"n": shown(round(mean(nights), 1))}
        if nights
        else "",
        "often": ", ".join(
            f"{COMPLAINTS[k]} ({n})" for k, n in sorted(counted.items(), key=lambda kv: -kv[1]) if k in COMPLAINTS
        ),
        "entered": ngettext("%(n)s day entered.", "%(n)s days entered.", len(found)) % {"n": len(found)}
        if found
        else "",
        "presets": _preset_links(on, "men"),
        "checkups": "checkups" in on,
    }


@login_required
def men(request):
    """Men's health is a page of the app (ADR-0162); a form posted here saves the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _MEN(request)
    day = save_men(request, request.POST)
    return redirect(f"{request.path}?d={day.isoformat()}")


# --- Sleep diary ---------------------------------------------------------------------------------

QUALITY = [
    (1, gettext_lazy("very bad")),
    (2, gettext_lazy("bad")),
    (3, gettext_lazy("all right")),
    (4, gettext_lazy("good")),
    (5, gettext_lazy("very good")),
]
NIGHTS = 14


def save_sleep(request, post) -> date:
    """A night of the sleep diary from the form's fields (times, minutes, quality 1 to 5); the day after it."""
    today = timezone.localdate()
    day = min(_date(post.get("day")) or today, today)
    payload = {key: post.get(key) if D.minutes(post.get(key)) is not None else None for key in ("bed", "wake", "up")}
    payload.update(
        {
            "latency": _int(post.get("latency"), 0, 600),
            "awake": _int(post.get("awake"), 0, 600),
            "quality": _int(post.get("quality"), 1, 5),
        }
    )
    D.save(request.user.subject_id, D.SLEEP, day, payload)
    messages.success(request, _("Saved."))
    return day


def sleep_data(user, wanted: str = "") -> dict:
    """The sleep diary for the API: the night of the chosen day, and the last two weeks in words (how much of
    the time in bed the person sleeps, how regular they get up)."""
    from django.utils.translation import ngettext

    today = timezone.localdate()
    day = min(_date(wanted) or today, today)
    found = D.entries(user.subject_id, D.SLEEP, today - timedelta(days=NIGHTS - 1), today)
    rows = []
    for d in D.recent_days(today, NIGHTS):
        p = found.get(d)
        if p:
            rows.append({"day": d, "p": p, "night": D.night(p)})
    nights = [r["night"] for r in rows if r["night"]]
    ups = [D.minutes(r["p"].get("up")) for r in rows if D.minutes(r["p"].get("up")) is not None]
    spread = round(pstdev(ups)) if len(ups) >= 3 else None
    entry = D.entry(user.subject_id, D.SLEEP, day) or {}

    def line(r) -> str:
        parts = []
        if r["night"]:
            parts.append(f"{r['p'].get('bed')}–{r['p'].get('up')} · {r['night']['efficiency']} %")
        if r["p"].get("quality"):
            parts.append(_("quality") + f" {r['p']['quality']}/5")
        return " · ".join(parts)

    regular = ""
    if spread is not None:
        regular = (
            _("You get up at a very regular time.")
            if spread < 15
            else _("Your time of getting up varies by about %(m)s minutes.") % {"m": spread}
        )
    return {
        "day": day,
        "today": today,
        "title": "" if day == today else _("The night before %(d)s") % {"d": formats.date_format(day, "l, j. F")},
        "bed": entry.get("bed") or "",
        "wake": entry.get("wake") or "",
        "up": entry.get("up") or "",
        "latency": entry.get("latency"),
        "awake": entry.get("awake"),
        "quality": entry.get("quality"),
        "qualities": [{"value": v, "label": str(label)} for v, label in QUALITY],
        "efficiency": round(mean(n["efficiency"] for n in nights)) if nights else None,
        "asleep": _("%(a)s h asleep of %(b)s h in bed")
        % {
            "a": shown(round(mean(n["asleep"] for n in nights) / 60, 1)),
            "b": shown(round(mean(n["in_bed"] for n in nights) / 60, 1)),
        }
        if nights
        else "",
        "regular": regular,
        "entered": ngettext("%(n)s night entered", "%(n)s nights entered", len(rows)) % {"n": len(rows)},
        "rows": [{"day": r["day"], "label": formats.date_format(r["day"], "D j.n."), "text": line(r)} for r in rows],
        "steps_note": _steps_note(user.subject_id),
        "presets": _preset_links(active(user), "sleepcare"),
    }


@login_required
def sleep(request):
    """The sleep diary is a page of the app (ADR-0162); a form posted here saves the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _SLEEP(request)
    day = save_sleep(request, request.POST)
    return redirect(f"{request.path}?d={day.isoformat()}")


checkups.spa_frame = "checkups"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
pressure.spa_frame = "pressure"  # type: ignore[attr-defined]
men.spa_frame = "men"  # type: ignore[attr-defined]
sleep.spa_frame = "sleepdiary"  # type: ignore[attr-defined]

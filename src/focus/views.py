"""Everyday life and focus (Zielgruppen Z6, ADR-0128)."""

from __future__ import annotations

from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.medical import allowed as medical_allowed

from . import service as S


def glance(user) -> dict:
    """ "Today at a glance" for the API (Zielgruppen Z6): the day, the medications of today, the last two weeks side
    by side, and (a medical part) days with and without an intake. Short, and no rating of a medication."""
    from django.utils import formats

    from core.numbers import shown
    from health.models import Concept
    from health.views import fmt

    subject_id = user.subject_id
    day = timezone.localdate()
    today = S.today(subject_id, day)
    sleep = Concept.objects.filter(code=S.SLEEP).first()

    def slept(value) -> str:
        return "–" if value is None or sleep is None else fmt(float(value), sleep)

    def clock(value) -> str:
        return value.strftime("%H:%M") if value else ""

    tasks = today.get("tasks") or {}
    counted = []
    if tasks.get("open") is not None:
        counted.append(_("%(n)s open") % {"n": tasks["open"]})
    if tasks.get("overdue"):
        counted.append(_("%(n)s overdue") % {"n": tasks["overdue"]})
    if tasks.get("done") is not None:
        counted.append(_("%(n)s done") % {"n": tasks["done"]})
    meds = []
    for m in today.get("meds") or []:
        if m["as_needed"]:
            said = _("taken at") + " " + ", ".join(m["taken"]) if m["taken"] else _("as needed, not taken today")
        else:
            slots = []
            for slot in m["slots"]:
                if slot["state"] == "taken":
                    slots.append(f"{slot['time']} ✓" + (f" ({slot['at']})" if slot.get("at") else ""))
                elif slot["state"] == "skipped":
                    slots.append(f"{slot['time']} " + _("skipped"))
                else:
                    slots.append(f"{slot['time']} –")
            said = " · ".join(slots)
        meds.append({"label": m["label"], "text": said})
    compare = []
    if medical_allowed("med_effects", subject_id):
        names = {"loinc:93832-4": _("Sleep"), "loinc:40443-4": _("Resting heart rate")}
        for c in S.with_and_without(subject_id, day):
            rows = []
            for r in c["rows"]:
                if r["code"] == "loinc:93832-4":
                    values = f"{slept(r['with'])} / {slept(r['without'])}"
                elif r["code"] == "loinc:40443-4":
                    values = f"{shown(r['with'], 0)} / {shown(r['without'], 0)} /min"
                else:
                    values = f"{shown(r['with'], 0)} / {shown(r['without'], 0)}"
                rows.append(
                    {
                        "text": f"{names.get(r['code'], _('Mood'))}: {values}",
                        "days": _("%(a)s days with, %(b)s without") % {"a": r["n_with"], "b": r["n_without"]},
                    }
                )
            compare.append({"label": str(c["label"]), "rows": rows})
    return {
        "day": formats.date_format(day, "l, j. F"),
        "items": [
            {
                "time": clock(i.get("time")) + (f"–{clock(i['end'])}" if i.get("time") and i.get("end") else ""),
                "title": str(i["title"]),
                "source": str(i.get("source") or ""),
            }
            for i in today.get("items") or []
        ],
        "tasks": " · ".join(counted),
        "meds": meds,
        "course": [
            {
                "day": formats.date_format(r["day"], "D d.m."),
                "intakes": ", ".join(r["intakes"]) or "–",
                "sleep": slept(r["sleep"]),
                "resting": "–" if r["resting"] is None else f"{shown(r['resting'], 0)} /min",
                "mood": "–" if r["mood"] is None else shown(r["mood"], 0),
            }
            for r in S.course(subject_id, day)
        ],
        "compare": compare,
    }


index = spa.shell("focus", gettext_lazy("Today at a glance"))

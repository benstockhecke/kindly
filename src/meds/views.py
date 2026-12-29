"""The medication page (ADR-0049)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject
from core.said import refuse
from reminders.service import for_thing

from . import photo
from . import service as S
from .models import (
    EFFECT,
    FORMS,
    KINDS,
    MEDICATION,
    SKIPPED,
    SUPPLEMENT,
    TAKEN,
    Medication,
    MedicationLookup,
    MedicationPhoto,
)

MAX_TIMES = 6


def _date(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def _read(post) -> tuple[dict | None, str, str]:
    """The form's values, or None with what is wrong and the field it is in ("name", "times", "end")."""
    name = (post.get("name") or "").strip()
    if not name:
        return None, _("Please enter a name."), "name"
    times = []
    for value in post.getlist("time")[:MAX_TIMES]:
        try:
            times.append(datetime.strptime(value, "%H:%M").strftime("%H:%M"))
        except ValueError:
            continue
    as_needed = post.get("as_needed") == "on"
    if not times and not as_needed:
        return None, _("Please give the times of intake, or mark it as taken when needed."), "times"
    start, end = _date(post.get("start")), _date(post.get("end"))
    if start and end and end < start:
        return None, _("The end must not be before the start."), "end"
    return (
        {
            "name": name,
            "active": post.get("active", "").strip(),
            "strength": post.get("strength", "").strip(),
            "dose": post.get("dose", "").strip(),
            "reason": post.get("reason", "").strip(),
            "note": post.get("note", "").strip(),
            "form": post.get("form") if post.get("form") in dict(FORMS) else "other",
            "times": sorted(set(times)),
            "as_needed": as_needed,
            "start": start,
            "end": end,
            "by_email": post.get("by_email") == "on",
            "kind": post.get("kind") if post.get("kind") in dict(KINDS) else MEDICATION,
            "remind": post.get("remind") == "on",
            "assume_taken": post.get("assume_taken") == "on" and not as_needed,
        },
        "",
        "",
    )


def _med(subject_id, uid):
    """The person's medication with this uid, or None."""
    try:
        return Medication.objects.filter(subject_id=subject_id, uid=uuid.UUID(str(uid))).first()
    except ValueError:
        return None


def save_med(request, post) -> tuple[bool, Medication | None]:
    """Adds a medication or supplement ("add") or changes one of the person's ("edit", "uid") from the form's
    fields: (known, the medication). known is False when there is no such medication of theirs; the medication
    is None when the form was refused, which the messages say. For the page's form and the API."""
    subject_id = request.user.subject_id
    med = None
    if post.get("action") == "edit":
        med = _med(subject_id, post.get("uid"))
        if med is None:
            return False, None
    data, error, field = _read(post)
    if data is None:
        refuse(request, error, field)
        return True, None
    return True, S.save(subject_id, med, data)


def put_photo(request, med, upload) -> bool:
    """The photo of the package (ADR-0064): replaces the one before; kindly then reads it (ADR-0065). False,
    and said, when it is no picture kindly can read."""
    try:
        if upload.size > photo.store.MAX_BYTES:
            raise photo.Refused("size")
        photo.attach(med, upload.read())
    except photo.Refused:
        messages.error(
            request,
            _("Saved, but the photo could not be read: please choose a JPEG or PNG picture of at most 20 MB."),
        )
        return False
    messages.success(request, _("Saved. %(brand)s now reads the package; tap the product name when it appears."))
    return True


def act(request, post) -> bool:
    """What else the page can do with one of the person's medications ("uid"): "taken"/"skipped" for a time of a
    day, "needed" (taken now), "effect" (a side effect), "stop", "resume" (taken again), "delete", and with what kindly read or found
    (ADR-0065) "take_line", "lookup", "take_lookup". False when it is not theirs. For the forms and the API."""
    subject_id = request.user.subject_id
    med = _med(subject_id, post.get("uid"))
    if med is None:
        return False
    action, today = post.get("action"), timezone.localdate()
    day = _date(post.get("day")) or today
    if not today - timedelta(days=S.BACK_DAYS) <= day <= today:  # past days, never the future (request, 2026-12-14
        messages.error(request, _("Intake can be entered for today and the last %(n)s days.") % {"n": S.BACK_DAYS})
        return True
    if action in ("take_line", "lookup", "take_lookup"):
        _helper(request, med, action, post)
    elif action in (TAKEN, SKIPPED) and post.get("slot") in med.times:
        S.record(med, action, day, post["slot"])
    elif action == "open" and post.get("slot") in med.times:  # taken back
        if S.unrecord(med, day, post["slot"]):
            if med.assume_taken:  # taken unless the person says otherwise: it counts as taken again
                S.assume(med)
                messages.success(request, _("Taken back: this intake counts as taken again."))
            else:
                messages.success(request, _("Taken back: this intake is open again."))
    elif action == "needed" and med.as_needed:
        S.record(med, TAKEN, day)
        messages.success(request, _("Noted: taken now.") if day == today else _("Noted as taken on that day."))
    elif action == "remove_needed":
        if S.remove_as_needed(med, post.get("entry")):
            messages.success(request, _("The intake has been removed."))
    elif action == EFFECT:
        try:
            strength = max(0, min(3, int(post.get("strength", 1))))
        except ValueError:
            strength = 1
        S.record(med, EFFECT, today, strength=strength, description=(post.get("text") or "").strip())
        messages.success(request, _("The side effect is noted. Please talk about it with your doctor."))
    elif action == "stop":
        med.end = today
        med.save(update_fields=["end"])
        S.remind(med)
        messages.success(request, _("Ended as of today. It stays in the list of earlier medications."))
    elif action == "resume" and med.end is not None:  # request, 2026-12-17: "Nehme ich wieder"
        med.end = None
        med.save(update_fields=["end"])
        S.remind(med)
        messages.success(request, _("Taken again: it is back in your current list."))
    elif action == "delete":
        S.delete(med)
        messages.success(request, _("The medication and its entries have been deleted."))
    return True


STRENGTHS = (gettext_lazy("hardly"), gettext_lazy("mild"), gettext_lazy("noticeable"), gettext_lazy("strong"))


def _card(m: dict) -> dict:
    """One current medication as its card shows it: what, how much and when, how the intake went, side effects."""
    from django.utils import formats
    from django.utils.translation import ngettext

    line = [m["dose"]] if m["dose"] else []
    line.append(_("when needed") if m["as_needed"] else ", ".join(m["times"]))
    if m["reason"]:
        line.append(_("for") + " " + m["reason"])
    intake = ""
    if m["adherence"]:
        intake = _("Last 14 days: %(taken)s of %(planned)s intakes marked as taken (%(percent)s %%).") % m["adherence"]
    needed = ""
    if m["as_needed"]:
        n = m["needed_recent"]
        needed = (
            ngettext("Taken once in the last 30 days.", "Taken %(n)s times in the last 30 days.", n) % {"n": n}
            if n
            else _("Not taken in the last 30 days.")
        )
    return {
        "uid": str(m["med"].uid),
        "label": m["label"],
        "form": str(m["form"]),
        "active": m["active"],
        "line": " · ".join(line),
        "note": m["note"],
        "as_needed": m["as_needed"],
        "unreminded": not m["as_needed"] and not m["remind"] and not m["med"].assume_taken,
        "assume_taken": m["med"].assume_taken,
        "photo": reverse("meds:photo", args=[m["photo"]]) if m["photo"] else "",
        "intake": intake,
        "needed": needed,
        "effects": [
            f"{formats.date_format(e['day'], 'SHORT_DATE_FORMAT')}: {e['text'] or '–'} ({STRENGTHS[e['strength'] or 0]})"
            for e in m["effects"]
        ],
    }


AHEAD = 7  # days of the plan kept for offline use (ADR-0163)


def page(user, only: str = MEDICATION, wanted: str = "") -> dict:
    """The medications, or the supplements on a page of their own (request, 2026-12-07; for the API. ``wanted``: a
    day of the last BACK_DAYS whose plan is shown to enter or take back what was taken (request, 2026-12-14."""
    from django.utils import formats

    subject_id = user.subject_id
    today = timezone.localdate()
    supplement = only == SUPPLEMENT
    day = _date(wanted) or today
    day = min(max(day, today - timedelta(days=S.BACK_DAYS)), today)

    def plan(day) -> list[dict]:
        return [
            {
                "uid": str(p["med"].uid),
                "slot": p["slot"],
                "label": p["label"],
                "dose": p["dose"],
                "state": p["state"],
                "assumed": p["assumed"],
                "assume_taken": p["assume_taken"],
            }
            for p in S.day_plan(subject_id, day)
            if (p["med"].kind == SUPPLEMENT) == supplement
        ]

    return {
        "supplement_page": supplement,
        "today": today,
        "day": day,
        "first_day": today - timedelta(days=S.BACK_DAYS),
        "plan": plan(day),
        "as_needed": [
            {"uid": str(m.uid), "label": S.label(m)}
            for m in S.current(subject_id, day)
            if m.as_needed and (m.kind == SUPPLEMENT) == supplement
        ],
        "taken_as_needed": [
            {
                "id": str(e["id"]),
                "uid": str(e["med"].uid),
                "label": S.label(e["med"]),
                "time": timezone.localtime(e["at"]).strftime("%H:%M") if e["day_known"] else "",
            }
            for e in (
                {**e, "day_known": timezone.localtime(e["at"]).date() == day}
                for e in S.taken_as_needed(subject_id, day)
            )
            if (e["med"].kind == SUPPLEMENT) == supplement
        ],
        # the plan of the next days, for offline use (ADR-0163): the device shows the right day after midnight
        "ahead": [
            {"day": today + timedelta(days=n), "plan": plan(today + timedelta(days=n))} for n in range(1, AHEAD + 1)
        ],
        "current": [_card(m) for m in S.overview(subject_id) if m["supplement"] == supplement],
        "ended": [
            {
                "uid": str(m.uid),
                "label": S.label(m),
                "until": formats.date_format(m.end, "SHORT_DATE_FORMAT"),
            }
            for m in S.ended(subject_id)
            if (m.kind == SUPPLEMENT) == supplement
        ],
        "kinds": [{"key": key, "label": str(label)} for key, label in KINDS],
        "forms": [{"key": key, "label": str(label)} for key, label in FORMS],
        "strengths": [str(label) for label in STRENGTHS],
        "lookup_offered": settings.KINDLY_PRODUCT_LOOKUP,
    }


def editing(user, uid) -> dict | None:
    """One of the person's medications for the form, with what kindly read on the package and found on the web
    (ADR-0065); None when it is not theirs."""
    med = _med(user.subject_id, uid)
    if med is None:
        return None
    reminder = for_thing(user.subject_id, S.KIND, str(med.uid))
    picture = MedicationPhoto.objects.filter(medication=med).values_list("uid", flat=True).first()
    helpers = _helpers(med)
    lookup = helpers.get("lookup")
    return {
        "uid": str(med.uid),
        **S.text(med),
        "form": med.form,
        "times": med.times,
        "as_needed": med.as_needed,
        "kind": med.kind,
        "remind": med.remind,
        "assume_taken": med.assume_taken,
        "photo": reverse("meds:photo", args=[picture]) if picture else "",
        "start": med.start,
        "end": med.end,
        "by_email": bool(reminder and reminder.by_email),
        "reading": helpers.get("reading") or "",
        "lines": helpers.get("lines") or [],
        "lookup": {
            "status": lookup["status"],
            "active": lookup.get("active") or "",
            "strength": lookup.get("strength") or "",
            "sources": [
                {"url": s.get("url", ""), "title": (s.get("title") or "")[:60]} for s in lookup.get("sources") or []
            ],
        }
        if lookup
        else None,
        "lookup_offered": helpers["lookup_offered"],
        "lookup_query": helpers["lookup_query"],
    }


_MEDS = spa.shell("meds", gettext_lazy("Medications"))
_SUPPLEMENTS = spa.shell("supplements", gettext_lazy("Supplements"))


@login_required
def index(request, only=MEDICATION):
    """Medications, or supplements on a page of their own (request, 2026-12-07: pages of the app (ADR-0162). A form
    posted here, as pages that have not moved do, acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return (_SUPPLEMENTS if only == SUPPLEMENT else _MEDS)(request)
    post = request.POST
    if post.get("action") in ("add", "edit"):
        known, med = save_med(request, post)
        if not known:
            raise Http404
        if med is None:
            return redirect(request.get_full_path())
        if post.get("photo_remove") == "on":
            MedicationPhoto.objects.filter(medication=med).delete()
        upload = request.FILES.get("photo")
        if upload:
            if put_photo(request, med, upload):
                return redirect(f"{reverse('meds:index')}?edit={med.uid}#from-photo")
            return redirect(request.path)
        messages.success(request, _("Saved."))
        return redirect(request.path)
    if not act(request, post):
        raise Http404
    if post.get("action") in ("take_line", "lookup", "take_lookup"):
        return redirect(f"{reverse('meds:index')}?edit={post.get('uid')}#from-photo")
    return redirect(request.path)


@login_required
def supplements(request):
    return index(request, only=SUPPLEMENT)


index.spa_frame = "meds"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
supplements.spa_frame = "supplements"  # type: ignore[attr-defined]  # its own tabs


def _helpers(med) -> dict:
    """What the worker read on the package and found on the web (ADR-0065)."""
    from core import notes

    from .models import MedicationLookup
    from .reading import ref_lines, ref_lookup

    text = S.text(med)
    found = {
        "lookup_offered": settings.KINDLY_PRODUCT_LOOKUP,
        "lookup_query": " ".join(x for x in (text["name"], text["strength"]) if x and x != "–"),
    }
    picture = MedicationPhoto.objects.filter(medication=med).first()
    if picture and picture.reading:
        found["reading"] = picture.reading.get("status")
        if picture.reading.get("box"):
            try:
                found["lines"] = notes.decrypt(
                    picture.reading["box"], subject_id=med.subject_id, ref=ref_lines(picture)
                )["lines"]
            except Exception:  # noqa: BLE001
                found["lines"] = []
    lookup = MedicationLookup.objects.filter(medication=med).first()
    if lookup:
        try:
            box = notes.decrypt(lookup.box, subject_id=med.subject_id, ref=ref_lookup(lookup))
        except Exception:  # noqa: BLE001
            box = {}
        found["lookup"] = {"status": lookup.status, **box}
    return found


def _helper(request, med, action, post) -> None:
    """Take a line read on the package as the name; look the product up on
    the web; take the suggestion over (ADR-0065)."""
    from core import notes

    from .models import MedicationLookup
    from .reading import ref_lookup

    subject_id = med.subject_id
    data = S.text(med)
    if action == "take_line":
        line = (post.get("line") or "").strip()[:120]
        if line:
            data["name"] = line
            _store_text(med, data)
    elif action == "lookup" and settings.KINDLY_PRODUCT_LOOKUP:
        query = " ".join(x for x in (data["name"], data["strength"]) if x and x != "–")[:150]
        MedicationLookup.objects.filter(medication=med).delete()
        lookup = MedicationLookup(subject_id=subject_id, medication=med)
        lookup.box = notes.encrypt({"query": query}, subject_id=subject_id, ref=ref_lookup(lookup))
        lookup.save()
    elif action == "take_lookup":
        lookup = MedicationLookup.objects.filter(medication=med, status=MedicationLookup.FOUND).first()
        if lookup:
            box = notes.decrypt(lookup.box, subject_id=subject_id, ref=ref_lookup(lookup))
            data["active"] = box.get("active") or data["active"]
            data["strength"] = data["strength"] or box.get("strength", "")
            _store_text(med, data)
            messages.success(request, _("Taken over. Please compare it with the package."))


def _product(lookup, subject_id) -> dict:
    from core import notes

    from .reading import ref_lookup

    box = notes.decrypt(lookup.box, subject_id=subject_id, ref=ref_lookup(lookup))
    return {
        "uid": str(lookup.uid),
        "status": lookup.status,
        "pzn": box.get("pzn", ""),
        "name": box.get("name", ""),
        "strength": box.get("strength", ""),
        "form": box.get("form", "") if box.get("form") in dict(FORMS) else "",
        "active": box.get("active", ""),
        "lines": box.get("lines") or [],
        "sources": [{"url": s.get("url", ""), "title": (s.get("title") or "")[:60]} for s in box.get("sources") or []],
    }


def look_up_barcode(subject_id, code: str) -> dict:
    """A product by the PZN in a barcode (ADR-0174), for the form before the medication is saved: the worker
    searches (only the PZN leaves kindly). The person's earlier barcode lookups go."""
    from core import notes

    from .lookup import pzn_of
    from .reading import ref_lookup

    pzn = pzn_of(code)
    empty = {**EMPTY, "uid": None}
    if not pzn:
        return {**empty, "status": "none"}
    if not settings.KINDLY_PRODUCT_LOOKUP:
        return {**empty, "pzn": pzn, "status": "unavailable"}
    MedicationLookup.objects.filter(subject_id=subject_id, medication__isnull=True).delete()
    lookup = MedicationLookup(subject_id=subject_id, medication=None)
    lookup.box = notes.encrypt({"pzn": pzn}, subject_id=subject_id, ref=ref_lookup(lookup))
    lookup.save()
    return _product(lookup, subject_id)


EMPTY = {"pzn": "", "name": "", "strength": "", "form": "", "active": "", "lines": [], "sources": []}


def look_up_package(subject_id, upload) -> dict:
    """A product by a photo of its package's front (ADR-0174): the worker reads it (Tesseract, here) and, when the
    product lookup is on, searches the name and strength it read. The photo is dropped once read."""
    import base64

    from core import notes

    from .reading import ref_lookup

    try:
        if upload.size > photo.store.MAX_BYTES:
            raise photo.Refused("size")
        jpeg = photo.prepared(upload.read())
    except photo.Refused:
        return {**EMPTY, "uid": None, "status": "refused"}
    MedicationLookup.objects.filter(subject_id=subject_id, medication__isnull=True).delete()
    lookup = MedicationLookup(subject_id=subject_id, medication=None)
    lookup.box = notes.encrypt(
        {"image": base64.b64encode(jpeg).decode(), "search": bool(settings.KINDLY_PRODUCT_LOOKUP)},
        subject_id=subject_id,
        ref=ref_lookup(lookup),
    )
    lookup.save()
    return {**EMPTY, "uid": str(lookup.uid), "status": lookup.status}


def product_found(subject_id, uid) -> dict | None:
    lookup = MedicationLookup.objects.filter(subject_id=subject_id, uid=uid, medication__isnull=True).first()
    return _product(lookup, subject_id) if lookup else None


def _store_text(med, data) -> None:
    from core import notes

    med.box = notes.encrypt({f: (data.get(f) or "")[:300] for f in S.FIELDS}, subject_id=med.subject_id, ref=S.ref(med))
    med.save(update_fields=["box"])


@login_required
def package_photo(request, uid):
    """The photo of a package, decrypted; only for the person (ADR-0064)."""
    from django.http import HttpResponse
    from django.shortcuts import get_object_or_404

    found = get_object_or_404(MedicationPhoto, uid=uid, subject_id=request.user.subject_id)
    response = HttpResponse(photo.opened(found), content_type=found.mime)
    response["Content-Disposition"] = 'inline; filename="package.jpg"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox; frame-ancestors 'none'"
    return response

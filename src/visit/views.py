"""Report for an appointment and emergency card (ADR-0052)."""

from __future__ import annotations

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import notes, spa
from core.rls import ensure_subject

from . import report as R
from .models import EmergencyCard, VisitNote

PERIODS = (14, 30, 90, 180)
BLOOD_GROUPS = ("", "0+", "0-", "A+", "A-", "B+", "B-", "AB+", "AB-")
CARD_FIELDS = ("blood_group", "allergies", "conditions", "implants", "donor", "other")


def _open(row, subject_id, ref) -> dict:
    if row is None:
        return {}
    try:
        return notes.decrypt(row.box, subject_id=subject_id, ref=ref)
    except Exception:  # noqa: BLE001
        return {}


def tiles():
    def report_tile(subject_id):
        return {
            "title": _("Report for an appointment"),
            "url": reverse("visit:report"),
            "text": _(
                "One page for your doctor or therapist: values, medications, laboratory, your questions. "
                "To print or show."
            ),
            "count": "",
        }

    def card_tile(subject_id):
        filled = EmergencyCard.objects.filter(subject_id=subject_id).exists()
        return {
            "title": _("Emergency card"),
            "url": reverse("visit:emergency"),
            "text": _("What helpers need to know: allergies, illnesses, medications, whom to call."),
            "count": _("filled in") if filled else "",
        }

    return [report_tile, card_tile]


def _note(subject_id):
    return VisitNote.objects.filter(subject_id=subject_id).first(), f"visit-{subject_id}"


def save_questions(request, questions: str = "", add: str = "") -> None:
    """The person's questions for the appointment; ``add`` takes over a suggested one instead (its key)."""
    subject_id = request.user.subject_id
    note, ref = _note(subject_id)
    questions = (questions or "").strip()
    suggested = R.MENOPAUSE_QUESTIONS.get(add or "")
    if suggested is not None:  # take over a suggested question
        questions = _open(note, subject_id, ref).get("questions", "").strip()
        if str(suggested) not in questions:
            questions = f"{questions}\n{suggested}".strip()
    note = note or VisitNote(subject_id=subject_id)
    note.box = notes.encrypt({"questions": questions[:3000]}, subject_id=subject_id, ref=ref)
    note.save()
    messages.success(request, _("Your questions are saved."))


def report_data(request, wanted: str = "", wanted_days: str = "") -> dict:
    """The report for an appointment, for the API: which versions and periods there are, the person's questions,
    and the report itself as a document (HTML of the server's templates, which the share view and the print
    use too): the app shows it and never builds it (ADR-0162)."""
    from django.template.loader import render_to_string

    from core.modules import active
    from meds.service import overview

    from .kinds import KINDS, offered

    user = request.user
    subject_id = user.subject_id
    note, ref = _note(subject_id)
    on = active(user)
    kinds = offered(on)
    kind = KINDS.get(wanted or "")
    kind = kind if kind in kinds else KINDS["general"]  # a version per field (Zielgruppen Z0.5)
    sections = set(kind.sections)
    try:
        days = int(wanted_days or kind.days)
    except ValueError:
        days = kind.days
    days = days if days in PERIODS else kind.days
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    questions = _open(note, subject_id, ref).get("questions", "")
    menopause, suggestions = None, []
    if "menopause" in on and "menopause" in sections:
        from women.menopause import report as menopause_report

        menopause = menopause_report(subject_id, start, end)
        suggestions = [(k, q) for k, q in R.MENOPAUSE_QUESTIONS.items() if str(q) not in questions]
    extra = []
    for key, template, compute in kind.extra:
        found = compute(subject_id, start, end)
        if found:
            extra.append({"key": key, "template": template, "data": found})
    document = render_to_string(
        "visit/_report_document.html",
        {
            "kind": kind,
            "menopause": menopause,
            "extra": extra,
            "start": start,
            "end": end,
            "user": user,
            "today": end,
            "values": R.values(subject_id, start, end, kind.values) if "values" in sections else [],
            "cpap": R.cpap(subject_id, start, end) if "cpap" in on and "cpap" in sections else None,
            "lab": R.lab(subject_id) if "lab" in sections else None,
            "questionnaires": R.questionnaires(subject_id, start, kind.instruments)
            if "questionnaires" in sections
            else [],
            "meds": overview(subject_id) if "meds" in sections else None,
            "show_meds": "meds" in sections,
            "questions": questions,
        },
        request=request,
    )
    return {
        "kind": {"key": kind.key, "title": str(kind.title), "for_whom": str(kind.for_whom)},
        "kinds": [{"key": k.key, "title": str(k.title), "for_whom": str(k.for_whom)} for k in kinds],
        "days": days,
        "periods": list(PERIODS),
        "questions": questions,
        "suggestions": [{"key": k, "text": str(q)} for k, q in suggestions],
        "document": document,
    }


_REPORT = spa.shell("report", gettext_lazy("Report for an appointment"))
_CARD = spa.shell("emergency", gettext_lazy("Emergency card"))


@login_required
def report(request):
    """The report is a page of the app (ADR-0162); a form posted here saves the questions the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _REPORT(request)
    save_questions(request, request.POST.get("questions") or "", request.POST.get("add") or "")
    return redirect(f"{reverse('visit:report')}?days={request.POST.get('days', 30)}&for={request.POST.get('for', '')}")


def save_card(request, post) -> None:
    """The emergency card from the form's fields; "contact": up to five of the person's contacts to call."""
    from contacts.models import Contact

    subject_id = request.user.subject_id
    card = EmergencyCard.objects.filter(subject_id=subject_id).first() or EmergencyCard(subject_id=subject_id)
    data = {f: (post.get(f) or "").strip()[:1000] for f in CARD_FIELDS}
    data["blood_group"] = data["blood_group"] if data["blood_group"] in BLOOD_GROUPS else ""
    card.box = notes.encrypt(data, subject_id=subject_id, ref=f"emergency-{subject_id}")
    ids = {str(pk) for pk in Contact.objects.filter(subject_id=subject_id).values_list("pk", flat=True)}
    card.contacts = [int(i) for i in post.getlist("contact") if i in ids][:5]
    card.save()
    messages.success(request, _("Saved. Print the card or keep it at hand on your phone."))


def card_data(user) -> dict:
    """The emergency card for the API: what is on it, the medications from the plan as the card prints them, and
    the address book to choose whom to call."""
    from django.utils import formats

    from contacts.models import Contact
    from core import brand
    from meds.service import overview

    subject_id = user.subject_id
    card = EmergencyCard.objects.filter(subject_id=subject_id).first()
    data = _open(card, subject_id, f"emergency-{subject_id}")
    contacts = list(Contact.objects.filter(subject_id=subject_id).order_by("name"))
    chosen = set(card.contacts) if card else set()

    def line(m) -> str:
        found = m["label"] + (f" ({m['active']})" if m["active"] else "") + (f" {m['dose']}" if m["dose"] else "")
        return found + (f" ({_('when needed')})" if m["as_needed"] else f" ({', '.join(m['times'])})")

    meds = overview(subject_id)
    who = user.official_name or user.mail_to
    return {
        "has_card": card is not None,
        **{f: data.get(f, "") for f in CARD_FIELDS},
        "who": who + (" · " + _("born %(year)s") % {"year": user.birth_year} if user.birth_year else ""),
        "medications": "; ".join(line(m) for m in meds if not m["supplement"]),
        "supplements": "; ".join(line(m) for m in meds if m["supplement"]),
        "blood_groups": [g for g in BLOOD_GROUPS if g],
        "contacts": [{"id": c.pk, "name": c.name, "phone": c.phone, "chosen": c.pk in chosen} for c in contacts],
        "source": _("from %(brand)s, as of %(today)s")
        % {"brand": brand.name(), "today": formats.date_format(timezone.localdate(), "SHORT_DATE_FORMAT")},
    }


@login_required
def emergency(request):
    """The emergency card is a page of the app (ADR-0162); a form posted here saves it the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _CARD(request)
    save_card(request, request.POST)
    return redirect("visit:emergency")


report.spa_frame = "report"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
emergency.spa_frame = "emergency"  # type: ignore[attr-defined]

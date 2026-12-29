"""
Documents (ADR-0044): upload, list by category, show, change, delete. Only
the person's own documents; the file is decrypted for each request and
served in a sandbox so that a document can never run anything in kindly.
"""

from __future__ import annotations

from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from contacts.models import Contact
from core import spa
from core.rls import ensure_subject
from core.said import refuse

from . import store
from .models import CATEGORIES, Document

REFUSALS = {
    "type": gettext_lazy("Please upload a PDF, JPEG or PNG file."),
    "size": gettext_lazy("The file is larger than 20 MB."),
    "image": gettext_lazy("The picture could not be read."),
}


def _date(text):
    try:
        found = date.fromisoformat(text) if text else None
    except ValueError:
        return None
    return found if found is None or found <= date.today() else None


def default_title(category: str, issued_on=None) -> str:
    """The kind of document and its date, e.g. "Laboratory report, 12/8/2026"."""
    from django.utils import formats, timezone

    day = issued_on or timezone.localdate()
    return f"{dict(CATEGORIES).get(category, category)}, {formats.date_format(day, 'SHORT_DATE_FORMAT')}"


def upload(request, post, file) -> Document | None:
    """Stores an uploaded document encrypted, from the form's fields; None, and said, when the file is missing or
    refused (no PDF, JPEG or PNG; too large; an unreadable picture). For the page's form and the API."""
    subject_id = request.user.subject_id
    if file is None:
        messages.error(request, _("Please choose a file."))
        return None
    if file.size > store.MAX_BYTES:
        messages.error(request, REFUSALS["size"])
        return None
    try:
        data, mime = store.cleaned(file.read())
    except store.Refused as refused:
        messages.error(request, REFUSALS[str(refused)])
        return None
    category = post.get("category") if post.get("category") in dict(CATEGORIES) else "other"
    contact = Contact.objects.filter(subject_id=subject_id, pk=post.get("contact") or 0).first()
    issued_on = _date(post.get("issued_on"))
    # Never the file name (DA-14): "Arztbrief_Nachname_Vorname.pdf" would name the person.
    title = (post.get("title") or "").strip()[:200] or default_title(category, issued_on)
    document = Document(
        subject_id=subject_id,
        category=category,
        mime=mime,
        size=len(data),
        contact=contact,
        title=title,
        issued_on=issued_on,
    )
    store.seal(document, data, (post.get("note") or "").strip()[:2000])
    if category == "lab":
        document.extraction = {"status": "pending"}  # the worker reads the values (ADR-0044)
    document.save()
    messages.success(request, _("The document has been stored."))
    return document


def change(request, document, post) -> None:
    """Title, kind, date, sender and note of a document, from the form's fields."""
    document.title = (post.get("title") or document.title).strip()[:200]
    if post.get("category") in dict(CATEGORIES):
        document.category = post["category"]
        if document.category == "lab" and not document.extraction:
            document.extraction = {"status": "pending"}
    document.issued_on = _date(post.get("issued_on"))
    document.contact = Contact.objects.filter(subject_id=document.subject_id, pk=post.get("contact") or 0).first()
    store.replace_note(document, (post.get("note") or "").strip()[:2000])
    document.save()
    messages.success(request, _("Saved."))


def read_again(document) -> None:
    """The worker reads the values of the document again; values already taken over stay."""
    document.extraction = {"status": "pending"}
    document.save(update_fields=["extraction"])


def _contacts(subject_id) -> list[dict]:
    return [{"id": c.pk, "name": c.name} for c in Contact.objects.filter(subject_id=subject_id)]


def listing(user, chosen: str = "") -> dict:
    """The person's documents, all or of one kind, newest first; for the API."""
    from django.utils import formats

    subject_id = user.subject_id
    documents = Document.objects.filter(subject_id=subject_id).defer("content", "nonce", "key_box")
    if chosen in dict(CATEGORIES):
        documents = documents.filter(category=chosen)
    counts = {c: 0 for c, _l in CATEGORIES}
    for category in Document.objects.filter(subject_id=subject_id).values_list("category", flat=True):
        counts[category] += 1
    rows = []
    for d in _with_sample_day(documents.select_related("contact")):
        day = d.issued_on or d.sampled
        rows.append(
            {
                "uid": str(d.uid),
                "title": d.title,
                "dated": formats.date_format(day, "SHORT_DATE_FORMAT") if day else "",
                "uploaded": formats.date_format(d.created_at, "SHORT_DATE_FORMAT"),
                "category": str(d.get_category_display()),
                "sender": d.contact.name if d.contact else "",
                "values_found": (d.extraction or {}).get("status") == "found",
            }
        )
    return {
        "documents": rows,
        "categories": [{"key": c, "label": str(label), "count": counts[c]} for c, label in CATEGORIES],
        "chosen": chosen if chosen in dict(CATEGORIES) else "",
        "contacts": _contacts(subject_id),
        "today": date.today(),
    }


def _earlier_text(e: dict) -> str:
    from django.utils import formats

    from core import brand

    said = _("old comparison value %(v)s from %(day)s") % {
        "v": e["value"],
        "day": formats.date_format(e["day"], "SHORT_DATE_FORMAT"),
    }
    state = {
        "same": _("already in %(brand)s, matches") % {"brand": brand.name()},
        "differs": _("%(brand)s has %(there)s for that day; left as it is")
        % {"brand": brand.name(), "there": e["there"]},
        "taken": _("taken over"),
        "new": _("will be taken over"),
    }[e["state"]]
    return f"{said}: {state}"


def detail_data(request, document) -> dict:
    """One document for the API: what it is, how to change it, and the values the worker read in a laboratory
    report, each with what is stored for it now (ADR-0044)."""
    from django.template.defaultfilters import filesizeformat
    from django.urls import reverse
    from django.utils import formats
    from django.utils.translation import ngettext

    x = document.extraction or {}
    meta = [str(document.get_category_display())]
    if document.issued_on:
        meta.append(formats.date_format(document.issued_on, "j. F Y"))
    if document.contact:
        meta.append(document.contact.name)
    meta.append(filesizeformat(document.size))
    found = _found(request, document) if x.get("status") in ("found", "taken") else []
    skipped = x.get("skipped") or []
    text = lambda value: "" if value is None else str(value)  # noqa: E731
    return {
        "uid": str(document.uid),
        "title": document.title,
        "meta": " · ".join(meta),
        "image": document.mime.startswith("image/"),
        "file": reverse("documents:file", args=[document.uid]),
        "category": document.category,
        "issued_on": document.issued_on,
        "contact": document.contact_id,
        "note": store.note_of(document),
        "categories": [{"key": c, "label": str(label), "count": 0} for c, label in CATEGORIES],
        "contacts": _contacts(document.subject_id),
        "status": x.get("status") or "",
        "scanned": x.get("method") == "ocr",
        "skipped": ngettext(
            "One line was not recognised: %(names)s. You can enter it by hand.",
            "%(n)s lines were not recognised: %(names)s. You can enter them by hand.",
            len(skipped),
        )
        % {"n": len(skipped), "names": ", ".join(skipped)}
        if skipped
        else "",
        "taken": ngettext(
            "%(n)s of %(total)s values found is in your laboratory values.",
            "%(n)s of %(total)s values found are in your laboratory values.",
            x.get("taken") or 0,
        )
        % {"n": x.get("taken") or 0, "total": len(found)}
        if x.get("status") == "taken"
        else "",
        "sampled": x.get("sampled_on") or (document.issued_on.isoformat() if document.issued_on else ""),
        "found": [
            {
                "index": r["index"],
                "name": str(r["name"]),
                "line": r.get("line") or "",
                "value": text(r.get("value")),
                "unit": r.get("unit") or "",
                "units": [{"key": u, "label": str(label)} for u, label in r["units"]],
                "unit_ok": bool(r.get("unit_ok")),
                "low": text(r.get("low")),
                "high": text(r.get("high")),
                "taken": r["taken"],
                "checked": r["checked"],
                "earlier": [
                    {"text": _earlier_text(e), "state": e["state"], "choosable": e["state"] in ("new", "taken")}
                    for e in r["earlier"]
                ],
            }
            for r in found
        ],
    }


_LIST = spa.shell("documents", gettext_lazy("Documents"), width="wide")
_ONE = spa.shell("documents", gettext_lazy("Documents"), width="wide")


@login_required
def index(request):
    """The documents are pages of the app (ADR-0162); a form posted here uploads the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _LIST(request)
    document = upload(request, request.POST, request.FILES.get("file"))
    return redirect("documents:detail", uid=document.uid) if document else redirect("documents:index")


@login_required
def detail(request, uid):
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    document = get_object_or_404(Document, uid=uid, subject_id=subject_id)
    if request.method != "POST":
        return _ONE(request, uid)
    action = request.POST.get("action")
    if action == "delete":
        document.delete()
        messages.success(request, _("The document has been deleted."))
        return redirect("documents:index")
    if action == "read":
        read_again(document)
    elif action == "take":
        take(request, document, request.POST)
    else:
        change(request, document, request.POST)
    return redirect("documents:detail", uid=uid)


index.spa_frame = "documents"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
detail.spa_frame = "documents"  # type: ignore[attr-defined]


def _found(request, document) -> list:
    """The values the worker found, with the units each value may have; for
    the ones taken over, what is stored now (it may have been changed)."""
    from health.models import Concept
    from health.units import label as unit_label

    items = (document.extraction or {}).get("items") or []
    concepts = Concept.objects.in_bulk([i["code"] for i in items])
    taken = _taken(request, document)  # also after reading again: what is already taken over stays ticked
    rows = []
    for index, item in enumerate(items):
        concept = concepts.get(item["code"])
        if concept is None:
            continue
        stored = taken.get(item["code"])
        shown = dict(item)
        if stored is not None:
            shown.update(
                value=stored.payload.get("value"),
                unit=stored.payload.get("unit"),
                low=stored.payload.get("reference_low"),
                high=stored.payload.get("reference_high"),
                unit_ok=True,
            )
        from health.views import as_entered

        for key in ("value", "low", "high"):
            if isinstance(shown.get(key), (int, float)):
                shown[key] = as_entered(shown[key])
        shown["earlier"] = _earlier(request, document, concept, shown.get("unit") or concept.unit, item.get("previous"))
        rows.append(
            {
                **shown,
                "index": index,
                "name": concept.name,
                "taken": stored is not None,
                "record": stored.pk if stored is not None else None,
                "units": [(u, unit_label(u) or "–") for u in [concept.unit, *concept.alt_units]],
                "checked": stored is not None if taken else bool(item.get("plausible") and item.get("unit_ok")),
            }
        )
    return rows


def _decimal(text):
    from core.numbers import parse_or_none

    return parse_or_none(text)  # an ambiguous "1.234" is no value (I18N-02)


def _with_sample_day(documents) -> list:
    """The day of the blood sample a report names, for the list when the document has no date of its own."""
    found = list(documents)
    for d in found:
        d.sampled = _date((d.extraction or {}).get("sampled_on"))
    return found


def _taken(request, document) -> dict:
    """concept code -> the laboratory value taken over from this document (still there)."""
    from health.views import _own_lab_records

    found = {}
    for record in _own_lab_records(request).filter(payload__document=str(document.uid)).order_by("first_seen_at"):
        if not record.payload.get("previous"):  # earlier comparison values are kept apart (_earlier)
            found[record.payload.get("concept")] = record
    return found


def _earlier(request, document, concept, unit: str, previous: list) -> list[dict]:
    """The earlier comparison values a report prints next to a value (Ben,
    2026-12-07), each against what kindly already has for that day:
    "taken" (from this report), "same" (already there, matches), "differs"
    (already there with another value: shown, not changed) or "new"."""
    from datetime import date

    from health.models import Observation
    from health.views import _own_lab_records

    rows = []
    for item in previous or []:
        try:
            day = date.fromisoformat(item["date"])
            canonical = concept.to_canonical(float(item["value"]), unit)
        except (KeyError, TypeError, ValueError):
            continue
        mine = (
            _own_lab_records(request)
            .filter(
                payload__document=str(document.uid),
                payload__previous=True,
                payload__concept=concept.code,
                payload__sampled_at__startswith=day.isoformat(),
            )
            .first()
        )
        there = Observation.objects.filter(subject_id=request.user.subject_id, concept=concept, day=day).first()
        if mine is not None:
            state = "taken"
        elif there is None:
            state = "new"
        elif abs(there.value - canonical) <= max(abs(canonical) * 0.01, 10**-concept.decimals):
            state = "same"
        else:
            state = "differs"
        rows.append(
            {
                "value": item["value"],
                "day": day,
                "state": state,
                "record": mine,
                "there": there.value if there is not None else None,
            }
        )
    return rows


def take(request, document, post) -> None:
    """Take over, change or remove the values of a report (request, 2026-12-07: also
    afterwards). A ticked row is stored as a laboratory value like one entered
    by hand (health.views._save_lab), naming the document; a changed row
    replaces its value; a row no longer ticked removes it again."""
    from health.models import Concept
    from health.views import _lab_payload, _save_lab

    items = (document.extraction or {}).get("items") or []
    sampled = _date(post.get("sampled_on"))
    if sampled is None:
        refuse(request, _("Please give the date of the blood sample."), "sampled")
        return
    concepts = Concept.objects.in_bulk([i["code"] for i in items])
    taken = _taken(request, document)
    added = changed = removed = 0
    refused = []
    for index, item in enumerate(items):
        concept = concepts.get(item["code"])
        existing = taken.get(item["code"])
        if post.get(f"take-{index}") != "on":
            if existing is not None:
                existing.delete()  # its observation goes with it (database cascade)
                removed += 1
            continue
        value = _decimal(post.get(f"value-{index}"))
        unit = post.get(f"unit-{index}")
        if (
            concept is None
            or value is None
            or unit not in [concept.unit, *concept.alt_units]
            or not concept.plausible(concept.to_canonical(value, unit))
        ):
            refused.append(str(concept.name if concept else item.get("name", "")))
            continue
        low, high = _decimal(post.get(f"low-{index}")), _decimal(post.get(f"high-{index}"))
        payload = _lab_payload(
            concept,
            {
                "value": value,
                "unit": unit,
                "sampled_on": sampled,
                "sampled_time": None,
                "reference_low": low,
                "reference_high": high,
                "lab": document.contact.name if document.contact else "",
            },
        )
        payload["document"] = str(document.uid)
        for e_index, earlier in enumerate(_earlier(request, document, concept, unit, item.get("previous"))):
            wanted = post.get(f"prev-{index}-{e_index}") == "on"
            if wanted and earlier["state"] == "new":
                old = _lab_payload(
                    concept,
                    {
                        "value": earlier["value"],
                        "unit": unit,
                        "sampled_on": earlier["day"],
                        "sampled_time": None,
                        "reference_low": low,
                        "reference_high": high,
                        "lab": " · ".join(
                            x
                            for x in (
                                payload["lab"],
                                str(
                                    _("old comparison value from a report of %(day)s")
                                    % {"day": sampled.strftime("%d.%m.%Y")}
                                ),
                            )
                            if x
                        ),
                    },
                )
                old.update(document=str(document.uid), previous=True)
                _save_lab(request, old)
                added += 1
            elif not wanted and earlier["state"] == "taken":
                earlier["record"].delete()
                removed += 1
        if existing is not None:
            same = {
                k: existing.payload.get(k) for k in ("value", "unit", "sampled_at", "reference_low", "reference_high")
            }
            if same == {k: payload[k] for k in same}:
                continue
            _save_lab(request, payload, replaces=existing)
            changed += 1
        else:
            _save_lab(request, payload)
            added += 1
    document.extraction = {
        **document.extraction,
        "status": "taken",
        "taken": len(_taken(request, document)),
        "sampled_on": sampled.isoformat(),
    }
    document.save(update_fields=["extraction"])
    parts = []
    if added:
        parts.append(_("%(n)s taken over") % {"n": added})
    if changed:
        parts.append(_("%(n)s changed") % {"n": changed})
    if removed:
        parts.append(_("%(n)s removed") % {"n": removed})
    if parts:
        messages.success(request, _("Laboratory values: %(what)s.") % {"what": ", ".join(parts)})
    if refused:
        messages.error(
            request, _("Not taken over, please check value and unit: %(names)s.") % {"names": ", ".join(refused)}
        )
    if not parts and not refused:
        messages.info(request, _("Nothing changed."))


def serve(document, *, download: bool) -> HttpResponse:
    """The file, decrypted. Pictures may be shown on the page; PDFs are
    always downloaded and opened by the device's own viewer, never inside
    kindly (a PDF can carry scripts)."""
    data, _note = store.opened(document)
    download = download or document.mime == "application/pdf"
    response = HttpResponse(data, content_type=document.mime)
    extension = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}[document.mime]
    response["Content-Disposition"] = f'{"attachment" if download else "inline"}; filename="document.{extension}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox; frame-ancestors 'none'"
    return response


@login_required
def file(request, uid):
    document = get_object_or_404(Document, uid=uid, subject_id=request.user.subject_id)
    return serve(document, download=request.GET.get("download") == "1")

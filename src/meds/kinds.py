"""How medication appears in reminders and in the health folder (ADR-0049)."""

from __future__ import annotations

from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from .models import SKIPPED, TAKEN, Medication, MedicationEvent


def _med(reminder):
    import uuid

    try:
        return Medication.objects.filter(subject_id=reminder.subject_id, uid=uuid.UUID(reminder.ref)).first()
    except ValueError:
        return None


def title(reminder) -> str:
    from .service import label, text

    med = _med(reminder)
    if med is None:
        return _("Medication")
    dose = text(med)["dose"]
    return _("Take %(medication)s") % {"medication": label(med) + (f" ({dose})" if dose else "")}


def done(reminder, day, time) -> bool:
    med = _med(reminder)
    return (
        med is not None
        and MedicationEvent.objects.filter(medication=med, day=day, slot=time, kind__in=(TAKEN, SKIPPED)).exists()
    )


def on_done(reminder, day, time) -> None:
    from .service import record

    med = _med(reminder)
    if med is not None:
        record(med, TAKEN, day, time)


def tile(subject_id):
    from .service import current

    found = current(subject_id)
    n = sum(1 for m in found if m.kind != "supplement")
    k = len(found) - n
    counts = [
        ngettext("%(n)s current medication", "%(n)s current medications", n) % {"n": n} if n else "",
        ngettext("%(n)s supplement", "%(n)s supplements", k) % {"n": k} if k else "",
    ]
    return {
        "title": _("Medications"),
        "url": reverse("meds:index"),
        "text": _("Your medications and supplements, intake and side effects; reminders at the times of intake."),
        "count": ", ".join(c for c in counts if c),
    }

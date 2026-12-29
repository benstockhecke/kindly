"""Medications started or stopped as known events for the analyses' before/after comparison (ADR-0165).

The worker reads only plain fields (start, end, uid); the name is sealed and read by the web process for the page.
Medications taken when needed have no start of a regular intake and are left out."""

from __future__ import annotations


class MedicationEvents:
    def events(self, subject_id) -> list:
        from .models import Medication

        found = []
        for uid, start, end in Medication.objects.filter(subject_id=subject_id, as_needed=False).values_list(
            "uid", "start", "end"
        ):
            if start:
                found.append((start, "med_start", str(uid)))
            if end:
                found.append((end, "med_end", str(uid)))
        return found

    def label(self, subject_id, kind: str, key: str) -> str:
        from django.utils.translation import gettext as _

        from .models import Medication
        from .service import label

        med = Medication.objects.filter(subject_id=subject_id, uid=key).first()
        name = label(med) if med else _("a medication")
        return (_("Start of %(name)s") if kind == "med_start" else _("End of %(name)s")) % {"name": name}


def register() -> None:
    from analysis.events import event_sources

    event_sources.add("meds", MedicationEvents())

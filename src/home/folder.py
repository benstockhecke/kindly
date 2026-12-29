"""
The health folder (ADR-0047): one place for what one keeps rather than
measures. Documents, the address book, the crisis plan and, as they come,
medications, the emergency card and the report for an appointment. Each
tile says in one line what it is for and how much is in it.
"""

from __future__ import annotations

from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from core.contributions import folder_tiles


def _documents(subject_id):
    from documents.models import Document

    n = Document.objects.filter(subject_id=subject_id).count()
    return {
        "title": _("Documents"),
        "url": reverse("documents:index"),
        "text": _("Findings, letters, laboratory reports."),
        "count": ngettext("%(n)s document", "%(n)s documents", n) % {"n": n} if n else "",
    }


def _contacts(subject_id):
    from contacts.models import Contact

    n = Contact.objects.filter(subject_id=subject_id).count()
    return {
        "title": _("Address book"),
        "url": reverse("contacts:index"),
        "text": _("Your doctors, therapists and people you trust."),
        "count": ngettext("%(n)s contact", "%(n)s contacts", n) % {"n": n} if n else "",
    }


def _crisis(subject_id):
    return {
        "title": _("My crisis plan"),
        "url": reverse("mind:crisis"),
        "text": _("What helps you in a crisis and whom you can call."),
        "count": "",
    }


def register() -> None:
    """The folder's own tiles; other apps add theirs (core.contributions.folder_tiles)."""
    folder_tiles.add("documents", _documents, order=10)
    folder_tiles.add("contacts", _contacts, order=30)
    folder_tiles.add("crisis", _crisis, order=40)


def tiles(subject_id) -> list[dict]:
    return [t for t in (f(subject_id) for f in folder_tiles) if t]

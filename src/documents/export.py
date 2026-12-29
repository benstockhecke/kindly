"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

import base64

from core.contributions import export


def documents(user):
    """Documents with their files (base64) and notes, decrypted (ADR-0044)."""
    from . import store
    from .models import Document

    for document in Document.objects.filter(subject_id=user.subject_id).order_by("created_at").iterator(chunk_size=10):
        unreadable = False
        try:
            data, note = store.opened(document)
        except Exception as error:  # noqa: BLE001 - marked, never an empty file (DB-04)
            import logging

            logging.getLogger("kindly.export").warning(
                "export: a document could not be read (%s)", type(error).__name__
            )
            data, note, unreadable = b"", "", True
        yield {
            **({"unreadable": True} if unreadable else {}),
            "title": document.title,
            "category": document.category,
            "issued_on": document.issued_on,
            "media_type": document.mime,
            "note": note,
            "uploaded_at": document.created_at,
            "file": base64.b64encode(data).decode(),
        }


def register() -> None:
    export.add("documents", documents, order=100)

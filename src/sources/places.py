"""
The place of a weather source, changed on its own (request, 2026-12-21: "für kachelmannwetter benötige ich als Nutzer
ebenfalls eine Möglichkeit den Ort … anzugeben").

The place was entered with the key, in the credential, which only the worker can read (ADR-0006): to change it, the
key had to be typed again, and the page could not show it. A place changed on its own lives encrypted in the
connection's settings (``options["place"]``, key of the notes, ADR-0041): the web shows it and stores it, the worker
lays it over the credential's place. A key stored anew with a place replaces it.
"""

from __future__ import annotations

KEY = "place"
LONGEST = 300


def _ref(conn) -> str:
    return f"source-place:{conn.pk}"


def asked(adapter) -> bool:
    """Whether the source is told a place (the weather, Kachelmannwetter)."""
    return "place" in (getattr(adapter, "credential_fields", None) or {})


def current(conn) -> str:
    """The place changed on the page; "" when it is the one entered with the key (unknown to the web)."""
    from core import notes

    box = (conn.options or {}).get(KEY) if conn is not None else None
    if not notes.is_box(box):
        return ""
    try:
        return str(notes.decrypt(box, subject_id=conn.subject_id, ref=_ref(conn)).get("place") or "")
    except Exception:  # noqa: BLE001 - an unreadable place counts as none: the credential's place holds
        return ""


def store(conn, place: str) -> None:
    """The new place; the source is checked again with it (being verified)."""
    from core import notes

    from .models import SourceConnection

    box = notes.encrypt({"place": place.strip()[:LONGEST]}, subject_id=conn.subject_id, ref=_ref(conn))
    conn.options = {**(conn.options or {}), KEY: box}
    conn.status, conn.status_detail = SourceConnection.Status.PENDING, ""
    conn.save(update_fields=["options", "status", "status_detail", "updated_at"])


def forget(conn) -> None:
    """A key stored anew brought its own place: that one counts."""
    if KEY in (conn.options or {}):
        conn.options = {k: v for k, v in conn.options.items() if k != KEY}
        conn.save(update_fields=["options", "updated_at"])


def overlay(conn, credentials: dict) -> dict:
    """The credential as the adapter gets it: with the place changed on the page, if there is one."""
    place = current(conn)
    return {**credentials, "place": place} if place else credentials

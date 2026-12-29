"""
kindly's calendar in the person's Google or Outlook calendar (ADR-0140), when they connected one for writing.

What goes there: the entries the person made or accepted (planned, done, did not happen), each as an event in
the calendar "kindly" there; a weekly one as a weekly series. Suggestions wait until accepted; declined ones
are not written, nor the plan's tasks and trainings (careplan) or the appointments read from the calendars.
Only the title goes there, never the note.

How: any change of an entry marks the person's writing connections as due (``mark``); the worker then compares
what is there with what should be (``push``) and creates, changes or deletes events. What it wrote is kept
per connection (``options["events"]``: entry -> event id and a keyed hash of what was sent), so an unchanged
entry costs nothing. Entries from before yesterday are left as they are, so the past stays as it was. An event
the person deleted there is not written again until the entry changes.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from core.routers import DATABASE
from sources.calendar_write import WRITERS, mark, writers  # noqa: F401 - mark: used by the app (apps.py)

logger = logging.getLogger("kindly.worker")
SHOWN = ("planned", "done", "skipped")  # written there; suggested and declined are not
MAX_PER_RUN = 200
PAST_DAYS = 1
WAY_SUFFIXES = (":there", ":back")
MAX_LOOKUPS = 50  # iCal UIDs asked for per run, of events written before kindly kept them


def titled(title: str, prefix: str) -> str:
    """The title with the person's prefix before it (request, 2026-12-17, not twice."""
    prefix = (prefix or "").strip()
    if not prefix or title.startswith(prefix):
        return title
    return f"{prefix} {title}"


def due():
    """(connection, subject) of the writing connections with something to do: marked, or never written."""
    found = writers().filter(models.Q(options__due=True) | ~models.Q(options__has_key="written_at"))
    return found.values_list("pk", "subject_id")


def _hash(conn, body: dict) -> str:
    import json

    from sources.crypto import account_hmac

    return account_hmac("calendar_write", f"{conn.pk}|{json.dumps(body, sort_keys=True, default=str)}")[:24]


def wanted(subject_id) -> tuple[dict, set]:
    """uid -> event of the entries that belong there, and the uids of all entries that still exist and are
    shown (to tell "deleted in kindly" from "in the past")."""
    from . import entry as E
    from . import slots
    from .models import PlanEntry

    first = timezone.localdate() - timedelta(days=PAST_DAYS)
    entries = PlanEntry.objects.filter(subject_id=subject_id, status__in=SHOWN)
    existing = {str(u) for u in entries.values_list("uid", flat=True)}
    # the ways there and back of the assistant's entries are events of their own (request, 2026-12-16
    existing |= {f"{u}{suffix}" for u in existing for suffix in WAY_SUFFIXES}
    events = {}
    footer = _("From your calendar in %(brand)s. Please change it there; changes made here are overwritten.") % {
        "brand": settings.KINDLY_BRAND_NAME
    }
    for e in entries.filter(models.Q(weekly=True) | models.Q(day__gte=first)).order_by("day")[:MAX_PER_RUN]:
        found = E.text(e)
        # the assistant's trainings carry their details, e.g. the exercises (ADR-0191); the private note never goes
        details = str(found.get("details") or "").strip() if e.origin == "assistant" else ""
        events[str(e.uid)] = {
            "title": found.get("title", "–") or "–",
            "day": e.day,
            "start": e.start,
            "end": e.end if e.start else None,
            "weekly": e.weekly,
            "description": f"{details}\n\n{footer}" if details else footer,
            **({"free": True} if e.origin == "assistant" and found.get("free") else {}),
        }
        there, back = slots.ways_of(found) if e.origin == "assistant" else (0, 0)
        if e.start and e.end and not e.weekly:
            title = found.get("title", "–") or "–"
            start, end = datetime.combine(e.day, e.start), datetime.combine(e.day, e.end)
            for suffix, minutes, label, begin, finish in (
                (":there", there, _("Way there: %(title)s"), start - timedelta(minutes=there), start),
                (":back", back, _("Way back: %(title)s"), end, end + timedelta(minutes=back)),
            ):
                if minutes and begin.date() == e.day and finish.date() == e.day:
                    events[f"{e.uid}{suffix}"] = {
                        "title": label % {"title": title},
                        "day": e.day,
                        "start": begin.time(),
                        "end": finish.time(),
                        "weekly": False,
                        "description": footer,
                    }
    return events, existing


def push(connection_id: int, subject_id) -> bool:
    """Bring the calendar there in line with kindly's. Returns False if there was nothing to do."""
    from core.rls import session_subject
    from sources import registry, sync
    from sources.adapters import AuthError, RateLimited, SourceError, TransientError
    from sources.calendar_write import Gone
    from sources.models import SourceConnection

    with session_subject(subject_id), transaction.atomic(using=DATABASE):
        conn = (
            SourceConnection.objects.select_for_update(skip_locked=True)
            .filter(pk=connection_id, source__in=WRITERS, status=SourceConnection.Status.ACTIVE)
            .first()
        )
        if conn is None:
            return False
        adapter = registry.get(conn.source)
        options = dict(conn.options or {})
        written: dict = dict(options.get("events") or {})
        errors, again = 0, False
        try:
            credentials = sync.load_credentials(conn)
            renewed = adapter.fresh(credentials)
            if renewed is not None:
                credentials = renewed
                sync.store_credentials(conn, credentials)
            # what the person removed from their calendar in kindly (planner.external.remove, ADR-0182): deleted
            # there, and remembered until the next fetches no longer bring it
            for event_id in list(options.get("remove") or []):
                try:
                    adapter.delete_event(credentials, options.get("calendar") or "", event_id)
                except Gone:
                    pass
                except SourceError as exc:
                    if isinstance(exc, (AuthError, RateLimited, TransientError)):
                        raise
                    errors += 1  # refused (a calendar without the right): it shows again with the next fetch
                    options["remove"] = [i for i in options["remove"] if i != event_id]
                    continue
                options["remove"] = [i for i in options["remove"] if i != event_id]
                options["removed"] = ([event_id] + list(options.get("removed") or []))[:200]
            from sources import write_settings

            how = write_settings.values(conn, adapter) if write_settings.fields(adapter) else {}
            if hasattr(adapter, "calendars"):  # Outlook (ADR-0170): the person's calendars to choose from
                own_id = options.get("own_calendar") or options.get("calendar")
                listed = [
                    c
                    for c in adapter.calendars(credentials, writable=False)
                    if c["id"] != own_id and c.get("name") != settings.KINDLY_BRAND_NAME
                ][:50]
                options["calendars"] = [[c["id"], str(c.get("name") or "")[:80]] for c in listed if c.get("canEdit")]
                # and all of them, shared ones too, for reading (request, 2026-12-13: which ones are shown)
                options["readable"] = [[c["id"], str(c.get("name") or "")[:80]] for c in listed]
            chosen = how.get("calendar") or ""
            if chosen and chosen not in {c[0] for c in options.get("calendars") or []}:
                chosen = ""  # gone there: back to kindly's own
            own = options.get("own_calendar") or (options.get("calendar") if not options.get("chosen") else None)
            if not chosen and not own:
                own = adapter.create_calendar(credentials)
            if own:
                options["own_calendar"] = own
            calendar = chosen or own
            if options.get("calendar") and options["calendar"] != calendar:
                # another calendar chosen: what kindly wrote leaves the old one, everything is written anew;
                # the old ids stay known, so an event read back before it is gone there is not an appointment
                options["former"] = (
                    [i for b in written.values() for i in (b.get("id"), b.get("ical")) if i]
                    + list(options.get("former") or [])
                )[:500]
                for before in written.values():
                    if before.get("id") and not before.get("gone"):
                        try:
                            adapter.delete_event(credentials, options["calendar"], before["id"])
                        except Gone:
                            pass
                written = {}
            options["calendar"], options["chosen"] = calendar, bool(chosen)
            events, existing = wanted(subject_id)
            plain = {uid: {**event, "how": how} for uid, event in events.items()}
            events = {
                uid: {**event, "title": titled(event["title"], how.get("prefix") or "")} for uid, event in plain.items()
            }
            for uid, before in list(written.items()):
                if uid in existing:
                    continue
                try:  # deleted or declined in kindly
                    if before.get("id") and not before.get("gone"):
                        adapter.delete_event(credentials, calendar, before["id"])
                except Gone:
                    pass
                written.pop(uid)
            for uid, event in events.items():
                body = adapter.event_body(event)
                digest, before = _hash(conn, body), written.get(uid) or {}
                if before.get("hash") == digest:
                    continue  # unchanged (or deleted there and unchanged since)
                unprefixed = _hash(conn, adapter.event_body(plain[uid]))
                if before.get("gone") and unprefixed in (before.get("plain"), before.get("hash")):
                    continue  # deleted there; only the prefix changed: it stays deleted
                try:
                    if before.get("id") and not before.get("gone"):
                        try:
                            adapter.update_event(credentials, calendar, before["id"], event)
                            written[uid] = {**before, "id": before["id"], "hash": digest}
                            written[uid].pop("gone", None)
                        except Gone:  # deleted there by the person: not written again until it changes
                            written[uid] = {**before, "hash": digest, "plain": unprefixed, "gone": True}
                    else:
                        try:
                            made = adapter.create_event(credentials, calendar, event)
                            written[uid] = {"id": str(made), "ical": getattr(made, "ical", ""), "hash": digest}
                        except Gone:  # the calendar itself was deleted there: kindly's own anew, all again
                            calendar = options["calendar"] = options["own_calendar"] = adapter.create_calendar(
                                credentials
                            )
                            options["chosen"] = False
                            made = adapter.create_event(credentials, calendar, event)
                            written = {uid: {"id": str(made), "ical": getattr(made, "ical", ""), "hash": digest}}
                            again = True
                except SourceError as exc:
                    if isinstance(exc, (AuthError, RateLimited, TransientError)):
                        raise
                    errors += 1  # this one entry was refused; the others go on
            # events written before kindly kept their iCal UID: asked for, a few per run (planner.external)
            unknown = [b for b in written.values() if b.get("id") and not b.get("gone") and "ical" not in b]
            again = again or len(unknown) > MAX_LOOKUPS  # the rest at the next run
            for before in unknown[:MAX_LOOKUPS]:
                try:
                    before["ical"] = adapter.ical_uid(credentials, calendar, before["id"])
                except Gone:
                    before["ical"] = ""
                except SourceError as exc:
                    if isinstance(exc, (AuthError, RateLimited, TransientError)):
                        raise
                    before["ical"] = ""
            options.update(
                {
                    "events": written,
                    "due": again,
                    "written_at": timezone.now().isoformat(),
                    "errors": errors,
                }
            )
            conn.options = options
            conn.save(update_fields=["options", "updated_at"])
            if adapter.data_types:  # reading switched on (ADR-0170): its fetching is planned like any other
                sync._ensure_sync_states(conn, adapter, timezone.now())
        except AuthError as exc:
            conn.options = {**options, "events": written, "due": False}
            conn.save(update_fields=["options", "updated_at"])
            sync.set_status(conn, SourceConnection.Status.NEEDS_ATTENTION, sync.safe_message(exc))
        except (RateLimited, TransientError):
            # what was written so far is kept; due stays set: the next pass goes on
            conn.options = {**options, "events": written}
            conn.save(update_fields=["options", "updated_at"])
            logger.info("calendar write source=%s: later", conn.source)
            return True
    logger.info("calendar write source=%s errors=%s", conn.source, errors)
    return True

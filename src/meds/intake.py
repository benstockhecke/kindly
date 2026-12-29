"""
Intake in the common model (DA-13, ADR-0117, decision E4): every answer
(taken, skipped) and every side effect is also stored as a raw record of
kindly's own entries (data type ``med_intake``); a mapper turns it into
values the analysis, sharing by value and the recomputation know:

* ``kindly:med.taken``: 1 taken, 0 skipped, per planned intake (per day the
  mean: the share of the day's planned intakes taken);
* ``kindly:med.effect_strength``: the strength of a side effect (0-3).

The medication itself stays a state of its own (meds_medication, with its
encrypted name); the record names it only by its uid, never by name. The
event table stays the place the pages read (it is held twice on purpose).
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE

DATA_TYPE = "med_intake"


def key_of(med, day, slot: str = "", event_pk=None) -> str:
    return f"{med.uid}|{day.isoformat()}|{slot}" if slot else f"{med.uid}|{day.isoformat()}|effect-{event_pk}"


def write(med, kind: str, day, slot: str = "", strength=None, event_pk=None, assumed=False) -> None:
    """Store (or replace) the raw record of one answer and translate it."""
    from health.manual import ACCOUNT, SOURCE
    from health.mapping import map_pending
    from sources.models import RawRecord
    from sources.sync import payload_hash

    payload = {"medication": str(med.uid), "day": day.isoformat(), "slot": slot, "kind": kind}
    if strength is not None:
        payload["strength"] = strength
    if assumed:
        payload["assumed"] = True  # entered by kindly ("taken unless I say otherwise"), not by the person
    key = key_of(med, day, slot, event_pk)
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        # the web process never rewrites raw data (ADR-0015): the earlier answer goes, the new one comes
        RawRecord.objects.filter(subject_id=med.subject_id, source=SOURCE, data_type=DATA_TYPE, source_key=key).delete()
        record = RawRecord.objects.create(
            subject_id=med.subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=DATA_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            first_seen_at=now,
            last_seen_at=now,
            occurred_at=now,
            occurred_tz=timezone.get_current_timezone_name(),
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def drop(med, day, slot: str) -> None:
    """One answer taken back (request, 2026-12-14: its raw record goes, and with it its value."""
    from health.manual import SOURCE
    from sources.models import RawRecord

    RawRecord.objects.filter(
        subject_id=med.subject_id, source=SOURCE, data_type=DATA_TYPE, source_key=key_of(med, day, slot)
    ).delete()


def forget(med) -> None:
    """A deleted medication takes its intake records along (and with them its values)."""
    from health.manual import SOURCE
    from sources.models import RawRecord

    RawRecord.objects.filter(
        subject_id=med.subject_id, source=SOURCE, data_type=DATA_TYPE, source_key__startswith=f"{med.uid}|"
    ).delete()

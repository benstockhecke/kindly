"""
Habits from Habitify (ADR-0092), read from the raw records: which habit was
kept, skipped or missed on which day, the current streak and how often it was
kept over the last weeks (skipped days do not count).
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils.translation import ngettext

STATES = ("completed", "skipped", "failed", "inprogress")


def overview(subject_id, last: date, days: int = 14, rate_days: int = 30) -> dict:
    from sources.models import RawRecord

    habits = {
        p["id"]: p
        for p in RawRecord.objects.filter(
            subject_id=subject_id,
            source="habitify",
            data_type="habits",
            deleted_at__isnull=True,
        ).values_list("payload", flat=True)
        if isinstance(p, dict) and p.get("id") and not p.get("archived")
    }
    first = last - timedelta(days=max(days, rate_days) - 1)
    journal: dict = {}
    for p in RawRecord.objects.filter(
        subject_id=subject_id,
        source="habitify",
        data_type="journal",
        deleted_at__isnull=True,
        occurred_at__date__gte=first - timedelta(days=1),
    ).values_list("payload", flat=True):
        if isinstance(p, dict) and p.get("habit") in habits and p.get("status") in STATES:
            try:
                journal[(p["habit"], date.fromisoformat(p["date"]))] = p
            except (KeyError, ValueError):
                continue
    shown = [last - timedelta(days=i) for i in reversed(range(days))]
    rows = []
    for hid, h in sorted(habits.items(), key=lambda kv: kv[1].get("name", "").lower()):
        rate_span = [last - timedelta(days=i) for i in range(rate_days)]
        counted = [
            journal[(hid, d)]["status"]
            for d in rate_span
            if (hid, d) in journal
            and journal[(hid, d)]["status"] != "skipped"
            and not (d == last and journal[(hid, d)]["status"] == "inprogress")
        ]
        latest = next((journal[(hid, d)] for d in sorted({d for (x, d) in journal if x == hid}, reverse=True)), None)
        # No streak and no percentage (ADR-0110, decision 5.4 of the design review): only how many of the
        # last 30 days it was kept, and only here on the habits page.
        streak, rate = (
            (latest or {}).get("streak"),
            (round(100 * counted.count("completed") / len(counted)) if counted else None),
        )
        meta = []
        if counted:
            kept = counted.count("completed")
            meta.append(
                ngettext("kept on %(n)d of %(of)d days", "kept on %(n)d of %(of)d days", kept)
                % {"n": kept, "of": rate_days}
            )
        meta += [str(a) for a in h.get("areas") or []]
        rows.append(
            {
                "id": hid,
                "meta": meta,
                "name": h.get("name") or "–",
                "bad": h.get("type") == "bad",
                "areas": h.get("areas") or [],
                "goal": h.get("goal"),
                "unit_name": h.get("unit_name") or "",
                "days": [{"day": d, "status": (journal.get((hid, d)) or {}).get("status", "")} for d in shown],
                "streak": streak,
                "rate": rate,
            }
        )
    return {"habits": rows, "days": shown}

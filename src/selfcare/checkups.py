"""
Check-ups (ADR-0068): what the statutory health insurance pays for at the
person's age, when each was last done and when it is due again.

Facts only, the same for everybody of an age: no risk estimate, no advice
beyond "this is offered" (the medical-device question stays apart). Stand:
the guidelines of the G-BA as of 2025 (bowel: women and men from 50 since
April 2025; mammography 50 to 75 since July 2024); the doctor decides in the
single case.

kindly stores no sex (ADR-0040): the check-ups for women show when women's
health is on, those for men when men's health is on; otherwise both, under
their own heading. "Done on" is a raw record of the data type
"checkup_done": {"key", "day"}.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from health.manual import ACCOUNT, SOURCE
from sources.models import RawRecord
from sources.sync import payload_hash

DONE = "checkup_done"


@dataclass(frozen=True)
class Checkup:
    key: str
    title: object
    text: object
    who: str  # "all", "women", "men"
    start: int  # age from
    end: int | None = None  # age up to
    months: int | None = None  # interval; None: once
    kind: str = "check"  # "check" or "vaccine"


CHECKUPS = (
    Checkup(
        "checkup",
        _("Check-up at the family doctor"),
        _("Blood pressure, blood sugar and cholesterol, urine, a talk about your risks; once also hepatitis B and C."),
        "all",
        35,
        months=36,
    ),
    Checkup(
        "skin",
        _("Skin cancer screening"),
        _("The whole skin, at the family doctor or the dermatologist."),
        "all",
        35,
        months=24,
    ),
    Checkup(
        "dentist", _("Dental check"), _("Twice a year; once a year keeps the bonus booklet up."), "all", 18, months=6
    ),
    Checkup(
        "bowel_scope",
        _("Colonoscopy (bowel cancer)"),
        _("Twice, at least ten years apart; instead of it a stool test every two years."),
        "all",
        50,
        months=120,
    ),
    Checkup(
        "bowel_test",
        _("Stool test for blood (bowel cancer)"),
        _("Every two years, if you do not have a colonoscopy."),
        "all",
        50,
        months=24,
    ),
    Checkup(
        "cervix",
        _("Cervical cancer screening"),
        _("From 35 every three years a smear with an HPV test, at the gynaecologist."),
        "women",
        35,
        months=36,
    ),
    Checkup(
        "breast_exam", _("Breast examination"), _("Once a year at the gynaecologist, from 30."), "women", 30, months=12
    ),
    Checkup(
        "mammography",
        _("Mammography screening"),
        _("Every two years from 50 to 75; you get an invitation."),
        "women",
        50,
        75,
        months=24,
    ),
    Checkup(
        "prostate",
        _("Prostate and genital examination"),
        _("Once a year from 45, at the urologist or family doctor."),
        "men",
        45,
        months=12,
    ),
    Checkup("aorta", _("Ultrasound of the abdominal aorta"), _("Once, for men from 65."), "men", 65),
    Checkup(
        "tetanus",
        _("Tetanus and diphtheria vaccination"),
        _("Every ten years; once as an adult with whooping cough."),
        "all",
        18,
        months=120,
        kind="vaccine",
    ),
    Checkup("flu", _("Flu vaccination"), _("Every autumn from 60."), "all", 60, months=12, kind="vaccine"),
    Checkup(
        "shingles",
        _("Shingles vaccination"),
        _("Two doses from 60, from 50 with some illnesses."),
        "all",
        60,
        kind="vaccine",
    ),
    Checkup("pneumococcus", _("Pneumococcal vaccination"), _("Once from 60."), "all", 60, kind="vaccine"),
)
BY_KEY = {c.key: c for c in CHECKUPS}
SOON_DAYS = 60


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    from calendar import monthrange

    return date(year, month, min(day.day, monthrange(year, month)[1]))


def last_done(subject_id) -> dict:
    found: dict = {}
    for r in RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DONE, deleted_at__isnull=True):
        try:
            day = date.fromisoformat(r.payload.get("day") or "")
        except ValueError:
            continue
        key = r.payload.get("key")
        if key in BY_KEY and (key not in found or day > found[key]):
            found[key] = day
    return found


def save_done(subject_id, key: str, day: date) -> None:
    now = timezone.now()
    payload = {"key": key, "day": day.isoformat()}
    RawRecord.objects.create(
        subject_id=subject_id,
        source=SOURCE,
        external_account_id=ACCOUNT,
        data_type=DONE,
        source_key=f"checkup-{uuid.uuid4()}",
        payload=payload,
        payload_sha256=payload_hash(payload),
        occurred_at=now,
        occurred_tz=timezone.get_current_timezone_name(),
        first_seen_at=now,
        last_seen_at=now,
    )


def overview(subject_id, birth_year: int | None, today: date, women: bool, men: bool) -> dict:
    """The check-ups for the person's age, each with its state: "due",
    "soon", "ok" (with the next date) or "once_done"; sorted due first."""
    age = today.year - birth_year if birth_year else None
    done = last_done(subject_id)
    show_women, show_men = women or not men, men or not women
    rows = []
    for c in CHECKUPS:
        if (c.who == "women" and not show_women) or (c.who == "men" and not show_men):
            continue
        if age is not None and (age < c.start or (c.end and age > c.end)):
            continue
        last = done.get(c.key)
        following = _add_months(last, c.months) if last and c.months else None
        if last and not c.months:
            state = "once_done"
        elif following is None:
            state = "due"
        elif following <= today:
            state = "due"
        elif (following - today).days <= SOON_DAYS:
            state = "soon"
        else:
            state = "ok"
        rows.append({"c": c, "last": last, "next": following, "state": state})
    order = {"due": 0, "soon": 1, "ok": 2, "once_done": 3}
    rows.sort(key=lambda r: (r["c"].kind != "check", order[r["state"]]))
    return {
        "age": age,
        "checks": [r for r in rows if r["c"].kind == "check"],
        "vaccines": [r for r in rows if r["c"].kind == "vaccine"],
        "both": show_women and show_men,
        "due": sum(1 for r in rows if r["state"] == "due"),
    }

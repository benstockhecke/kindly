"""
The start page of a professional or relative account (ADR-0035, ADR-0157): everyone who shares with me at a glance,
by what my role looks at. Each person's data is read in its own viewing context, so Row-Level Security still
decides per share what is visible, and only what the share's items allow is used.

The widgets only sum up what the person entered or measured: none ranks people by their values (E7, the medical
device boundary, ADR-0106); that stays behind the medical part "pro_alerts".

Per person only the values the role's columns and widgets need are read (AP8, FUI-09): the normal range needs its
60 days, everything else 40; the result is kept per share in the process for ten minutes, keyed by the person's
latest record (not in the cache table: it lies in the accounts database, ADR-0008).
"""

from __future__ import annotations

import time
from datetime import timedelta

from django.db.models import Count, Max
from django.utils import timezone
from django.utils.translation import get_language

from . import kinds, present, roles
from .context import viewing
from .models import Share
from .profiles import profile_key
from .views import _people, describe

OVERVIEW_COLUMNS = 5
OVERVIEW_ROWS = 20
SOON = timedelta(days=14)
QUIET_DAYS = 7  # as the person view: older values are "last state", not the present
NORMAL_DAYS, SHORT_DAYS = 90, 40
CACHE_SECONDS, CACHE_SIZE = 600, 2000
UPDATES_SHOWN = 8
_cache: dict = {}

MOOD, ENERGY, TENSION, TENSION_MAX = roles.MOOD, roles.ENERGY, roles.TENSION, "kindly:mind.tension_max"
DIARY = (MOOD, ENERGY, TENSION, TENSION_MAX, roles.DONE, roles.PLANNED)
USE = (roles.USED, roles.DRINKS, roles.URGE)
TRAIN = (kinds.TRAINING, kinds.LOAD)
# what each widget reads besides the role's columns
WIDGET_CODES = {
    "use_week": USE,
    "bp_week": (roles.SYS, roles.DIA),
    "training_week": TRAIN,
    "care_today": (roles.SYS, roles.DIA, roles.DRINK),
}


def _codes(role, share, widget_kinds) -> set:
    codes = {c for col in role.columns for c in kinds.needed(col)} | set(role.focus)
    codes |= {e.get("code") for e in (share.focus or []) if isinstance(e, dict) and e.get("code")}
    if role.with_lab and role.with_lab is not True:
        codes |= set(role.with_lab)
    for kind in widget_kinds:
        codes |= set(WIDGET_CODES.get(kind, ()))
    return {c for c in codes if c}


def _read(subject_id, codes, normal_codes) -> tuple[dict, dict]:
    """Only these values: the normal range's over 90 days, the others over 40."""
    from django.db.models import Q

    from health.models import Observation, catalogue
    from health.series import per_day

    concepts = catalogue()
    today = timezone.localdate()
    rows = Observation.objects.filter(subject_id=subject_id).filter(
        Q(concept_id__in=sorted(codes & normal_codes), day__gte=today - timedelta(days=NORMAL_DAYS))
        | Q(concept_id__in=sorted(codes - normal_codes), day__gte=today - timedelta(days=SHORT_DAYS))
    )
    rows = rows.values("concept_id", "day", "value", "source", "provenance")
    data = {
        code: {d: v for d, (v, _s) in days.items()}
        for code, days in per_day(rows).items()
        if code in concepts and concepts[code].kind == "quantity"
    }
    return data, concepts


def _stamp(share) -> tuple:
    """What a cached entry depends on: the share's choices and the person's visible values (their latest day, the
    newest row and how many: a new, changed or deleted value changes it). One query, which also gives the latest
    day with data."""
    from health.models import Observation

    mark = Observation.objects.filter(subject_id=share.subject_id).aggregate(
        last=Max("day"), top=Max("id"), n=Count("id")
    )
    return (
        share.pk,
        timezone.localdate(),
        mark["last"],
        mark["top"],
        mark["n"],
        tuple(share.domains),
        tuple(share.limited_domains or ()),
        tuple(share.only_values or ()),
        tuple(share.items or ()),
        repr(share.focus),
        tuple(share.paused_domains or ()),
    ), mark["last"]


def _cached(key):
    found = _cache.get(key)
    if found and time.monotonic() - found[0] < CACHE_SECONDS:
        return found[1]
    return None


def _keep(key, value) -> None:
    if len(_cache) >= CACHE_SIZE:
        for old in sorted(_cache, key=lambda k: _cache[k][0])[: CACHE_SIZE // 4]:
            _cache.pop(old, None)
    _cache[key] = (time.monotonic(), value)


def people(user, widget_kinds=(), looks: dict | None = None) -> list[dict]:
    """One entry per active share to ``user``: who, the role's focus and column values, notes outside the normal
    range, the latest day with data, and what the widgets on the page need."""
    from analysis.recipes import NORMAL_VALUES

    now = timezone.now()
    shares = [s for s in Share.objects.filter(grantee_id=user.subject_id).order_by("-created_at") if s.is_active(now)]
    who = _people([s.subject_id for s in shares])
    role = roles.of(user)
    normal_codes = {f.removeprefix("obs:") for f, _log, _worse in NORMAL_VALUES}
    widget_kinds = set(widget_kinds)
    result = []
    for share in shares:
        entry = {
            "share": share,
            "person": describe(who.get(share.subject_id)),
            "focus": None,
            "cells": {},
            "notes": [],
            "last": None,
            "quiet": None,
        }
        if set(share.items) & {"values", "history", "normal", "table"}:
            with viewing(share.subject_id):
                # today's plan of intakes changes without a new record: not kept (the page with it has few people)
                keep = "care_today" not in widget_kinds
                stamp, last = _stamp(share)
                key = (stamp, role.key, tuple(sorted(widget_kinds)), get_language())
                found = _cached(key) if keep else None
                if found is None:
                    found = _person(share, user, role, widget_kinds, normal_codes, last)
                    if keep:
                        _keep(key, found)
                entry.update(found)
                if looks is not None:  # "since my last look", in the same context (one per person, AP8)
                    entry["news"] = _news(share, looks.get(share.pk))
        elif looks is not None:
            entry["news"] = {"scores": 0, "diary": 0, "documents": 0}
        result.append(entry)
    return result


def _news(share, look) -> dict:
    """Questionnaire results, diary days and documents since my last look (inside the person's context)."""
    from documents.models import Document
    from health.models import Observation
    from questionnaires.instruments import INSTRUMENTS

    day = timezone.localtime(look).date() if look else None
    codes = [i.concept for i in INSTRUMENTS.values()]
    scores = Observation.objects.filter(subject_id=share.subject_id, concept_id__in=codes)
    found = {"scores": (scores.filter(day__gt=day) if day else scores).count(), "diary": 0, "documents": 0}
    if "mind" in share.domains:
        moods = Observation.objects.filter(subject_id=share.subject_id, concept_id=MOOD)
        found["diary"] = (moods.filter(day__gt=day) if day else moods).values("day").distinct().count()
    if share.document_categories or share.documents:
        docs = Document.objects.filter(subject_id=share.subject_id)
        found["documents"] = (docs.filter(created_at__gt=look) if look else docs).count()
    return found


def _person(share, user, role, widget_kinds, normal_codes, last) -> dict:
    data, concepts = _read(share.subject_id, _codes(role, share, widget_kinds), normal_codes)
    normal = present._normal(data, concepts, share.subject_id) if "normal" in share.items else []
    states = {n["code"]: n for n in normal}
    today = timezone.localdate()
    focus = present.focus(data, concepts, profile_key(share, user), normal, agreed=share.focus)
    cells = {}
    for column in role.columns:
        found = kinds.summary(column, data, concepts, today)
        if found is not None:
            found["normal"] = states.get(found["code"]) if role.clinical and not found["stale"] else None
            cells[column] = found
    for row in focus["rows"]:  # agreed focuses (ADR-0036) can become columns too
        cells.setdefault(row["code"], row)
    silent = (today - last).days if last else None
    found = {
        "focus": focus,
        "cells": cells,
        "last": last,
        "quiet": silent if silent is not None and silent > QUIET_DAYS else None,
    }
    found["notes"] = [] if found["quiet"] else [n for n in normal if n["state"] == n["worse"]]
    if "use_week" in widget_kinds:
        found["use"] = _use(data, concepts, today)
    if widget_kinds & {"bp_week", "care_today"}:
        found["bp"] = kinds.summary(roles.BP, data, concepts, today)
    if "training_week" in widget_kinds:
        found["training"] = [
            s
            for s in (kinds.summary(c, data, concepts, today) for c in (kinds.SESSIONS, kinds.MINUTES, kinds.LOAD_WEEK))
            if s
        ]
    if "diary_week" in widget_kinds and "mind" in share.domains:
        found["diary"] = _diary(share.subject_id, today, occupational=role.key == "occupational")
    if "care_today" in widget_kinds:
        found["today"] = _today(share, data, concepts, today)
    if "glucose" in widget_kinds and "glucose" in share.domains:
        found["glucose"] = _glucose(share.subject_id, today)
    return found


def _use(data, concepts, today) -> dict | None:
    """Days with use in 7 and 28 days, days since the last use, drinks a week, the highest urge (5.8)."""
    used = data.get(roles.USED) or {}
    if not used and not data.get(roles.DRINKS):
        return None
    yes = sorted(d for d, v in used.items() if v >= 0.5)
    return {
        "days7": sum(1 for d in yes if (today - d).days < 7),
        "days28": sum(1 for d in yes if (today - d).days < 28),
        "since": (today - yes[-1]).days if yes else None,
        "entries": bool(used),
        "drinks": kinds.summary(roles.DRINKS, data, concepts, today),
        "urge": kinds.summary(roles.URGE, data, concepts, today),
    }


def _diary(subject_id, today, occupational=False) -> dict:
    """The last seven days (not the calendar week, AP9): mood (mean), entries, highest tension; for occupational
    therapy activities done of planned."""
    from collections import defaultdict
    from statistics import mean

    from health.models import Observation

    days = [today - timedelta(days=n) for n in range(6, -1, -1)]
    found = defaultdict(lambda: defaultdict(list))
    for row in Observation.objects.filter(subject_id=subject_id, concept_id__in=DIARY, day__gte=days[0]).values(
        "concept_id", "day", "value"
    ):
        found[row["concept_id"]][row["day"]].append(float(row["value"]))
    cells = []
    for day in days:
        moods = found[MOOD].get(day, [])
        tension = found[TENSION].get(day, []) + found[TENSION_MAX].get(day, [])
        done, planned = found[roles.DONE].get(day), found[roles.PLANNED].get(day)
        cells.append(
            {
                "day": day,
                "mood": round(mean(moods)) if moods else None,
                "entries": len(moods),
                "tension": round(max(tension)) if tension else None,
                "activities": f"{round(sum(done or [0]))}/{round(sum(planned))}" if occupational and planned else None,
            }
        )
    return {
        "cells": cells,
        "entry_days": sum(1 for c in cells if c["entries"]),
        "tension": any(c["tension"] is not None for c in cells),
        "activities": any(c["activities"] for c in cells),
    }


def _today(share, data, concepts, today) -> dict:
    """For a caring relative or the nursing service: today's medication plan, the latest blood pressure, what was
    drunk today; whether one may act for the person (5.13)."""
    plan = None
    if "medication" in share.domains and share.kind == "account":
        from meds.service import day_plan

        plan = [
            {"label": r["label"], "dose": r["dose"], "slot": r["slot"], "state": r["state"]}
            for r in day_plan(share.subject_id, today)
        ]
    drunk = (data.get(roles.DRINK) or {}).get(today)
    concept = concepts.get(roles.DRINK)
    return {
        "plan": plan,
        "drunk": present._fmt(drunk, concept) if drunk is not None and concept else None,
        "drunk_unit": present._unit(concept) if concept else "",
        "act": "proxy" in (share.items or []),
    }


def _glucose(subject_id, today) -> dict | None:
    """Mean of 14 days, the lowest value, time in the person's own target range (only when they entered one),
    days with sensor data (5.10; Battelino et al. 2019). No target of kindly's own, no "too high"."""
    from glucose.service import course

    found = course(subject_id, today, 14)
    rows = [r for r in found["rows"] if r["mean"] is not None]
    if not rows:
        return None
    inside = [r["inside"] for r in rows if r["inside"] is not None]
    return {
        "mean": round(sum(r["mean"] for r in rows) / len(rows)),
        "low": min(r["low"] for r in rows),
        "inside": round(sum(inside) / len(inside)) if inside else None,
        "target": found["target"],
        "days": len(rows),
    }


def overview(user, entries: list[dict], limit: int | None = None) -> dict:
    """A table: one row per person; the columns of the role (sharing/roles.py) that at least a third of the people
    have (E3), at most five; the day of the latest data next to the name."""
    role = roles.of(user)
    candidates = list(role.columns)
    for e in entries:  # the values of agreed focuses (ADR-0036)
        if e["focus"] and e["focus"].get("agreed"):
            candidates += [r["code"] for r in e["focus"]["rows"] if r["code"] not in candidates]
    need = max(1, -(-len(entries) // 3))  # a third, rounded up
    columns = [c for c in candidates if sum(1 for e in entries if c in e["cells"]) >= need][:OVERVIEW_COLUMNS]
    names = {}
    for e in entries:
        for c in columns:
            if c in e["cells"]:
                names.setdefault(c, e["cells"][c])
    shown = entries if limit is None else entries[:limit]
    rows = [{"entry": e, "cells": [e["cells"].get(c) for c in columns]} for e in shown]
    heads = [
        {
            "code": c if isinstance(c, str) else c[0],
            "name": names[c]["short"],
            "title": names[c]["name"],
            "unit": names[c]["unit"],
            "caption": names[c]["caption"].split(" · ")[0],
        }
        for c in columns
    ]
    return {
        "columns": heads,
        "rows": rows,
        "total": len(entries),
        "more": len(entries) - len(shown),
        "clinical": role.clinical,
    }


def sort(entries: list[dict], how: str, looks: dict | None = None) -> list[dict]:
    """By name, by the day of the latest data (the oldest first) or by my last look (the longest ago first); never
    by a value (E7)."""

    def name(e):
        return (e["person"].get("name") or e["share"].label or "").lower()

    if how == "data":
        return sorted(entries, key=lambda e: (e["last"] is not None, e["last"] or timezone.localdate(), name(e)))
    if how == "look" and looks is not None:
        epoch = timezone.now() - timedelta(days=36500)
        return sorted(entries, key=lambda e: (looks.get(e["share"].pk) or epoch, name(e)))
    return sorted(entries, key=name)


def last_looks(share_ids) -> dict:
    from .models import ShareAccess

    return dict(
        ShareAccess.objects.filter(share_id__in=list(share_ids))
        .values("share_id")
        .annotate(last=Max("viewed_at"))
        .values_list("share_id", "last")
    )


def updates(entries: list[dict]) -> dict:
    now = timezone.now()
    new = [e for e in entries if now - e["share"].created_at < timedelta(days=14)]
    ending = [e for e in entries if e["share"].valid_until and e["share"].valid_until - now < SOON]
    return {
        "new": new[:UPDATES_SHOWN],
        "new_more": max(0, len(new) - UPDATES_SHOWN),
        "ending": ending[:UPDATES_SHOWN],
        "ending_more": max(0, len(ending) - UPDATES_SHOWN),
    }


def quiet(entries: list[dict]) -> list[dict]:
    """People from whom nothing came for more than a week, the longest first: the state of the data, no value."""
    return sorted([e for e in entries if e.get("quiet")], key=lambda e: e["last"])


def since(user, entries: list[dict], looks: dict) -> list[dict]:
    """Per person what is new since my last look: notes, unread messages, questionnaire results, diary days,
    documents; the people with the most news first (4, "since"). The entries carry their news (``people`` with
    ``looks``)."""
    from .models import Message, ShareNote

    by_share = {e["share"].pk: e for e in entries}
    if not by_share:
        return []
    notes: dict = {}
    for share_id, at in ShareNote.objects.filter(share_id__in=by_share).values_list("share_id", "created_at"):
        if looks.get(share_id) is None or at > looks[share_id]:
            notes[share_id] = notes.get(share_id, 0) + 1
    unread = dict(
        Message.objects.filter(share_id__in=by_share, sender=Message.PERSON, read_at__isnull=True)
        .values("share_id")
        .annotate(n=Count("id"))
        .values_list("share_id", "n")
    )
    found = []
    for pk, e in by_share.items():
        news = e.get("news") or {"scores": 0, "diary": 0, "documents": 0}
        count = notes.get(pk, 0) + unread.get(pk, 0) + news["scores"] + news["documents"]
        if count or news["diary"]:
            found.append(
                {
                    "entry": e,
                    "notes": notes.get(pk, 0),
                    "unread": unread.get(pk, 0),
                    **news,
                    "look": looks.get(pk),
                    "news": count,
                }
            )
    return sorted(found, key=lambda f: (f["news"], f["diary"]), reverse=True)


def conversations(entries: list[dict]) -> list[dict]:
    from . import messages
    from .models import Message

    shares = [e["share"] for e in entries if messages.possible(e["share"])]
    names = {e["share"].pk: e for e in entries}
    return [
        {**t, "entry": names[t["share"].pk]}
        for t in messages.conversations(shares, Message.GRANTEE)
        if t["last"] is not None
    ]


def tasks(user, entries: list[dict]) -> list[dict]:
    """My suggestions to each person: waiting, accepted, declined, ended (4, "tasks")."""
    from careplan.models import Task
    from planner import suggest

    found = []
    for e in entries:
        share = e["share"]
        if not suggest.allowed(share):
            continue
        with viewing(share.subject_id):
            counts = dict(
                Task.objects.filter(subject_id=share.subject_id, suggested_by=user.subject_id, origin="professional")
                .values("status")
                .annotate(n=Count("id"))
                .values_list("status", "n")
            )
        if counts:
            found.append({"entry": e, "counts": counts, "total": sum(counts.values())})
    return found

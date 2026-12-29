"""
Mappers of the diary (ADR-0041). An entry is a raw record of the source
"kindly" like every own entry (ADR-0007):

    {"kind": "moment" | "day", "at": local ISO time, "tz", "topic",
     "answers": [{"q", "v", "text", "origin", "value"}], "emotions": [...],
     "context": [...], "note": ref of the note record or ""}

Ratings of questions the topic defines become values of the catalogue
(day: the local day of the moment, or the day looked back on). Answers to
questions without a value (e.g. a future assistant's) stay in the record.
Notes are encrypted and give no values.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from health.manual import DIARY_NOTE, SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

from .topics import MAXIMUM, QUESTIONS, TOPICS, URGES


def _moment(payload):
    tz_name = payload.get("tz") or "Europe/Berlin"
    try:
        local = datetime.fromisoformat(payload.get("at") or "")
        zone = ZoneInfo(tz_name)
    except (ValueError, KeyError):
        return None
    return local, (local if local.tzinfo else local.replace(tzinfo=zone)).astimezone(UTC), tz_name


HELPED = {0: 0, 1: 50, 2: 100}


def _entry(topics, sensitive: bool):
    """Ratings of the given topics' questions become values; the record of
    "tension" also counts the skills used and whether they helped."""
    keys = {t.key for t in topics}

    def entry(payload, record):
        found = _moment(payload)
        if found is None:
            return Result(Provenance.SELF)
        local, start, tz_name = found
        day = local.date()
        if payload.get("kind") == "day" and payload.get("day"):
            try:
                day = datetime.fromisoformat(payload["day"]).date()
            except ValueError:
                return Result(Provenance.SELF)
        observations = []
        for answer in payload.get("answers") or []:
            question = QUESTIONS.get(answer.get("q"))
            value = number(answer.get("value"))
            if question is None or not question.concept or value is None:
                continue
            if question.key.split(".")[0] not in keys or question.sensitive != sensitive:
                continue
            if not 0 <= value <= MAXIMUM.get(question.kind, 100):
                continue
            observations.append(Obs(question.concept, value, day, start=start, tz=tz_name))
        if not sensitive and payload.get("topic") == "tension":
            skills = payload.get("skills") or []
            if skills:
                observations.append(Obs("kindly:mind.skills_used", len(skills), day, start=start, tz=tz_name))
            if payload.get("helped") in HELPED:
                observations.append(
                    Obs("kindly:mind.skill_help", HELPED[payload["helped"]], day, start=start, tz=tz_name)
                )
        return Result(Provenance.SELF, observations=observations)

    return entry


for _topic in TOPICS.values():
    if _topic.key != "activation":
        mapper(SOURCE, _topic.data_type, 1)(_entry([_topic], sensitive=False))
mapper(SOURCE, URGES, 1)(_entry(TOPICS.values(), sensitive=True))


@mapper(SOURCE, TOPICS["activation"].data_type, 1)
def activity(payload, record):
    """A planned activity (ADR-0042): planned on its day; done with pleasure
    and sense of achievement 0-10."""
    try:
        day = datetime.fromisoformat(payload.get("day") or "").date()
    except ValueError:
        return Result(Provenance.SELF)
    observations = [Obs("kindly:mind.activities_planned", 1, day)]
    if payload.get("status") == "done":
        observations.append(Obs("kindly:mind.activities_done", 1, day))
        for key, code in (("pleasure", "kindly:mind.pleasure"), ("mastery", "kindly:mind.mastery")):
            value = number(payload.get(key))
            if value is not None and 0 <= value <= 10:
                observations.append(Obs(code, value, day))
    return Result(Provenance.SELF, observations=observations)


@mapper(SOURCE, DIARY_NOTE, 1)
def note(payload, record):
    """Encrypted free text: no values."""
    return Result(Provenance.SELF)

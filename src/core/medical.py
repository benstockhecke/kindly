"""
The parts of kindly that would make it a medical device, each switchable (ADR-0145).

request, 2026-12-09: one central switch to have "only" a wellness product, and each part on its own; switching
centrally off turns every part off, whatever it was; switching one back on makes the central state "on" without
switching the others on; a part can be given to groups of people only.

For each part:

* the **server** sets the upper limit (the operator switch in the environment, e.g. KINDLY_GLUCOSE; parts without
  one are allowed): what the server does not allow cannot be switched on in the administration;
* the **administration** switches it on or off and chooses who gets it: everybody, or only members of groups
  (``accounts.PersonGroup``). Without a decision of the administration a part follows the server switch, as
  before this ADR.

States are in the data database (``core.MedicalPart``, no person in it) and the groups of a person under the
pseudonym (``core.GroupMembership``): the worker, which never reaches the accounts database,
knows both (the assistant runs there). In core, so that every app can ask (ADR-0098).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Part:
    key: str
    name: object
    description: object  # what it does, and what is gone without it
    setting: str = ""  # the server's upper limit; empty: allowed
    audience: str = "persons"  # "persons" or "professionals": whom groups for it can contain


PARTS: dict[str, Part] = {
    p.key: p
    for p in (
        Part(
            "assistant_advice",
            _("Assistant: personal recommendations"),
            _(
                "The assistant relates guidelines and studies to the person's own values and recommends, also on training, "
                "nutrition, medication and treatment. Off: it describes the values and gives general information only."
            ),
        ),
        Part(
            "assistant_clinical",
            _("Assistant: clinical data"),
            _("Laboratory, medication, breathing therapy, mood, diary notes, cycle and prostate for the assistant."),
            "KINDLY_ASSISTANT_CLINICAL_AREAS",
        ),
        Part(
            "early_hints",
            _("Changes together"),
            _("A hint when sleep, mood and tension change together (possible early warning signs)."),
            "KINDLY_MIND_EARLY_HINTS",
        ),
        Part(
            "pro_alerts",
            _("Noticeable values for professionals"),
            _("The list of people outside their usual range and the arrows on the professional's start page."),
            "KINDLY_PRO_ALERTS",
            "professionals",
        ),
        Part(
            "headache_triggers",
            _("Headache: what was different before"),
            _("What was different on the days before attacks (sleep, stress, air pressure, period)."),
            "KINDLY_HEADACHE_TRIGGER_HINTS",
        ),
        Part(
            "med_effects",
            _("Days with and without a medication"),
            _("Sleep, resting heart rate and mood on days with and without an intake, next to each other."),
            "KINDLY_MED_EFFECT_VIEWS",
        ),
        Part(
            "pacing",
            _("Energy: perhaps less today"),
            _("A hint after a day of big strain when the energy was lower after such days before."),
            "KINDLY_PACING_HINTS",
        ),
        Part(
            "training_adapt",
            _("Adapting the training plan"),
            _("The amount of a training plan is adapted week by week."),
            "KINDLY_TRAINING_ADAPT",
        ),
        Part(
            "questionnaire_bands",
            _("Questionnaires: severity"),
            _('The band of a score (e.g. "moderate" for PHQ-9, GAD-7, EPDS). Off: the score only.'),
        ),
        Part(
            "cpap_rating",
            _("Breathing therapy: rating of the AHI"),
            _(
                "The AHI of the CPAP device against the person's own usual range, and what counts as well treated. "
                "Off: the value and its course only."
            ),
        ),
        Part(
            "pressure_threshold",
            _("Blood pressure: the guidelines' threshold"),
            _("The guidelines' threshold for readings at home, below the average of the week. Off: the average only."),
        ),
        Part(
            "recovery",
            _("Recovery with counselling"),
            _("The building block and theme for use and cravings together with a counselling service."),
            "KINDLY_RECOVERY",
        ),
        Part(
            "glucose",
            _("Glucose"),
            _("The building block and theme with the glucose sensor's values (a secondary display)."),
            "KINDLY_GLUCOSE",
        ),
    )
}

TTL = 5.0
_cache: dict = {"at": 0.0, "rows": None}
_groups: dict = {}  # subject id -> (at, groups): asked many times per page (every building block)


def invalidate() -> None:
    _cache["at"], _cache["rows"] = 0.0, None
    _groups.clear()


def rows() -> dict:
    """key -> (on, everyone, groups) as the administration decided; a part without a row has no decision."""
    now = time.monotonic()
    if _cache["rows"] is None or now - _cache["at"] > TTL:
        from .models import MedicalPart

        _cache["rows"] = {r.key: (r.on, r.everyone, tuple(r.groups or ())) for r in MedicalPart.objects.all()}
        _cache["at"] = now
    return _cache["rows"]


def parts() -> dict[str, Part]:
    """The fixed parts and one per medical building block (``Module.medical`` not "no")."""
    from .modules import MODULES

    found = dict(PARTS)
    for key, m in MODULES.items():
        if m.medical != "no":
            found[f"block:{key}"] = Part(
                f"block:{key}", m.name, m.description, "KINDLY_UNCERTIFIED_MEDICAL" if m.medical == "candidate" else ""
            )
    return found


SERVER = "server:"  # MedicalPart rows "server:<SETTING>": the administration's word on a server switch


def switches() -> list[str]:
    """The server switches of the parts (each once, in order)."""
    return list(dict.fromkeys(p.setting for p in parts().values() if p.setting))


def environment(setting: str) -> bool:
    from django.conf import settings

    return bool(getattr(settings, setting, False))


def overridden(setting: str) -> bool | None:
    """The administration's word on a server switch: True allowed, False not, None as the environment says."""
    decided = rows().get(SERVER + setting)
    return decided[0] if decided else None


def switch(setting: str) -> bool:
    """Whether a server switch allows its parts: as the administration set it, else as the environment says
    (since 2026-12-16 the switches can be set in the administration)."""
    word = overridden(setting)
    return environment(setting) if word is None else word


def server_allows(key: str) -> bool:
    part = parts().get(key)
    if part is None:
        return False
    return switch(part.setting) if part.setting else True


def is_on(key: str) -> bool:
    """On at all (for somebody): the server allows it and the administration did not switch it off."""
    if not server_allows(key):
        return False
    decided = rows().get(key)
    if decided:
        return decided[0]
    # Without a word of the administration a part is on, unless this installation starts with it off
    # (KINDLY_MEDICAL_START_OFF; ADR-0193: a fresh public installation does not advise on treatment by itself).
    from django.conf import settings

    return key not in getattr(settings, "KINDLY_MEDICAL_START_OFF", ())


def for_everybody(key: str) -> bool:
    decided = rows().get(key)
    return is_on(key) and (decided is None or decided[1])


def groups_of(subject_id) -> set[int]:
    if subject_id is None:
        return set()
    now = time.monotonic()
    cached = _groups.get(subject_id)
    if cached is not None and now - cached[0] <= TTL:
        return set(cached[1])
    from .models import GroupMembership
    from .rls import subject_context

    with subject_context(subject_id):
        found = frozenset(GroupMembership.objects.filter(subject_id=subject_id).values_list("group_id", flat=True))
    if len(_groups) > 10000:
        _groups.clear()
    _groups[subject_id] = (now, found)
    return set(found)


def allowed(key: str, subject_id=None) -> bool:
    """Whether this person gets the part. Without a person (a question for everybody): only if it is for
    everybody."""
    if not is_on(key):
        return False
    decided = rows().get(key)
    if decided is None or decided[1]:
        return True
    return bool(set(decided[2]) & groups_of(subject_id))


def protected_groups() -> set[int]:
    """The groups that medical functions are given to (switched on or not): their members are changed only by an
    owner, since a member gets those functions (ADR-0150). Read from the database, not from the cache."""
    from .models import MedicalPart

    return {g for groups in MedicalPart.objects.values_list("groups", flat=True) for g in (groups or ())}


def central() -> tuple[int, int]:
    """(parts on, parts the server allows): the central switch is on while at least one is."""
    allowed_keys = [k for k in parts() if server_allows(k)]
    return sum(1 for k in allowed_keys if is_on(k)), len(allowed_keys)

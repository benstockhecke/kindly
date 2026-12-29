"""
One register of the roles (ADR-0157, decision E1): for every profession, for caring relatives and for people
close to the person, what kindly shows them, in one place. Before, the roles were defined three times (12
professions, 5 relations when sharing, 14 views), and they did not agree (FUI-05, FUI-08).

A role (``RoleView``) fixes

* ``focus``: the values that come first in the person view (ADR-0035), in order; ``with_lab``: all laboratory
  values or, as a list, only these;
* ``columns``: the columns of the overview of all people (at most five), each a value code or one of the
  summaries in ``sharing.kinds`` (the pair "bp", the meal days ...); a column only appears when a third of the
  people have it (E3);
* ``widgets``: the start page before the account changes it, as rows of (kind, width);
* ``sections``: the order of the person view's "Overview" tab;
* ``relation``: the relation a sharing person chooses for this role, with the areas and items it suggests;
* ``clinical``: whether normal ranges and arrows above/below appear; off for peer support and caring relatives,
  who are no health professions (E8).

Only an order and a choice of what comes first: what is visible is decided by the share alone (ADR-0014).
The register lives in the code and goes with a release, like the predefined administration roles (ADR-0150).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.utils.translation import gettext_lazy as _

SLEEP, SLEEP_SCORE, DEEP, AWAKE = "loinc:93832-4", "kindly:sleep.score", "kindly:sleep.deep", "kindly:sleep.awake"
PULSE, HRV, SPO2, SPO2_NIGHT = "loinc:40443-4", "kindly:hrv.night_rmssd", "kindly:spo2.avg", "kindly:sleep.spo2_min"
BREATH, STEPS = "kindly:respiration.avg", "loinc:41950-7"
MODERATE, VIGOROUS = "kindly:activity.moderate_minutes", "kindly:activity.vigorous_minutes"
ACTIVE_KCAL, TOTAL_KCAL = "kindly:energy.active", "kindly:energy.total"
STRESS, BATTERY = "kindly:stress.avg", "kindly:body_battery.max"
WEIGHT, FAT = "loinc:29463-7", "loinc:41982-0"
SYS, DIA = "loinc:8480-6", "loinc:8462-4"  # blood pressure, systolic before diastolic (FA-07)
TRAINING, LOAD, VO2MAX = "kindly:training.duration", "kindly:training.load", "kindly:vo2max"
DRINK, INTAKE = "kindly:hydration.intake", "kindly:nutrition.energy"
AHI, USAGE, LEAK = "kindly:cpap.ahi", "kindly:cpap.usage", "kindly:cpap.leak95"
GLUCOSE, GLUCOSE_MIN, GLUCOSE_MAX = "kindly:glucose.mean", "kindly:glucose.min", "kindly:glucose.max"
HBA1C = "loinc:4548-4"
MOOD, ENERGY, TENSION = "kindly:mind.mood", "kindly:mind.energy", "kindly:mind.tension"
DONE, PLANNED, PLEASURE, MASTERY = (
    "kindly:mind.activities_done",
    "kindly:mind.activities_planned",
    "kindly:mind.pleasure",
    "kindly:mind.mastery",
)
URGE, USED, DRINKS = "kindly:mind.urge_substance", "kindly:recovery.used", "kindly:alcohol.drinks"
BLEEDING = "kindly:women.bleeding"
# summaries of several values or days, shown as one column (sharing/kinds.py)
BP, MEAL_DAYS, SESSIONS, MINUTES, LOAD_WEEK = "bp", "meal_days", "sessions", "minutes", "load_week"

# the groups of the form (E2)
MEDICAL, COUNSELLING, RELATIVE, PRIVATE = "medical", "counselling", "relative", "private"
GROUPS = {
    MEDICAL: _("Medicine and therapy"),
    COUNSELLING: _("Counselling and support"),
    RELATIVE: _("Caring relatives"),
    PRIVATE: _("People close to you"),
}


@dataclass(frozen=True)
class Relation:
    """What a sharing person chooses (Share.role): the name, the group, the areas and items it suggests."""

    key: str
    name: object
    group: str
    areas: tuple
    items: tuple


@dataclass(frozen=True)
class RoleView:
    key: str
    view_name: object
    relation: str
    focus: tuple
    columns: tuple = ()
    widgets: tuple = ()  # rows of (kind, width[, height]), each row as high as its highest widget
    sections: tuple = ("since", "focus")
    with_lab: bool | tuple = False
    clinical: bool = True
    hint_compose: bool = False  # the person view asks to compose a focus first (5.12)
    days: tuple = (30,)  # the periods the focus offers; "share": since the share began (5.3)
    extra: dict = field(default_factory=dict)


RELATIONS = {
    r.key: r
    for r in (
        Relation(
            "doctor",
            _("Doctor"),
            MEDICAL,
            ("sleep", "breathing", "vitals", "body", "lab", "medication"),
            ("values", "history", "normal", "table", "sources", "export"),
        ),
        # the key "therapist" stays for stored shares; it means psychotherapy (E2)
        Relation(
            "therapist",
            _("Psychotherapist"),
            MEDICAL,
            ("mind", "sleep", "stress", "activity"),
            ("values", "history", "normal", "table"),
        ),
        Relation(
            "physiotherapist",
            _("Physiotherapist"),
            MEDICAL,
            ("activity", "training", "vitals"),
            ("values", "history", "normal", "table"),
        ),
        Relation(
            "occupational",
            _("Occupational therapist"),
            MEDICAL,
            ("activity", "mind", "sleep", "stress"),
            ("values", "history", "table"),
        ),
        Relation(
            "care",
            _("Nursing or care"),
            MEDICAL,
            ("sleep", "activity", "vitals", "body", "medication"),
            ("values", "history", "normal", "table"),
        ),
        Relation(
            "midwife",
            _("Midwife"),
            MEDICAL,
            ("vitals", "body", "women", "mind", "sleep"),
            ("values", "history", "normal", "table"),
        ),
        Relation(
            "nutrition",
            _("Nutrition counsellor"),
            COUNSELLING,
            ("body", "nutrition", "activity"),
            ("values", "history", "table"),
        ),
        Relation(
            "trainer",
            _("Trainer"),
            COUNSELLING,
            ("training", "activity", "body", "vitals"),
            ("values", "history", "normal"),
        ),
        Relation(
            "addiction",
            _("Addiction counselling"),
            COUNSELLING,
            ("consumption", "mind", "sleep"),
            ("values", "history", "table"),
        ),
        Relation(
            "diabetes",
            _("Diabetes counselling"),
            COUNSELLING,
            ("glucose", "body", "activity", "nutrition", "lab"),
            ("values", "history", "normal", "table"),
        ),
        Relation(
            "peer",
            _("Peer support (recovery companion, self-help)"),
            COUNSELLING,
            ("mind", "sleep", "activity"),
            ("values", "history"),
        ),
        Relation("other", _("Other health profession"), COUNSELLING, (), ("values", "history")),
        # ADR-0153: a caring relative with an account of its own (relative account)
        Relation(
            "relative",
            _("Caring relative"),
            RELATIVE,
            ("medication", "vitals", "body", "sleep", "mind"),
            ("values", "history", "normal"),
        ),
        Relation("partner", _("Partner"), PRIVATE, ("sleep", "activity"), ("values", "normal")),
        Relation("family", _("Family"), PRIVATE, ("sleep", "activity"), ("values",)),
        Relation("friend", _("Friend"), PRIVATE, ("activity", "training"), ("values",)),
    )
}

# Start pages (section 5 of the brief): rows of (kind, width) on the grid of 12 columns.
_ALL_DAY = (("since", 8), ("messages", 4))
REGISTER = {
    v.key: v
    for v in (
        RoleView(
            "doctor",
            _("Medical view"),
            "doctor",
            (SYS, DIA, PULSE, AHI, USAGE, LEAK, HRV, SPO2_NIGHT, SPO2, BREATH, SLEEP, WEIGHT, STEPS),
            columns=(BP, PULSE, WEIGHT, SLEEP, AHI, GLUCOSE),
            widgets=(_ALL_DAY, (("overview", 12),), (("quiet", 4), ("notes", 4), ("updates", 4))),
            sections=("since", "focus", "meds"),
            with_lab=True,
        ),
        RoleView(
            "psychotherapist",
            _("View for psychotherapy"),
            "therapist",
            (MOOD, TENSION, ENERGY, SLEEP, AWAKE, DONE, STEPS),
            columns=(MOOD, TENSION, SLEEP, STEPS),
            widgets=(_ALL_DAY, (("diary_week", 12),), (("tasks", 6), ("quiet", 6))),
            sections=("since", "diary_week", "focus", "tasks"),
        ),
        RoleView(
            "physiotherapist",
            _("View for physiotherapy"),
            "physiotherapist",
            (STEPS, MODERATE, VIGOROUS, TRAINING, LOAD, PULSE, WEIGHT, SLEEP),
            columns=(STEPS, MODERATE, SESSIONS, MINUTES, PULSE),
            widgets=((("tasks", 8), ("messages", 4)), (("training_week", 12),), (("quiet", 6), ("since", 6))),
            sections=("since", "focus", "training_week", "tasks"),
            days=(30, "share"),
        ),
        RoleView(
            "occupational",
            _("View for occupational therapy"),
            "occupational",
            (DONE, PLANNED, PLEASURE, MASTERY, ENERGY, STEPS, SLEEP),
            columns=(DONE, ENERGY, STEPS, SLEEP),
            widgets=(_ALL_DAY, (("diary_week", 12),), (("tasks", 6), ("quiet", 6))),
            sections=("since", "diary_week", "focus", "tasks"),
        ),
        RoleView(
            "nutrition",
            _("View for nutrition counselling"),
            "nutrition",
            (WEIGHT, INTAKE, FAT, TOTAL_KCAL, ACTIVE_KCAL, DRINK, STEPS, SLEEP),
            columns=(WEIGHT, MEAL_DAYS, INTAKE, DRINK, STEPS),
            widgets=(_ALL_DAY, (("overview", 12),), (("tasks", 6), ("quiet", 6))),
            sections=("since", "focus", "meals", "tasks"),
        ),
        RoleView(
            "trainer",
            _("View for training"),
            "trainer",
            (LOAD, TRAINING, VO2MAX, HRV, PULSE, SLEEP, BATTERY, STEPS),
            columns=(SESSIONS, MINUTES, LOAD_WEEK, HRV, PULSE),
            widgets=((("training_week", 12),), (("tasks", 6), ("messages", 6)), (("overview", 12),)),
            sections=("since", "training_week", "focus", "tasks"),
        ),
        RoleView(
            "care",
            _("View for nursing and care"),
            "care",
            (SYS, DIA, DRINK, WEIGHT, SLEEP, STEPS, PULSE, SPO2, USAGE),
            columns=(BP, (DRINK, "yesterday"), WEIGHT, (SLEEP, "last")),
            widgets=((("overview", 12),), (("quiet", 4), ("messages", 4), ("updates", 4))),
            sections=("since", "bp_points", "meds", "focus"),
        ),
        RoleView(
            "addiction",
            _("View for addiction counselling"),
            "addiction",
            (USED, DRINKS, URGE, MOOD, TENSION, SLEEP, STEPS),
            columns=(USED, DRINKS, URGE, MOOD),
            widgets=(_ALL_DAY, (("use_week", 12),), (("diary_week", 8), ("quiet", 4))),
            sections=("since", "use_calendar", "diary_week", "focus"),
        ),
        RoleView(
            "midwife",
            _("View for midwifery"),
            "midwife",
            (SYS, DIA, WEIGHT, PULSE, SLEEP, MOOD, BLEEDING, STEPS),
            columns=(BP, WEIGHT, SLEEP, MOOD, BLEEDING),
            widgets=((("messages", 6), ("since", 6)), (("bp_week", 12),), (("diary_week", 8), ("quiet", 4))),
            sections=("since", "bp_points", "focus", "diary_week"),
        ),
        RoleView(
            "diabetes",
            _("View for diabetes counselling"),
            "diabetes",
            (GLUCOSE, GLUCOSE_MIN, GLUCOSE_MAX, WEIGHT, INTAKE, STEPS, MODERATE, SLEEP),
            columns=(GLUCOSE, WEIGHT, STEPS, SLEEP),
            widgets=((("glucose", 12),), _ALL_DAY, (("quiet", 6), ("tasks", 6))),
            sections=("since", "glucose", "focus"),
            with_lab=(HBA1C,),
            extra={"without_glucose": ((("overview", 12),), _ALL_DAY, (("quiet", 6), ("tasks", 6)))},
        ),
        RoleView(
            "peer",
            _("View for peer support"),
            "peer",
            (MOOD, ENERGY, TENSION, SLEEP, DONE, URGE, STEPS),
            widgets=(_ALL_DAY, (("diary_week", 12),), (("quiet", 12),)),
            sections=("since", "diary_week", "focus"),
            clinical=False,
        ),
        RoleView(
            "other",
            _("Overview"),
            "other",
            (SLEEP, STEPS, PULSE, HRV, WEIGHT),
            columns=(SLEEP, STEPS, PULSE, WEIGHT),
            widgets=(_ALL_DAY, (("overview", 12),), (("quiet", 6), ("updates", 6))),
            hint_compose=True,
        ),
        # ADR-0153: caring relatives first see what daily care needs
        RoleView(
            "relative",
            _("View for caring relatives"),
            "relative",
            (SYS, DIA, PULSE, WEIGHT, DRINK, SLEEP, MOOD, STEPS),
            columns=(BP, DRINK, WEIGHT, SLEEP),
            widgets=((("care_today", 12, 3),), (("bp_week", 6, 3), ("person", 6, 3)), (("since", 12, 2),)),
            sections=("since", "meds", "bp_points", "focus"),
            clinical=False,
        ),
        RoleView("private", _("Overview"), "friend", (SLEEP, STEPS, PULSE), clinical=False),
    )
}

# Who takes a share to an account (ADR-0153): professional accounts the professional relations, relative accounts
# the caring relative; personal accounts none.
PROFESSIONAL_ROLES = frozenset(k for k, r in RELATIONS.items() if r.group in (MEDICAL, COUNSELLING))
RELATIVE_ROLES = frozenset(k for k, r in RELATIONS.items() if r.group == RELATIVE)
# request, 2026-12-10 (ADR-0153): people close to the person get a guest link only, for at most a week.
PRIVATE_ROLES = frozenset(k for k, r in RELATIONS.items() if r.group == PRIVATE)
PRIVATE_LINK_DAYS = 7
# professional relations without messages: none so far (ADR-0149 for all professionals)
MESSAGE_FREE = frozenset()
# the relation a sharing person chose -> the role's view, for personal accounts and guests
OF_RELATION = {
    **{v.relation: k for k, v in REGISTER.items() if k != "private"},
    **{k: "private" for k in PRIVATE_ROLES},
}


def view_of(key: str) -> RoleView:
    return REGISTER.get(key) or REGISTER["other"]


def key_for(viewer=None, share=None) -> str:
    """The role a viewer sees with: a professional's own profession, a relative account the relatives' view
    (FUI-08: never ``user.profession``, which relatives do not have), else the relation of the share."""
    if viewer is not None and getattr(viewer, "is_professional", False) and viewer.profession in REGISTER:
        return viewer.profession
    if viewer is not None and getattr(viewer, "is_relative", False):
        return "relative"
    if share is not None:
        return OF_RELATION.get(share.role, "private")
    return "other"


def of(viewer=None, share=None) -> RoleView:
    return view_of(key_for(viewer, share))


def relation_named_differently(viewer, share) -> bool:
    """The person view's head names the relation only when it is not the viewer's own profession (AP1.3)."""
    if not getattr(viewer, "is_professional", False):
        return True
    return REGISTER.get(viewer.profession, REGISTER["other"]).relation != share.role

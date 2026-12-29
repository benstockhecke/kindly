"""
Reports per field (Zielgruppen Z0.5, ADR-0122): the one-page report for an appointment (ADR-0052) in versions
for the professionals of a topic, e.g. the sleep lab, gynaecology, neurology, a GP's pacing week, counselling,
diabetology. A version names whom it is for, which values it lists and which sections it has; the person
chooses it on the report page. It shows the person's own data, as the general report does; whoever sees it
gets it from the person.

Topics register their version where they are built (``add``), in the order of the apps (ADR-0098).
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

# Sections a version may contain: the template part and what it needs (filled in views.report).
SECTIONS = ("questions", "meds", "values", "cpap", "menopause", "lab", "questionnaires")


@dataclass(frozen=True)
class ReportKind:
    key: str
    title: object  # "Report for the sleep lab"
    for_whom: object  # one line under the chips
    modules: tuple = ()  # shown when one of them is on; empty: always
    values: tuple = ()  # concept codes; empty: the general list (visit.report.VALUES)
    sections: tuple = SECTIONS
    instruments: tuple = ()  # questionnaires to list; empty: all
    days: int = 30
    extra: tuple = ()  # further sections: (key, template, function (subject_id, start, end) -> dict | None)


KINDS: dict[str, ReportKind] = {}


def add(*kinds: ReportKind) -> None:
    for kind in kinds:
        KINDS[kind.key] = kind


def offered(on: set) -> list[ReportKind]:
    return [k for k in KINDS.values() if not k.modules or set(k.modules) & on]


add(
    ReportKind("general", _("Report for an appointment"), _("What a doctor or therapist usually asks for.")),
    ReportKind(
        "sleeplab",
        _("Report for the sleep lab"),
        _("CPAP use, breathing pauses and leak, with your sleep."),
        modules=("cpap",),
        values=("loinc:93832-4", "kindly:sleep.score", "loinc:40443-4", "kindly:hrv.night_rmssd", "loinc:29463-7"),
        sections=("questions", "values", "cpap", "meds"),
        days=90,
    ),
    ReportKind(
        "gynaecology",
        _("Report for gynaecology"),
        _("Hot flushes, night sweats, sleep and mood, with the MRS over the months."),
        modules=("menopause",),
        values=("loinc:93832-4", "kindly:mind.mood", "kindly:q.mrs", "loinc:8480-6", "loinc:8462-4", "loinc:29463-7"),
        sections=("questions", "menopause", "values", "questionnaires", "meds", "lab"),
        instruments=("mrs", "phq9"),
        days=90,
    ),
)

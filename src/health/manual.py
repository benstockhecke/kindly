"""
Entries made in kindly itself (ADR-0007: "everything goes through the raw
data"). They are raw records of the source "kindly", stored and protected
like imported data, and translated by mappers like every other source.

The source is registered like an adapter so that areas (sharing), labels and
the generic code work for it, but it never fetches anything and is not shown
on the data sources page.
"""

from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from sources.adapters import Adapter, Capabilities, DataType, SourceError

SOURCE = "kindly"
ACCOUNT = "self"  # external_account_id of own entries
LAB_RESULT = "lab_result"
MEASUREMENT = "measurement"  # body measurements at home: scales, tape, caliper (ADR-0024, ADR-0039)
MEASUREMENT_CONCEPTS = ("loinc:29463-7", "loinc:41982-0")  # body weight, body fat (the start page's quick entry)

# Every other value can be entered by hand, too (ADR-0039). One data type per
# area, so that sharing an area shares exactly its own entries (the database's
# rule reads the areas of each data type).
ENTRY_AREAS = {
    "activity": _("Own entries: movement"),
    "training": _("Own entries: training"),
    "vitals": _("Own entries: vital signs"),
    "stress": _("Own entries: stress and recovery"),
    "sleep": _("Own entries: sleep"),
    "breathing": _("Own entries: breathing therapy"),
    "nutrition": _("Own entries: nutrition"),
}


def entry_type(area: str) -> str:
    """The data type of own entries of an area (body: the measurements)."""
    return MEASUREMENT if area == "body" else f"entry_{area}"


# Values computed from a body measurement, never entered.
WAIST, HEIGHT, HIP, NECK = "loinc:8280-0", "loinc:8302-2", "kindly:body.hip", "kindly:body.neck"
WAIST_HEIGHT, FAT_NAVY = "kindly:body.waist_height", "kindly:body.fat_navy"
FAT_SKINFOLD = "kindly:body.fat_skinfold"
CALCULATED = (WAIST_HEIGHT, FAT_NAVY, FAT_SKINFOLD)


DIARY_NOTE = "mind_note"  # encrypted free text of the diary: never shared (no area), ADR-0041


def _questionnaire_types() -> dict:
    """Questionnaires (ADR-0050): one data type per area; the answer to a
    self-harm item in its own, shared only with "urges"."""
    return {
        "q_mind": DataType(
            "q_mind", _("Questionnaires: wellbeing"), Capabilities(manual_import=True), domains=("mind",)
        ),
        "q_women": DataType(
            "q_women", _("Questionnaires: women's health"), Capabilities(manual_import=True), domains=("women",)
        ),
        "q_headache": DataType(
            "q_headache", _("Questionnaires: headaches"), Capabilities(manual_import=True), domains=("body",)
        ),
        "q_focus": DataType(
            "q_focus", _("Questionnaires: everyday life and focus"), Capabilities(manual_import=True), domains=("mind",)
        ),
        "q_urges": DataType(
            "q_urges",
            _("Questionnaires: thoughts of self-harm"),
            Capabilities(manual_import=True),
            domains=("mind_urges",),
        ),
        "q_items": DataType("q_items", _("Questionnaires: single answers"), Capabilities(manual_import=True)),
        "women_day": DataType(
            "women_day", _("Women's health: entries of the day"), Capabilities(manual_import=True), domains=("women",)
        ),
        # ADR-0068
        "men_day": DataType(
            "men_day", _("Men's health: entries of the day"), Capabilities(manual_import=True), domains=("men",)
        ),
        "sleep_diary": DataType("sleep_diary", _("Sleep diary"), Capabilities(manual_import=True), domains=("sleep",)),
        "checkup_done": DataType("checkup_done", _("Check-ups done"), Capabilities(manual_import=True)),
    }


class ManualSource(Adapter):
    source = SOURCE
    label = _("Own entries")
    version = "1"
    listed = False  # not a data source to connect
    credential_fields: dict = {}
    data_types = {
        LAB_RESULT: DataType(LAB_RESULT, _("Laboratory values"), Capabilities(manual_import=True), domains=("lab",)),
        MEASUREMENT: DataType(MEASUREMENT, _("Own measurements"), Capabilities(manual_import=True), domains=("body",)),
        **{
            entry_type(area): DataType(entry_type(area), label, Capabilities(manual_import=True), domains=(area,))
            for area, label in ENTRY_AREAS.items()
        },
        **_questionnaire_types(),
    }

    def verify(self, credentials):
        raise SourceError(gettext_noop("this source is filled in %(brand)s itself"))

    @classmethod
    def add_data_types(cls, types: dict) -> None:
        """Data types of a module's own entries, added by that module (the diary, ADR-0098)."""
        cls.data_types.update(types)

    def fetch(self, credentials, request):
        raise SourceError(gettext_noop("this source is filled in %(brand)s itself"))

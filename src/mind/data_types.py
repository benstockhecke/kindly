"""The diary's data types in kindly's own source (ADR-0041, ADR-0098), added
to health.manual.ManualSource when the app starts."""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _


def data_types() -> dict:
    """The diary (ADR-0041): one data type per topic in the area
    "wellbeing", and the notes, which have no area and so can never be shared."""
    from django.utils.text import format_lazy

    from health.manual import DIARY_NOTE
    from sources.adapters import Capabilities, DataType

    from .topics import TOPICS, URGES

    types = {
        t.data_type: DataType(
            t.data_type,
            format_lazy("{}: {}", _("Diary"), t.name),
            Capabilities(manual_import=True),
            domains=(t.domain,),
        )
        for t in TOPICS.values()
    }
    types[URGES] = DataType(
        URGES, _("Diary: urges and self-harm"), Capabilities(manual_import=True), domains=("mind_urges",)
    )
    types[DIARY_NOTE] = DataType(DIARY_NOTE, _("Diary: notes"), Capabilities(manual_import=True))
    types["mind_practice"] = DataType(
        "mind_practice", _("Diary: mindfulness exercises"), Capabilities(manual_import=True), domains=("mind",)
    )  # ADR-0066
    return types

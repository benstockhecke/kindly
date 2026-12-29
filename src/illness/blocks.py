"""The module of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "illness",
            _("Acute complaints"),
            _(
                "When it has got you, for example with a cold: symptoms in four groups, body temperature, the "
                "course of the days, and when to see a doctor."
            ),
            "body",
            "thermometer",
            namespaces=("illness",),
            data=("body", "vitals"),
            shows=("loinc:8310-5",),  # the body temperature, if a device delivers it
            order=96,
            purpose=_("Noting symptoms and temperature for yourself and for the appointment; no diagnosis."),
        ),
    )

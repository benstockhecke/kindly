"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "headache",
            _("Headache diary"),
            _(
                "Each attack with start, duration, strength, kind, accompanying "
                "symptoms, acute medication and how it worked; days with acute "
                "medication per month."
            ),
            "body",
            "brain",
            namespaces=("headache",),
            requires=("meds",),
            data=("body", "sleep", "mind", "environment"),
            fed_by=(),  # what a source must bring to count as feeding it (request, 2026-12-13
            order=95,
            purpose=_("Noting attacks for yourself and for the appointment; no assessment, no forecast."),
        ),
    )

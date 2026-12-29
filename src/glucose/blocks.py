"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "glucose",
            _("Glucose course"),
            _("Your glucose from the sensor next to sleep, training and meals, the time in your own target range."),
            "heart",
            "droplet",
            namespaces=("glucose",),
            data=("glucose", "sleep", "training", "nutrition"),
            fed_by=("glucose",),  # what a source must bring to count as feeding it (request, 2026-12-13
            order=97,
            purpose=_(
                "Showing the glucose course next to your other values; no advice on insulin, no warnings, no forecasts."
            ),
        ),
    )

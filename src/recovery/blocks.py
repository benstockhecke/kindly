"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "recovery",
            _("Recovery plan"),
            _("Use and cravings in a short entry, your own plan for risky moments, a report for your counselling."),
            "consumption",
            "life-buoy",
            namespaces=("recovery",),
            requires=("diary",),
            data=(),  # its pages show what the person notes, nothing from a source
            order=490,
            purpose=_("Together with a counselling service: noting and planning; no forecast."),
        ),
    )

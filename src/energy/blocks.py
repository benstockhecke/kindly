"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "energy",
            _("Energy in view"),
            _(
                "Daily strain from steps and pulse next to your energy, an own "
                "heart rate limit with the time above it, the days after big "
                "strain."
            ),
            "body",
            "activity",
            namespaces=("energy",),
            requires=("diary",),
            data=("activity", "vitals", "mind"),
            order=96,
            purpose=_("Seeing strain and energy side by side; the limit comes from you or your doctor."),
        ),
    )

"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "alcohol",
            _("Drinks"),
            _(
                "Drinks in standard glasses with the grams of alcohol, your nights next to "
                "them, the self-experiment “four weeks without”."
            ),
            "consumption",
            "wine",
            url_names=("consumption:alcohol",),
            data=("consumption", "sleep", "vitals"),
            fed_by=("consumption",),  # only a source that brings it (request, 2026-12-13
            order=480,
            purpose=_("Noting what you drink and seeing it next to your own values; no rating."),
        ),
        Module(
            "smokefree",
            _("Smoke-free"),
            _("Your stop date, cravings in a short entry, how resting heart rate, HRV and sleep develop since."),
            "consumption",
            "leaf",
            url_names=("consumption:smokefree",),
            data=("consumption", "vitals", "sleep"),
            fed_by=("consumption",),  # only a source that brings it (request, 2026-12-13
            order=485,
            purpose=_("Noting the stop and cravings and seeing your own course since; no counter, no pressure."),
        ),
    )

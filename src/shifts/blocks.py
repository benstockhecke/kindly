"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "shifts",
            _("Shift plan"),
            _(
                "Early, late, night or off per day, from a rotation or your calendar; "
                "sleep and daylight per kind of shift."
            ),
            "organise",
            "calendar",
            namespaces=("shifts",),
            data=("sleep", "stress", "environment"),
            fed_by=(),  # what a source must bring to count as feeding it (request, 2026-12-13
            order=475,
            purpose=_("Noting your shifts so that your own values can be seen per kind of shift."),
        ),
    )

"""The modules of this app (ADR-0058, ADR-0098)."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "focus",
            _("Today at a glance"),
            _(
                "Appointments, tasks and medication times of the day on one page; "
                "medication times next to sleep, pulse and mood over two weeks."
            ),
            "organise",
            "list-checks",
            namespaces=("focus",),
            requires=("meds", "diary"),
            data=("stress", "sleep", "vitals", "mind"),
            order=470,
            purpose=_("Seeing the day in one place and noting it; no rating of a medication."),
        ),
    )

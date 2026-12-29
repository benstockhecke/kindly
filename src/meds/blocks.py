"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "meds",
            _("Medications"),
            _("Your medications and supplements, intake with or without reminders, side effects."),
            "medication",
            "pill",
            namespaces=("meds",),
            order=190,
        ),
    )

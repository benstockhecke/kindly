"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "questionnaires",
            _("Questionnaires"),
            _("PHQ-9 and GAD-7 at intervals, as therapists use them; in women's health also EPDS and MRS."),
            "psyche",
            "clipboard-list",
            namespaces=("questionnaires",),
            order=60,
        ),
    )

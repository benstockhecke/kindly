"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "plan",
            _("Tasks"),
            _(
                "Tasks to practise, values to measure for a while, questionnaires at "
                "intervals; also suggested by your therapist or doctor."
            ),
            "medication",
            "list-checks",
            namespaces=("careplan",),
            order=200,
        ),
    )

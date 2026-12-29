"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import ANY, Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "goals",
            _("Goals"),
            _("A target for a value and how fast you are getting there."),
            "insight",
            "target",
            namespaces=("goals",),
            data=(ANY,),
            order=300,
        ),
    )

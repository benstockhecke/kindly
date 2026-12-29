"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import ANY, Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "analysis",
            _("Analyses"),
            _("Connections, trends, patterns and your own charts."),
            "insight",
            "chart-spline",
            namespaces=("analysis",),  # in both views since request, 2026-12-12 (ADR-0169): analyses for everyone
            data=(ANY,),
            order=310,
        ),
    )

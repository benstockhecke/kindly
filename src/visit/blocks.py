"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "visit",
            _("Report for appointments"),
            _("One page for your appointment: values, medications, your questions."),
            "organise",
            "notebook-pen",
            url_names=("visit:report",),
            order=220,
        ),
        Module(
            "emergency",
            _("Emergency card"),
            _("Allergies, illnesses, medications and whom to call, for your wallet."),
            "organise",
            "siren",
            url_names=("visit:emergency",),
            order=230,
        ),
    )

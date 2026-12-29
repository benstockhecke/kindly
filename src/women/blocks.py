"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "cycle",
            _("Cycle"),
            _("Period, symptoms, an estimate of the next period."),
            "women",
            "droplet",
            namespaces=("women",),
            order=100,
        ),
        Module(
            "fertility",
            _("Wish for a child"),
            _("Basal temperature and ovulation tests with your cycle."),
            "women",
            "heart",
            namespaces=("women",),
            requires=("cycle",),
            order=110,
        ),
        Module(
            "pregnancy",
            _("Pregnancy"),
            _("Week of pregnancy, the usual checkups into the calendar."),
            "women",
            "baby",
            namespaces=("women",),
            order=120,
        ),
        Module(
            "postpartum",
            _("After the birth"),
            _("The weeks after the birth, with the EPDS for your mood."),
            "women",
            "baby",
            namespaces=("women",),
            order=130,
        ),
        Module(
            "menopause",
            _("Menopause complaints"),
            _("Hot flushes and night sweats, the other complaints of the menopause, their link with sleep."),
            "women",
            "thermometer",
            namespaces=("women",),
            order=140,
        ),
    )

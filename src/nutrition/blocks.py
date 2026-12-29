"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "nutrition",
            _("Nutrition"),
            _("Meals from the food diary, energy balance and weight."),
            "activity",
            "utensils",
            url_names=("health:meals", "analysis:energy", "analysis:energy_tab"),
            data=("nutrition",),
            order=280,
        ),
    )

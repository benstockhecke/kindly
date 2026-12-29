"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "lab",
            _("Laboratory values"),
            _("Enter laboratory values or take them over from a report."),
            "medication",
            "test-tube",
            url_names=("health:lab", "health:lab_new", "health:lab_edit", "health:lab_delete"),
            order=210,
        ),
        Module(
            "sleep",
            _("Sleep"),
            _("Nights from your watch: duration, phases, sleep score."),
            "activity",
            "moon",
            url_names=("health:nights", "health:night"),
            data=("sleep",),
            order=240,
        ),
        Module(
            "cpap",
            _("CPAP"),
            _("Mask times and values of your CPAP device with your nights, the usage report for the sleep lab."),
            "activity",
            "wind",
            url_names=("health:nights", "health:night"),
            data=("breathing",),
            order=250,
        ),
        Module(
            "training",
            _("Training"),
            _("Trainings from all sources, training load (fitness, fatigue, form), training plans to Hevy."),
            "activity",
            "dumbbell",
            url_names=("health:trainings",),
            data=("training",),
            order=270,
        ),
        Module(
            "habits",
            _("Habits"),
            _(
                "Your habits from Habitify: what you kept, skipped or missed each day, "
                "and on how many of the last 30 days."
            ),
            "activity",
            "check",
            url_names=("health:habits",),
            data=("habits",),
            order=290,
        ),
    )

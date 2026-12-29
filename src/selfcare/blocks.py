"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    add_modules(
        Module(
            "bloodpressure",
            _("Blood pressure"),
            _(
                "Measuring at home as the guidelines advise: a week of mornings "
                "and evenings, the average, a report for the doctor."
            ),
            "heart",
            "heart-pulse",
            url_names=("selfcare:pressure",),
            order=150,
        ),
        # Men's health was split (ADR-0070): the key "men" stays for the prostate.
        Module(
            "men",
            _("Prostate"),
            _("Getting up at night to pass water, complaints of the bladder and the prostate, noted for yourself."),
            "men",
            "user",
            url_names=("selfcare:men",),
            order=160,
        ),
        Module(
            "sexuality",
            _("Sexuality"),
            _("Desire and erection, noted only for yourself."),
            "men",
            "heart",
            url_names=("selfcare:men",),
            order=170,
        ),
        Module(
            "checkups",
            _("Check-up calendar"),
            _("The check-ups your health insurance pays for at your age, when each is due, into your calendar."),
            "organise",
            "stethoscope",
            url_names=("selfcare:checkups", "selfcare:checkup_calendar"),
            order=180,
        ),
        Module(
            "sleepcare",
            _("Sleep diary"),
            _("A sleep diary, how much of your time in bed you sleep, and proven sleep habits to try."),
            "activity",
            "moon",
            url_names=("selfcare:sleep",),
            order=260,
        ),
    )

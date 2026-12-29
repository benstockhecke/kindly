from django.apps import AppConfig


class QuestionnairesConfig(AppConfig):
    name = "questionnaires"
    verbose_name = "Questionnaires"

    def ready(self) -> None:
        from django.urls import reverse
        from django.utils.translation import gettext as _
        from django.utils.translation import gettext_lazy

        from reminders.kinds import Kind, register

        from . import (
            blocks,
            journal,
            mappers,  # noqa: F401  (registers the mappers)
        )
        from .instruments import INSTRUMENTS
        from .service import due

        def parts(reminder):
            key, _sep, days = reminder.ref.partition(":")
            return INSTRUMENTS.get(key), int(days) if days.isdigit() else 14

        def title(reminder):
            instrument, _days = parts(reminder)
            return _("Fill in the questionnaire %(name)s") % {"name": instrument.name if instrument else "–"}

        def url(reminder):
            instrument, _days = parts(reminder)
            return (
                reverse("questionnaires:fill", args=[instrument.key]) if instrument else reverse("questionnaires:index")
            )

        def done(reminder, day, time):
            instrument, days = parts(reminder)
            return instrument is None or not due(reminder.subject_id, instrument.key, days)

        blocks.register()  # its modules (ADR-0098)
        journal.register()  # its line in "My entries"
        register(Kind("questionnaire", gettext_lazy("Questionnaire"), title, url, done))

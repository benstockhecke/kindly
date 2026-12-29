from django.apps import AppConfig


class FocusConfig(AppConfig):
    """Everyday life and focus (Zielgruppen Z6, ADR-0128): the day from calendar and tasks on one page, medication
    times next to sleep, pulse and mood."""

    name = "focus"
    verbose_name = "Focus"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from . import blocks

        blocks.register()
        from visit.kinds import ReportKind, add

        from .service import report_part

        add(
            ReportKind(
                "psychiatry",
                _("Report for psychiatry"),
                _("Medication times next to sleep, resting heart rate and mood, without any rating."),
                modules=("focus",),
                values=(
                    "loinc:93832-4",
                    "loinc:40443-4",
                    "kindly:mind.mood",
                    "kindly:mind.energy",
                    "kindly:tasks.done",
                ),
                sections=("questions", "meds", "values", "questionnaires"),
                days=30,
                instruments=("asrs", "phq9", "gad7"),
                extra=(("focus", "focus/_report.html", report_part),),
            )
        )

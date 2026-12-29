from django.apps import AppConfig


class EnergyConfig(AppConfig):
    """Dividing one's energy (Zielgruppen Z7, ADR-0129): daily strain next to how exhausted one feels."""

    name = "energy"
    verbose_name = "Energy"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from . import blocks

        blocks.register()
        from core.contributions import circumstances

        from .service import circumstances as now

        circumstances.add("energy", now)
        from visit.kinds import ReportKind, add

        from .service import report_part

        add(
            ReportKind(
                "pacing",
                _("Report for the GP: a week of strain"),
                _("Daily strain from steps and pulse next to energy and mood, and the days after big strain."),
                modules=("energy",),
                values=("loinc:41950-7", "loinc:40443-4", "kindly:mind.energy", "kindly:mind.mood", "loinc:93832-4"),
                sections=("questions", "values", "meds"),
                days=14,
                extra=(("energy", "energy/_report.html", report_part),),
            )
        )

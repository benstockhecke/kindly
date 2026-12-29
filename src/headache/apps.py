from django.apps import AppConfig


class HeadacheConfig(AppConfig):
    """Headaches (Zielgruppen Z3, ADR-0125): a diary per attack, days with acute medication per month."""

    name = "headache"
    verbose_name = "Headache"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from health.manual import ManualSource
        from sources.adapters import Capabilities, DataType

        from . import blocks, mappers  # noqa: F401  (mappers registers itself)

        blocks.register()
        ManualSource.add_data_types(
            {
                mappers.DATA_TYPE: DataType(
                    mappers.DATA_TYPE, _("Headache diary"), Capabilities(manual_import=True), domains=("body",)
                ),
            }
        )
        # the report for neurology (Zielgruppen Z0.5, Z3)
        from visit.kinds import ReportKind, add

        from .service import report_part

        add(
            ReportKind(
                "neurology",
                _("Report for neurology"),
                _("Attacks, days with acute medication per month and sleep, cycle and stress around them."),
                modules=("headache",),
                values=(
                    "kindly:headache.strength",
                    "kindly:headache.hours",
                    "loinc:93832-4",
                    "kindly:mind.stress_day",
                    "kindly:mind.mood",
                ),
                sections=("questions", "values", "meds", "questionnaires"),
                days=90,
                instruments=("hit6", "midas"),  # only behind KINDLY_LICENSED_QUESTIONNAIRES (ADR-0134)
                extra=(("headache", "headache/_report.html", report_part),),
            )
        )

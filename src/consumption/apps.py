from django.apps import AppConfig


class ConsumptionConfig(AppConfig):
    """Alcohol and tobacco (Zielgruppen Z2, Z8; ADR-0124): the area "consumption" ("Genussmittel")."""

    name = "consumption"
    verbose_name = "Consumption"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from health.manual import ManualSource
        from sources.adapters import Capabilities, DataType

        from . import blocks, mappers  # noqa: F401  (mappers registers itself)

        blocks.register()
        # the report for counselling: drinks per week next to the nights (Zielgruppen Z0.5, Z2)
        from visit.kinds import ReportKind, add

        from .report import weeks

        add(
            ReportKind(
                "counselling",
                _("Report for counselling"),
                _("Drinks per week, the nights after and cravings."),
                modules=("alcohol", "recovery"),
                values=(
                    "kindly:alcohol.grams",
                    "loinc:93832-4",
                    "loinc:40443-4",
                    "kindly:hrv.night_rmssd",
                    "kindly:mind.urge_substance",
                    "kindly:mind.mood",
                ),
                sections=("questions", "values", "meds"),
                days=30,
                extra=(("consumption", "consumption/_report.html", weeks),),
            )
        )
        # one data type per area, so that sharing "consumption" shares exactly these entries (ADR-0039)
        ManualSource.add_data_types(
            {
                mappers.DATA_TYPE: DataType(
                    mappers.DATA_TYPE,
                    _("Drinks of the day"),
                    Capabilities(manual_import=True),
                    domains=("consumption",),
                ),
                mappers.SMOKING_TYPE: DataType(
                    mappers.SMOKING_TYPE,
                    _("Smoke-free: stop date and cravings"),
                    Capabilities(manual_import=True),
                    domains=("consumption",),
                ),
            }
        )

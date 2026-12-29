from django.apps import AppConfig


class GlucoseConfig(AppConfig):
    """Glucose next to sleep, training and meals (Zielgruppen Z11, ADR-0133): behind KINDLY_GLUCOSE, off."""

    name = "glucose"
    verbose_name = "Glucose"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from core.modules import MODULE_SWITCHES, PACKAGE_SWITCHES
        from health.manual import ManualSource
        from sources.adapters import Capabilities, DataType

        from . import blocks, service  # noqa: F401  (service registers the mapper of the target range)

        blocks.register()
        MODULE_SWITCHES["glucose"] = PACKAGE_SWITCHES["glucose"] = (
            "glucose"  # the medical part (core.medical, ADR-0145)
        )
        ManualSource.add_data_types(
            {
                service.TARGET_TYPE: DataType(
                    service.TARGET_TYPE,
                    _("Own glucose target range"),
                    Capabilities(manual_import=True),
                    domains=("glucose",),
                ),
            }
        )
        from visit.kinds import ReportKind, add

        add(
            ReportKind(
                "diabetology",
                _("Report for diabetology"),
                _("Glucose with the time in your own target range, next to sleep, training and meals."),
                modules=("glucose",),
                values=("loinc:93832-4", "kindly:training.duration", "kindly:nutrition.energy"),  # glucose: own table
                sections=("questions", "values", "meds", "lab"),
                days=14,
                extra=(("glucose", "glucose/_report.html", service.report_part),),
            )
        )

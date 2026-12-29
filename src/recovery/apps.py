from django.apps import AppConfig


class RecoveryConfig(AppConfig):
    """Recovery together with a counselling service (Zielgruppen Z10, ADR-0132): behind KINDLY_RECOVERY, off."""

    name = "recovery"
    verbose_name = "Recovery"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from core.modules import MODULE_SWITCHES, PACKAGE_SWITCHES
        from health.manual import ManualSource
        from sources.adapters import Capabilities, DataType

        from . import blocks, mappers  # noqa: F401  (mappers registers itself)

        blocks.register()
        MODULE_SWITCHES["recovery"] = PACKAGE_SWITCHES["recovery"] = (
            "recovery"  # the medical part (core.medical, ADR-0145)
        )
        # the condition "only with addiction counselling" is registered by sharing, which knows the shares
        ManualSource.add_data_types(
            {
                mappers.DATA_TYPE: DataType(
                    mappers.DATA_TYPE, _("Use of the day"), Capabilities(manual_import=True), domains=("consumption",)
                ),
            }
        )

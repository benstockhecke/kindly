from django.apps import AppConfig


class MindConfig(AppConfig):
    name = "mind"
    verbose_name = "Diary and wellbeing"

    def ready(self) -> None:
        from core.contributions import sealers

        from .skills import seal_old_names

        sealers.add("mind_skills", seal_old_names)  # own skills' names (DA-14, ADR-0116)
        from core.modules import modules_changed
        from health.manual import ManualSource

        from . import (
            blocks,
            data_types,
            export,
            journal,
            mappers,  # noqa: F401  (registers the mappers of the diary)
            reminders,
        )
        from .settings_store import follow_modules

        # What the diary adds to the layers below (ADR-0098).
        blocks.register()  # its modules
        export.register()  # its sections of the data export
        ManualSource.add_data_types(data_types.data_types())  # its data types in kindly's own source
        reminders.register_kind()  # "How are you?" (before the own reminders)
        journal.register()  # its lines in "My entries"
        modules_changed.add("mind", follow_modules)  # topics follow the modules
        _defined_parts()


def _defined_parts() -> None:
    """What an entry block by definition adds below (ADR-0143): its values in the catalogue (health) and, when its
    entries belong to the mind, its place in that area of sharing."""
    from core.modules import SHARE_AREAS
    from health.catalog import CATALOG, C

    from .topics import MAXIMUM, defined

    codes = {entry["code"] for entry in CATALOG}
    for topic in defined():
        for q in topic.questions:
            if q.concept not in codes:
                CATALOG.append(
                    C(
                        q.concept,
                        q.label.forms["de"],
                        q.label.forms["en"],
                        "{score}",
                        domains=[topic.domain],
                        minimum=0,
                        maximum=MAXIMUM[q.kind],
                        decimals=0,
                    )
                )
                codes.add(q.concept)
        if topic.domain == "mind" and topic.key not in SHARE_AREAS["mind"]:
            SHARE_AREAS["mind"] = (*SHARE_AREAS["mind"], topic.key)

from django.apps import AppConfig
from django.db.models.signals import post_migrate


class SharingConfig(AppConfig):
    name = "sharing"
    verbose_name = "Sharing"

    def ready(self) -> None:
        from core import contributions
        from core.modules import modules_changed
        from core.usage import facts

        from . import conditions

        conditions.register()  # recovery only with addiction counselling (Zielgruppen Z10)
        from . import messages as message_service

        # the evening mail for "once a day" (ADR-0149)
        contributions.every_few_minutes.add("sharing.messages", message_service.send_daily)

        from .models import Share

        # the weekly sums of use (ADR-0122): whether the person shares something
        facts.add(
            "sharing.share", ("sharing", lambda s: Share.objects.filter(subject_id=s, revoked_at__isnull=True).exists())
        )

        from . import (
            export,
            signals,  # noqa: F401  (claims shares on sign-in)
        )
        from .domains import sync_data_type_domains
        from .scope import follow_modules
        from .views import people_names, session_notes

        export.register()  # its sections of the data export (ADR-0098)
        modules_changed.add("sharing", follow_modules)
        contributions.people_names.provide(people_names)
        contributions.session_notes.provide(session_notes)
        post_migrate.connect(sync_data_type_domains, sender=self, dispatch_uid="kindly-data-type-domains")

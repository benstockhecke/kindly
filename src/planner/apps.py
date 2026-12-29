from django.apps import AppConfig


class PlannerConfig(AppConfig):
    name = "planner"
    verbose_name = "Calendar"

    def ready(self) -> None:
        from django.db.models.signals import post_delete, post_save

        from core.jobs import SOON, Kind, register

        from . import export, mirror
        from .models import PlanEntry

        export.register()  # its sections of the data export (ADR-0098)

        # kindly's calendar in a Google or Outlook calendar the person connected for writing (ADR-0140):
        # whoever changes an entry (the calendar page, the assistant, a topic) marks it due; the worker writes.
        def changed(sender, instance, **kwargs):
            mirror.mark(instance.subject_id)

        post_save.connect(changed, sender=PlanEntry, weak=False, dispatch_uid="planner.mirror.save")
        post_delete.connect(changed, sender=PlanEntry, weak=False, dispatch_uid="planner.mirror.delete")
        register(Kind("planner.mirror", SOON, mirror.due, lambda ref, subject_id: mirror.push(int(ref), subject_id)))

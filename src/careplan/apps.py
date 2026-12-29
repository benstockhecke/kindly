from django.apps import AppConfig


class CareplanConfig(AppConfig):
    name = "careplan"
    verbose_name = "Plan"

    def ready(self) -> None:
        from django.urls import reverse
        from django.utils.translation import gettext_lazy as _

        from reminders.kinds import Kind, register

        from . import blocks

        blocks.register()  # its modules (ADR-0098)
        from . import export

        export.register()  # its section of the data export
        register(Kind("task", _("Task of the plan"), _title, lambda r: reverse("careplan:index"), _done, on_done=_tick))


def _task(reminder):
    import uuid

    from .models import Task

    try:
        return Task.objects.filter(subject_id=reminder.subject_id, uid=uuid.UUID(reminder.ref)).first()
    except ValueError:
        return None


def _title(reminder):
    from .service import title

    task = _task(reminder)
    return title(task) if task else "–"


def _done(reminder, day, time):
    from .models import MEASURE

    task = _task(reminder)
    if task is None:
        return True
    if day.isoformat() in task.done_days:
        return True
    if task.kind == MEASURE:
        from health.models import Observation

        return Observation.objects.filter(
            subject_id=task.subject_id, concept_id=task.spec.get("concept"), day=day
        ).exists()
    return False


def _tick(reminder, day, time):
    from .service import tick

    task = _task(reminder)
    if task is not None:
        tick(task, day)

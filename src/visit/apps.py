from django.apps import AppConfig


class VisitConfig(AppConfig):
    name = "visit"
    verbose_name = "Appointments and emergency"

    def ready(self) -> None:
        from core.contributions import folder_tiles
        from core.usage import facts

        from .models import VisitNote

        # the weekly sums of use (ADR-0122): a note for the report counts as using the report
        facts.add("visit.note", ("sharing", lambda s: VisitNote.objects.filter(subject_id=s).exists()))

        from . import blocks, export
        from .views import tiles

        blocks.register()  # its modules (ADR-0098)
        export.register()  # its sections of the data export
        report, card = tiles()
        folder_tiles.add("visit_report", report, order=50)
        folder_tiles.add("emergency_card", card, order=60)
        # A deleted contact leaves the emergency card too (DA-20, ADR-0114).
        from django.db.models.signals import post_delete

        from contacts.models import Contact

        post_delete.connect(_contact_gone, sender=Contact, dispatch_uid="visit-contact-gone")


def _contact_gone(sender, instance, **kwargs) -> None:
    from .models import EmergencyCard

    card = EmergencyCard.objects.filter(subject_id=instance.subject_id).first()
    if card is not None and instance.pk in card.contacts:
        card.contacts = [c for c in card.contacts if c != instance.pk]
        card.save(update_fields=["contacts", "updated_at"])

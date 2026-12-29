from django.db import models


class VisitNote(models.Model):
    """The questions a person collects for their next appointment (ADR-0052),
    encrypted; one per person."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    box = models.JSONField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "visit_note"


class EmergencyCard(models.Model):
    """The emergency card (ADR-0052): what helpers need to know, encrypted;
    the medications and contacts come from their own places."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    box = models.JSONField()
    contacts = models.JSONField(default=list)  # ids of address book entries
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "visit_emergency_card"

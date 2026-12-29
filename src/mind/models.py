from django.db import models


class MindSettings(models.Model):
    """The person's diary settings (ADR-0042): chosen topics, the limits of
    their tension zones, their own skills per zone, and the crisis plan
    (encrypted, core.notes). Never shared."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    topics = models.JSONField(default=list)  # keys of switched-on topics
    zones = models.JSONField(default=dict)  # {"mid": 40, "high": 70}
    skills = models.JSONField(default=list)  # [{"key", "name", "zone"}]
    crisis = models.JSONField(default=dict)  # encrypted box, see core.notes
    # The plan for risky moments of recovery (Zielgruppen Z10, ADR-0132): encrypted like the crisis plan.
    relapse = models.JSONField(default=dict, blank=True, db_default=models.Value({}, models.JSONField()))
    early_hints = models.BooleanField(default=False, db_default=False)  # ADR-0054, ADR-0106: hints from one's own data
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "mind_settings"

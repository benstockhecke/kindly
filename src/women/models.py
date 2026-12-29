from django.db import models
from django.utils.translation import gettext_lazy as _

PHASES = [
    ("cycle", _("Cycle")),
    ("trying", _("Wish for a child")),
    ("pregnant", _("Pregnancy")),
    ("postpartum", _("After the birth")),
    ("menopause", _("Menopause")),
]


class WomenSettings(models.Model):
    """The phase of life and its dates (ADR-0053), encrypted: whether someone
    is pregnant is among the most sensitive facts there are."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    box = models.JSONField()  # {"phase", "due", "birth"}
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "women_settings"

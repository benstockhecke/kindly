"""
The person's start page (ADR-0024): which widgets, where and how large, as
JSON (home/widgets.py checks it). Holds choices (codes of values, ids of
tabs), never values; still the person's data, under Row-Level Security.
"""

from django.db import models


class HomeLayout(models.Model):
    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    widgets = models.JSONField(default=list)
    # The "What's new" widget was put on this page once (ADR-0079).
    news_added = models.BooleanField(default=False, db_default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "home_layout"

"""
What the server keeps for using kindly without a network (ADR-0163). Nothing of the person's health data: the
device holds those, encrypted with its own key, which the server never sees.
"""

from __future__ import annotations

from django.db import models


class OfflineDevice(models.Model):
    """A device on which the person set up offline use. Removed here, the device deletes everything at its next
    contact."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    device = models.UUIDField()  # made by the device; says nothing about it
    label = models.CharField(max_length=80, blank=True)  # "iPhone, Safari": the browser's own words, shortened
    created_at = models.DateTimeField(auto_now_add=True)
    seen_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "offline_device"
        ordering = ["-seen_at"]
        constraints = [models.UniqueConstraint(fields=["subject", "device"], name="offline_device_once")]


class OnceKey(models.Model):
    """An entry made without a network that the server took: sent again (the answer got lost), it is not taken
    twice. Kept a month, then the device does not send it any more anyway (14 days)."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    key = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "offline_once"
        constraints = [models.UniqueConstraint(fields=["subject", "key"], name="offline_once_key")]

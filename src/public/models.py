"""
The waiting list of the public pages (Zielgruppen Z0.4, ADR-0122), in the accounts database: an email
address with the topic it came from, confirmed by a link (double opt-in). Not confirmed within a week, it is
deleted; confirmed, after a year or when the person leaves the list (link in every mail).
"""

import secrets

from django.db import models


def _token() -> str:
    return secrets.token_urlsafe(24)


class WaitlistEntry(models.Model):
    email = models.EmailField()
    topic = models.CharField(max_length=40, blank=True, default="")
    token = models.CharField(max_length=40, unique=True, default=_token, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "public_waitlist"
        constraints = [models.UniqueConstraint(fields=["email", "topic"], name="public_waitlist_once")]

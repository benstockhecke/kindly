"""
The assistant (ADR-0083): a well-read friend in a chat, with the person's own
API key, the data the person allows, and a memory it keeps itself.

Everything written by the person or the model is encrypted with the note
key (core/notes.py, ADR-0041): the web process shows it, the assistant
process sends it to the provider; the database, its backups and the
administration never see it in plain text.
"""

from __future__ import annotations

import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

CONSENT_VERSION = "2026-12-08"  # of the consent text on the settings page (ADR-0103); a new one asks again


class AssistantSettings(models.Model):
    ANTHROPIC, OPENAI = "anthropic", "openai"
    PROVIDERS = ((ANTHROPIC, "Anthropic (Claude)"), (OPENAI, "OpenAI (ChatGPT)"))

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    provider = models.CharField(max_length=20, default=ANTHROPIC)
    model = models.CharField(max_length=80, blank=True, default="")  # empty: kindly's default
    effort = models.CharField(max_length=10, blank=True, default="", db_default="")  # depth of thought; empty: default
    # The data areas the assistant may read (assistant/data.py), chosen by the person.
    areas = models.JSONField(default=list)
    proactive = models.BooleanField(default=False, db_default=False)  # at most one remark a day; off at first
    # Which calendars the assistant may read and write (request, 2026-12-16: "Ich will einstellen können in welchem
    # Kalender er lesen und in welchem schreiben darf"), by planner.external's calendar keys: {"read": [...],
    # "write": [...]}; never more than kindly itself may (assistant/calendars.py). Empty: none.
    calendars = models.JSONField(default=dict, blank=True, db_default=models.Value({}, models.JSONField()))
    # The person's own general instructions for the assistant (request, 2026-12-12: "einen allgemeinen preprompt"),
    # {"text"} encrypted with the note key (assistant/service.instructions_of); a wish, never above kindly's rules
    instructions = models.JSONField(default=dict, blank=True, db_default=models.Value({}, models.JSONField()))
    # The morning analysis (ADR-0172, assistant/morning.py): {"on", "when": "wake"|"time", "time": "HH:MM",
    # "horizons": [...], "language"}; the assistant process sees the settings of those who switched it on
    morning = models.JSONField(default=dict, blank=True, db_default=models.Value({}, models.JSONField()))
    # ADR-0103: explicit consent to sending data to the provider in the USA (Art. 9 (2) a and 49 (1) a GDPR),
    # with the version of the text; nothing is sent before it.
    consent_version = models.CharField(max_length=20, blank=True, default="", db_default="")
    consent_at = models.DateTimeField(null=True, blank=True)
    # The API key, encrypted for the assistant process only (sources/crypto.py, HPKE):
    # the web process can store it but never read it back.
    key_id = models.CharField(max_length=64, blank=True, default="")
    ciphertext = models.BinaryField(null=True)
    key_hint = models.CharField(max_length=8, blank=True, default="")  # last characters, to recognise it
    key_status = models.CharField(max_length=20, blank=True, default="")  # "", "ok", "rejected"
    key_set = models.BooleanField(default=False)  # the web process may not read the ciphertext itself
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assistant_settings"

    @classmethod
    def for_web(cls):
        """Without the ciphertext, which the web process may not read (grants_data.sql)."""
        return cls.objects.defer("ciphertext")


class Message(models.Model):
    """One message of the chat. An answer of the assistant starts as
    "pending"; the assistant process takes it, streams the text into it
    ("running") and finishes it ("done" or "error")."""

    USER, ASSISTANT, NOTICE = "user", "assistant", "notice"
    PENDING, RUNNING, DONE, ERROR = "pending", "running", "done", "error"

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    role = models.CharField(max_length=12, choices=[(r, r) for r in (USER, ASSISTANT, NOTICE)])
    kind = models.CharField(max_length=12, blank=True, default="")  # "nudge": a remark of its own; "crisis"
    status = models.CharField(max_length=12, default=DONE, choices=[(s, s) for s in (PENDING, RUNNING, DONE, ERROR)])
    # {"text", "page": {"path", "title"}, "sources": [...], "proposal": {...}, "sent": [...]}, encrypted
    box = models.JSONField(default=dict)
    error = models.CharField(max_length=40, blank=True, default="")
    seen = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assistant_message"
        indexes = [
            models.Index(fields=["subject", "created_at"]),
            models.Index(fields=["status"]),
            # chats older than 90 days are deleted over all persons (DA-21)
            models.Index(fields=["created_at"], name="assistant_message_created"),
        ]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=["user", "assistant", "notice"]), name="assistant_message_role"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "running", "done", "error"]), name="assistant_message_status"
            ),
        ]


class Memory(models.Model):
    """Something the assistant keeps about the person; the person sees,
    changes and deletes it on the settings page. Two origins (ADR-0087):
    "person" is written only from the person's own words, "data" is an
    insight checked against the person's values."""

    PERSON, DATA = "person", "data"

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    box = models.JSONField(default=dict)  # {"text", "codes", "days"}, encrypted
    origin = models.CharField(max_length=10, default=PERSON, db_default=PERSON)
    checked_at = models.DateTimeField(null=True, blank=True)  # an insight: when the values confirmed it
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assistant_memory"


class Knowledge(models.Model):
    """Shared research knowledge (ADR-0087): one descriptive statement with
    the study it rests on, checked against the study's record in PubMed,
    Crossref or the guideline's page. Nothing about any person, so it is
    shared by everyone and has no row-level security."""

    STUDY, REVIEW, META, GUIDELINE = "study", "review", "meta", "guideline"
    EVIDENCE = (
        (META, _("meta-analysis")),
        (REVIEW, _("systematic review")),
        (GUIDELINE, _("guideline")),
        (STUDY, _("study")),
    )
    VALID, REMOVED = "valid", "removed"
    PUBMED, NICE = "pubmed", "nice"

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    claim = models.TextField()
    claim_hash = models.CharField(max_length=64)
    topic = models.CharField(max_length=120, blank=True, default="")
    evidence = models.CharField(max_length=12, choices=EVIDENCE, default=STUDY)
    source_kind = models.CharField(max_length=12)  # "doi", "pmid", "nice"
    source_id = models.CharField(max_length=200)
    # Where the record was checked: PubMed or NICE. Empty for entries from before ADR-0101, which may
    # have come from Crossref; they are not used until checked again.
    registry = models.CharField(max_length=12, blank=True, default="", db_default="")
    title = models.TextField(blank=True, default="")
    journal = models.CharField(max_length=300, blank=True, default="")
    year = models.IntegerField(null=True, blank=True)
    abstract = models.TextField(blank=True, default="")
    url = models.URLField(max_length=500)
    status = models.CharField(max_length=10, default=VALID)
    # Used only when research with a second, different API key found its publication again, or when
    # the administration approved it (ADR-0101). seen_by holds short hashes of the keys, not people.
    sightings = models.IntegerField(default=1, db_default=1)
    seen_by = models.CharField(max_length=80, blank=True, default="", db_default="")
    approved = models.BooleanField(default=False, db_default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    uses = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_at = models.DateTimeField()

    class Meta:
        db_table = "assistant_knowledge"
        constraints = [models.UniqueConstraint(fields=["source_id", "claim_hash"], name="knowledge_unique_claim")]
        indexes = [models.Index(fields=["status", "checked_at"])]


class AdvisorLog(models.Model):
    """What an outside advisor asked kindly and what came of it (ADR-0191): the time advisor's checks of a plan
    with kindly's verdict (ok, concerns, veto), its questions, and the person's decision. The person sees it in the
    assistant's settings; what was asked and answered is encrypted (``box``)."""

    TOOLS = ("guidance", "check", "ask", "decision")
    VERDICTS = ("", "ok", "concerns", "veto")
    DECISIONS = ("", "followed", "overruled", "changed")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    tool = models.CharField(max_length=12)
    verdict = models.CharField(max_length=10, blank=True, default="")
    decision = models.CharField(max_length=12, blank=True, default="")
    box = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assistant_advisor_log"
        indexes = [models.Index(fields=["subject", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tool__in=["guidance", "check", "ask", "decision"]), name="advisor_log_tool"
            ),
            models.CheckConstraint(
                condition=models.Q(verdict__in=["", "ok", "concerns", "veto"]), name="advisor_log_verdict"
            ),
            models.CheckConstraint(
                condition=models.Q(decision__in=["", "followed", "overruled", "changed"]), name="advisor_log_decision"
            ),
        ]

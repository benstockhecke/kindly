"""
The pseudonym (ADR-0008).

A subject stands for one person in the data database. It is a random UUID,
not derived from the account; which account it belongs to is recorded only in
the accounts database (``User.subject_id``). Every table with health data
references a subject and is deleted with it (``DB_CASCADE``).

This module is also what makes Django send ``post_migrate`` for the core app
(apps without models get no signal), which applies the grants.
"""

import uuid

from django.db import models


class Subject(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "subject"

    def __str__(self) -> str:
        return "subject"


class PwnedRange(models.Model):
    """
    One range of the Pwned Passwords data (haveibeenpwned.com, CC BY 4.0):
    the hash suffixes of all breached passwords whose SHA-1 starts with
    ``prefix`` (5 hex characters). ``accounts.pwned`` explains the flow.

    No personal data: no subject, no account, no full hash. A row without
    ``fetched_at`` is a request for the worker.
    """

    prefix = models.CharField(max_length=5, primary_key=True)
    suffixes = models.TextField(blank=True, default="")  # newline-separated, upper-case hex
    requested_at = models.DateTimeField(null=True, blank=True)
    fetched_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "pwned_range"


class Job(models.Model):
    """
    One piece of work for the worker (ADR-0099). Each kind is registered by
    the app that does the work (core.jobs); the job only names the kind, the
    pseudonym and the id of the item in that app's own table, never health
    data. Done jobs are deleted; failed ones stay a day, so the same item is
    not tried again at once.
    """

    QUEUED, RUNNING, FAILED = "queued", "running", "failed"

    kind = models.CharField(max_length=40)
    ref = models.CharField(max_length=64)
    subject = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.DB_CASCADE, related_name="+")
    priority = models.SmallIntegerField(default=0)  # higher first
    due_at = models.DateTimeField()
    status = models.CharField(
        max_length=10, default=QUEUED, choices=[(QUEUED, QUEUED), (RUNNING, RUNNING), (FAILED, FAILED)]
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=100, blank=True, default="")  # the kind of error, never data
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "worker_job"
        constraints = [
            models.UniqueConstraint(fields=["kind", "ref"], name="worker_job_once"),
            models.CheckConstraint(
                condition=models.Q(status__in=["queued", "running", "failed"]), name="worker_job_status"
            ),
        ]
        indexes = [models.Index(fields=["status", "due_at"], name="worker_job_due")]


class ExportFile(models.Model):
    """
    A personal data export (Art. 20 GDPR), built by the worker (DA-01,
    ADR-0113): a ZIP with one JSON Lines file per section, encrypted with a
    random key per file, in chunks (``ExportChunk``). The key and the account
    part (from the accounts database, which the worker cannot reach) are
    stored encrypted with the key for notes when the person asks for it, so
    both the worker (to write) and the web process (to download) can open
    it. Deleted after ``KEEP`` days.
    """

    PENDING, RUNNING, DONE, FAILED = "pending", "running", "done", "failed"
    STATUSES = [(PENDING, PENDING), (RUNNING, RUNNING), (DONE, DONE), (FAILED, FAILED)]

    subject = models.ForeignKey(Subject, on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    key_box = models.JSONField()  # {"key"} encrypted with the key for notes
    account = models.BinaryField()  # nonce + the account part, encrypted with the file key
    size = models.BigIntegerField(default=0)
    chunks = models.IntegerField(default=0)
    error = models.CharField(max_length=100, blank=True, default="")  # the kind of error, never data
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "export_file"
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "running", "done", "failed"]), name="export_file_status"
            ),
        ]


class ExportChunk(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.DB_CASCADE, related_name="+")
    export = models.ForeignKey(ExportFile, on_delete=models.DB_CASCADE, related_name="+")
    seq = models.IntegerField()
    ciphertext = models.BinaryField()

    class Meta:
        db_table = "export_chunk"
        constraints = [models.UniqueConstraint(fields=["export", "seq"], name="export_chunk_seq")]


DEFAULT_ZONE = "Europe/Berlin"


class ProfileSettings(models.Model):
    """
    The person's settings that say something about their health or life,
    under the pseudonym (DA-16, ADR-0113, ADR-0116), not next to the email
    address in the accounts database. Without a row the defaults apply.

    ``time_zone``: the IANA zone the person lives in; reminders and "today"
    follow it (DA-19).
    """

    subject = models.OneToOneField(Subject, on_delete=models.DB_CASCADE, related_name="+")
    time_zone = models.CharField(max_length=64, default=DEFAULT_ZONE, db_default=DEFAULT_ZONE)
    # Moved here from the account (DA-16, ADR-0116): which packages and modules
    # someone uses ("depression", CPAP), women's health, the equations for body
    # fat and the year of birth say something about their health.
    modules = models.JSONField(default=list, blank=True, db_default=models.Value([], models.JSONField()))
    packages = models.JSONField(default=list, blank=True, db_default=models.Value([], models.JSONField()))
    womens_health = models.BooleanField(default=False, db_default=False)
    body_formula = models.CharField(max_length=10, blank=True, default="", db_default="")
    birth_year = models.SmallIntegerField(null=True, blank=True)

    class Meta:
        db_table = "profile_settings"


class UsageCount(models.Model):
    """How many accounts used something in a week (Zielgruppen Z0.2, ADR-0122): only the sum. No account,
    no pseudonym, no content, no third party; tests/test_usage.py checks that no column points to a person.

    ``metric``: "feature" (a function, ``key`` its module or area), "persons" (accounts counted that week),
    "source" (with at least one data source), "sharing" (with a share or a note for the report), "topic"
    (``key`` the package), "connection" and "source_attention" (connected to the source ``key``, needing attention;
    ADR-0151)."""

    week = models.DateField()  # the Monday
    metric = models.CharField(max_length=20)
    key = models.CharField(max_length=60, blank=True, default="")
    count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "usage_count"
        constraints = [models.UniqueConstraint(fields=["week", "metric", "key"], name="usage_count_once")]


class BlockState(models.Model):
    """The administration's catalogue (ADR-0143): which building blocks and themes are installed, and whether
    each is active, withdrawn or inactive. In the data database, without any person in it, so that the worker
    (which never reaches the accounts database) knows it too, e.g. before it sends a reminder. A block or theme
    without a row is not installed. Who changed what is in the change history of the administration."""

    KINDS = [("module", "building block"), ("theme", "theme")]
    STATES = [("active", "active"), ("withdrawn", "withdrawn"), ("inactive", "inactive")]

    kind = models.CharField(max_length=10, choices=KINDS)
    key = models.CharField(max_length=40)
    state = models.CharField(max_length=10, choices=STATES, default="active")
    version = models.PositiveIntegerField(default=1)  # the version of the contract installed
    installed_at = models.DateTimeField(auto_now_add=True)
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "block_state"
        constraints = [
            models.UniqueConstraint(fields=["kind", "key"], name="block_state_once"),
            models.CheckConstraint(condition=models.Q(kind__in=["module", "theme"]), name="block_state_kind"),
            models.CheckConstraint(
                condition=models.Q(state__in=["active", "withdrawn", "inactive"]), name="block_state_state"
            ),
        ]


class BlockAudience(models.Model):
    """A building block or theme given to groups of people only (ADR-0146): a trial before it is for everybody.
    Members of one of the groups (ids of ``accounts.PersonGroup``) get it as its state says; for everybody else it
    is off, as if not installed. Without a row it is for everybody; no groups: for nobody. Independent of the
    state, so that a block can be given to a trial group before it is installed. No person in it."""

    kind = models.CharField(max_length=10, choices=BlockState.KINDS)
    key = models.CharField(max_length=40)
    groups = models.JSONField(default=list, blank=True)
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "block_audience"
        constraints = [models.UniqueConstraint(fields=["kind", "key"], name="block_audience_once")]


class MedicalPart(models.Model):
    """The administration's decision about a part that would make kindly a medical device (ADR-0145, core.medical):
    on or off, for everybody or for members of groups (ids of ``accounts.PersonGroup``). Without a row the part
    follows the server's switch. No person in it."""

    key = models.CharField(max_length=60, unique=True)
    on = models.BooleanField(default=True)
    everyone = models.BooleanField(default=True)
    groups = models.JSONField(default=list, blank=True)
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "medical_part"


class GroupMembership(models.Model):
    """A person's groups under the pseudonym (ADR-0145): the copy of ``accounts.PersonGroup.members`` that the
    worker can read (it never reaches the accounts database), e.g. whether the assistant may recommend for this
    person. Only the person's own rows (RLS); written by the administration in the person's context."""

    subject = models.ForeignKey(Subject, on_delete=models.DB_CASCADE, related_name="+")
    group_id = models.PositiveIntegerField()

    class Meta:
        db_table = "group_membership"
        constraints = [models.UniqueConstraint(fields=["subject", "group_id"], name="group_membership_once")]


class OpsEvent(models.Model):
    """The operations log (ADR-0148): one line per synchronisation, background job, mail, request to the assistant's
    provider, error or slow page, to watch kindly's quality. Never a person, a pseudonym, an address or content:
    only what ran (``name``: a source and data type, a job kind, a page's name), how it ended, how long it took and
    the kind of error. Removed after ``KINDLY_OPS_LOG_DAYS``."""

    KINDS = ["sync", "verify", "upload", "job", "mail", "assistant", "error", "slow"]

    at = models.DateTimeField(auto_now_add=True, db_index=True)
    kind = models.CharField(max_length=12)
    name = models.CharField(max_length=80, blank=True, default="")
    status = models.CharField(max_length=12)  # ok, failed, later
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    count = models.PositiveIntegerField(null=True, blank=True)  # records, mails, tokens
    code = models.CharField(max_length=80, blank=True, default="")  # the kind of error, never its text

    class Meta:
        db_table = "ops_event"
        indexes = [models.Index(fields=["kind", "-at"], name="ops_event_kind")]

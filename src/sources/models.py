"""
Source connections, sync state and raw data (ADR-0005, ADR-0006).

All tables live in the data database (ADR-0008). Every table carries
``subject_id`` (the pseudonym, never the account) and is protected by
Row-Level Security (see the migrations). Foreign keys delete in the database
(``DB_CASCADE``): when a subject is deleted, PostgreSQL removes all of its
rows, including the ones the deleting process is not allowed to see.
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Value
from django.utils.translation import gettext_lazy as _

# Fetch intervals the administration may set (ADR-0027): not more often than
# every 15 minutes (sources limit requests), at least once a day.
MIN_SYNC_MINUTES = 15
MAX_SYNC_MINUTES = 1440


class SourceConnection(models.Model):
    class Status(models.TextChoices):
        # Credential stored, waiting for the worker to verify it.
        PENDING = "pending", _("being verified")
        ACTIVE = "active", _("connected")
        # Credential rejected, account changed or similar: the user must act.
        NEEDS_ATTENTION = "needs_attention", _("needs attention")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    source = models.CharField(max_length=50)
    # Account id at the source, set by the worker on first verification and
    # checked on every run afterwards.
    external_account_id = models.CharField(max_length=200, blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    # Short message for the user; never contains tokens or source data.
    status_detail = models.CharField(max_length=300, blank=True, default="")
    # How far back the initial import reaches (chosen when connecting).
    initial_depth_days = models.PositiveIntegerField(default=365)
    # Data types the person switched off (ADR-0030): not fetched or imported
    # any more; what is stored stays until the person deletes it.
    switched_off = models.JSONField(default=list, blank=True, db_default=Value([], models.JSONField()))
    # Settings of the person for this source, e.g. {"target": id} for task services (ADR-0091).
    options = models.JSONField(default=dict, blank=True, db_default=Value({}, models.JSONField()))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "source_connection"
        constraints = [
            models.UniqueConstraint(fields=["subject", "source"], name="one_connection_per_source"),
            # Target of the composite foreign keys that keep subject_id consistent.
            models.UniqueConstraint(fields=["id", "subject"], name="source_connection_id_subject"),
        ]

    def __str__(self) -> str:
        return f"{self.source} ({self.get_status_display()})"


class SourceCredential(models.Model):
    """An encrypted API key or token. Only the worker can decrypt it."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    connection = models.OneToOneField(SourceConnection, on_delete=models.DB_CASCADE, related_name="credential")
    key_id = models.CharField(max_length=32)
    ciphertext = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "source_credential"


class SyncState(models.Model):
    """Progress and schedule for one data type of one connection."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    connection = models.ForeignKey(SourceConnection, on_delete=models.DB_CASCADE, related_name="sync_states")
    data_type = models.CharField(max_length=50)
    strategy = models.CharField(max_length=30)
    # Strategy-specific position (feed cursor, timestamp ...), only advanced
    # after the data it covers has been stored.
    cursor = models.JSONField(null=True, blank=True)
    # Data is complete from backfill_until up to complete_until.
    complete_until = models.DateTimeField(null=True, blank=True)
    backfill_until = models.DateTimeField(null=True, blank=True)
    backfill_target = models.DateTimeField(null=True, blank=True)
    next_run_at = models.DateTimeField()
    failures = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")
    last_error_kind = models.CharField(max_length=20, blank=True, default="", db_default="")  # SourceError.kind
    last_error_detail = models.CharField(max_length=100, blank=True, default="", db_default="")  # e.g. "HTTP 404"

    class Meta:
        db_table = "sync_state"
        constraints = [
            models.UniqueConstraint(fields=["connection", "data_type"], name="one_state_per_data_type"),
        ]
        indexes = [models.Index(fields=["next_run_at"], name="sync_state_due")]

    @property
    def initial_import_done(self) -> bool:
        if self.backfill_target is not None:  # time windows: backfilled in blocks
            return self.backfill_until is not None and self.backfill_until <= self.backfill_target
        return self.last_success_at is not None


class ImportRun(models.Model):
    class Kind(models.TextChoices):
        VERIFY = "verify", _("verification")
        SYNC = "sync", _("import")
        UPLOAD = "upload", _("file import")

    class Status(models.TextChoices):
        RUNNING = "running", _("running")
        SUCCESS = "success", _("successful")
        FAILED = "failed", _("failed")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    connection = models.ForeignKey(SourceConnection, on_delete=models.DB_CASCADE, related_name="import_runs")
    source = models.CharField(max_length=50)
    data_type = models.CharField(max_length=50, blank=True, default="")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    strategy = models.CharField(max_length=30, blank=True, default="")
    adapter_version = models.CharField(max_length=20)
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    created = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    unchanged = models.PositiveIntegerField(default=0)
    deleted = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True, default="")
    # Common model (ADR-0015): records translated after the run, and warnings
    # (unknown unit, value outside the plausible range, mapper failure).
    mapped = models.PositiveIntegerField(default=0, db_default=0)
    mapping_warnings = models.PositiveIntegerField(default=0, db_default=0)

    class Meta:
        db_table = "import_run"
        indexes = [models.Index(fields=["connection", "-started_at"], name="import_run_latest")]


class RawRecord(models.Model):
    """
    One record exactly as the source delivered it.

    Unique per subject, source, account at the source, data type and the
    source's own key, so a repeated import never creates duplicates. Not tied
    to the connection: reconnecting the same account continues the same rows,
    and the user may keep the data after disconnecting.
    """

    # No index of its own: raw_record_source_key and raw_record_time start with it (DA-21).
    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+", db_index=False)
    source = models.CharField(max_length=50)
    external_account_id = models.CharField(max_length=200)
    data_type = models.CharField(max_length=50)
    source_key = models.CharField(max_length=200)
    payload = models.JSONField()
    payload_sha256 = models.CharField(max_length=64)
    source_updated_at = models.DateTimeField(null=True, blank=True)
    # When the measurement or activity happened (UTC) and the IANA time zone
    # valid there and then; empty if the source does not say.
    occurred_at = models.DateTimeField(null=True, blank=True)
    occurred_tz = models.CharField(max_length=64, blank=True, default="")
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    # Full reconciliations in a row that did not contain this record.
    missing_in_full_syncs = models.PositiveSmallIntegerField(default=0)
    # Soft delete: explicit deletion event, or missing in two full syncs.
    # The device that measured it, if the source says (Garmin's deviceId): device changes are found without
    # reading the payloads (DA-29).
    device = models.CharField(max_length=64, blank=True, default="", db_default="")
    deleted_at = models.DateTimeField(null=True, blank=True)
    # Which mapper version translated which content into the common model
    # (health.mapping, ADR-0015); differs from the current one -> map again.
    mapped_version = models.CharField(max_length=80, blank=True, default="", db_default="")
    mapped_sha256 = models.CharField(max_length=64, blank=True, default="", db_default="")

    class Meta:
        db_table = "raw_record"
        constraints = [
            models.UniqueConstraint(
                fields=["subject", "source", "external_account_id", "data_type", "source_key"],
                name="raw_record_source_key",
            ),
        ]
        indexes = [
            models.Index(fields=["subject", "source", "data_type", "occurred_at"], name="raw_record_time"),
        ]


# --- Files (ADR-0011) -------------------------------------------------------------


class SourceDevice(models.Model):
    """
    A device whose files a file source accepts (ADR-0011), e.g. a CPAP
    machine; several per connection (home and travel device, a replacement).
    ``external_id`` is the device's own id (ResMed: serial number) and is
    stored as ``external_account_id`` on its records and files. An empty
    ``external_id`` is a free slot: the next upload from a device not yet
    registered takes it.
    """

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    connection = models.ForeignKey(SourceConnection, on_delete=models.DB_CASCADE, related_name="devices")
    external_id = models.CharField(max_length=200, blank=True, default="")
    label = models.CharField(max_length=100, blank=True, default="")  # e.g. the product name, from the files
    created_at = models.DateTimeField(auto_now_add=True)
    last_upload_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "source_device"
        constraints = [
            # One free slot at most, too (external_id "").
            models.UniqueConstraint(fields=["connection", "external_id"], name="one_device_per_id"),
        ]


class Blob(models.Model):
    """
    Encrypted bytes of one file, stored in chunks (``BlobChunk``).

    Envelope encryption: a random data key per blob encrypts the chunks; the
    data key itself is encrypted with HPKE for the worker (``wrapped_key``,
    like credentials). The web process can write blobs but never read them.
    """

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    key_id = models.CharField(max_length=32)
    wrapped_key = models.BinaryField()
    size = models.BigIntegerField(default=0)  # plaintext bytes
    chunks = models.PositiveIntegerField(default=0)
    complete = models.BooleanField(default=False)  # the final chunk is stored
    created_at = models.DateTimeField(auto_now_add=True)
    # ADR-0160: a large upload arrives in pieces, each its own blob with its own key (the web process holds a key only
    # for one request); the worker reads them one after the other. Empty for every other blob.
    upload = models.ForeignKey("FileUpload", null=True, blank=True, on_delete=models.DB_CASCADE, related_name="pieces")
    piece = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "blob"
        constraints = [
            models.UniqueConstraint(
                fields=["upload", "piece"], condition=models.Q(upload__isnull=False), name="blob_piece_once"
            )
        ]


class BlobChunk(models.Model):
    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    blob = models.ForeignKey(Blob, on_delete=models.DB_CASCADE, related_name="+")
    seq = models.PositiveIntegerField()
    ciphertext = models.BinaryField()

    class Meta:
        db_table = "blob_chunk"
        constraints = [models.UniqueConstraint(fields=["blob", "seq"], name="blob_chunk_seq")]


class FileUpload(models.Model):
    """One uploaded archive, waiting for (or done with) processing by the worker."""

    class Status(models.TextChoices):
        RECEIVING = "receiving", _("being uploaded")
        UPLOADED = "uploaded", _("waiting for processing")
        PROCESSING = "processing", _("being imported")
        DONE = "done", _("imported")
        FAILED = "failed", _("failed")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    connection = models.ForeignKey(SourceConnection, on_delete=models.DB_CASCADE, related_name="uploads")
    # The archive itself; removed after processing (the files are kept as RawFile).
    blob = models.OneToOneField(Blob, null=True, blank=True, on_delete=models.DB_SET_NULL, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RECEIVING)
    # IANA time zone the device clock runs in (the user says, the device does not).
    device_tz = models.CharField(max_length=64)
    # For files that do not name their device (e.g. settings alone), when
    # several devices are registered: the one the user chose on upload.
    device_hint = models.CharField(max_length=200, blank=True, default="", db_default="")
    size = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    claimed_at = models.DateTimeField(null=True, blank=True)  # by a worker (lease)
    last_piece_at = models.DateTimeField(null=True, blank=True)  # ADR-0160: when the latest piece arrived
    finished_at = models.DateTimeField(null=True, blank=True)
    # Counts and a short message for the user; never file contents.
    files_new = models.PositiveIntegerField(default=0)
    files_changed = models.PositiveIntegerField(default=0)
    files_unchanged = models.PositiveIntegerField(default=0)
    files_ignored = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        db_table = "file_upload"
        indexes = [models.Index(fields=["status", "created_at"], name="file_upload_status")]


class RawFile(models.Model):
    """
    An original file from a source, unchanged and encrypted (ADR-0007, ADR-0011).

    Unique per subject, source, account (device) and path: uploading the same
    card again stores nothing new; a changed file replaces the old version.
    """

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    source = models.CharField(max_length=50)
    external_account_id = models.CharField(max_length=200)
    path = models.CharField(max_length=300)
    # Deleting the blob deletes the file entry.
    blob = models.OneToOneField(Blob, on_delete=models.DB_CASCADE, related_name="+")
    sha256 = models.CharField(max_length=64)
    size = models.BigIntegerField()
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()

    class Meta:
        db_table = "raw_file"
        constraints = [
            models.UniqueConstraint(
                fields=["subject", "source", "external_account_id", "path"],
                name="raw_file_path",
            ),
        ]


# --- Worker status (ADR-0013) -----------------------------------------------------------
# For the status tile in the administration: no subject, no health data, only
# when the worker last ran and how many runs succeeded or failed per day.


class WorkerStatus(models.Model):
    seen_at = models.DateTimeField()
    uploads_waiting = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "worker_status"


class WorkerDay(models.Model):
    day = models.DateField(primary_key=True)
    runs_ok = models.PositiveIntegerField(default=0)
    runs_failed = models.PositiveIntegerField(default=0)
    uploads_ok = models.PositiveIntegerField(default=0)
    uploads_failed = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "worker_day"


class Schedule(models.Model):
    """When the worker fetches data and does the daily analyses (ADR-0027),
    set in the administration. One row; no personal data."""

    sync_minutes = models.PositiveIntegerField(
        _("Fetch every (minutes)"),
        default=60,
        validators=[MinValueValidator(MIN_SYNC_MINUTES), MaxValueValidator(MAX_SYNC_MINUTES)],
    )
    # Per source (registry key): minutes, overriding sync_minutes.
    source_minutes = models.JSONField(default=dict, blank=True)
    analysis_hour = models.PositiveSmallIntegerField(
        _("Daily analyses at (hour)"), default=5, validators=[MinValueValidator(0), MaxValueValidator(23)]
    )
    # Sources the administration paused for everybody (ADR-0151): registry key -> {"since": ISO time, "note": text}.
    # Nothing is asked of a paused source; connections and data stay.
    paused = models.JSONField(default=dict, blank=True, db_default=Value({}, models.JSONField()))
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "schedule_setting"
        verbose_name = _("schedule")
        permissions = [("pause_source", _("Pause data sources for everybody and resume them"))]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    sync_minutes__gte=15, sync_minutes__lte=1440, analysis_hour__gte=0, analysis_hour__lte=23
                ),
                name="schedule_setting_ranges",
            ),
        ]


class SourceAction(models.Model):
    """Something the person asked kindly to do at a source (ADR-0056), e.g.
    create a training routine in Hevy. Only the worker can carry it out (it
    alone can read the key); the web process only asks and shows the
    result."""

    class Status(models.TextChoices):
        PENDING = "pending", _("waiting")
        DONE = "done", _("done")
        FAILED = "failed", _("failed")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    connection = models.ForeignKey(SourceConnection, on_delete=models.DB_CASCADE, related_name="+")
    kind = models.CharField(max_length=30)
    ref = models.CharField(max_length=64, blank=True, default="")  # what it belongs to, e.g. a task's uid
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    done_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "source_action"
        # The worker's search over all persons (DA-21, ZUG-11): only the waiting ones are in the index.
        indexes = [
            models.Index(fields=["created_at"], condition=models.Q(status="pending"), name="source_action_pending")
        ]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "done", "failed"]), name="source_action_status"
            ),
        ]


class ServiceKey(models.Model):
    """A key or setting of a service kindly itself uses (ADR-0175, request, 2026-12-13: "API Keys will ich in der
    Verwaltung eingeben und konfigurieren können"): Kagi's API key, the client of kindly's app at Polar, Google,
    Microsoft, YAZIO. No personal data, so no Row-Level Security.

    A secret is encrypted with the worker's public key like a source credential (sources/crypto.py): the web process
    stores it but can never read it back (no SELECT on ``ciphertext``), only the worker uses it. A setting that is no
    secret (a client id, a tenant) stands in ``value``. Without a row the file or the environment counts as before.
    """

    name = models.CharField(max_length=50, unique=True)  # sources/keys.py: KEYS
    value = models.CharField(max_length=300, blank=True, default="", db_default="")
    key_id = models.CharField(max_length=64, blank=True, default="", db_default="")
    ciphertext = models.BinaryField(null=True, blank=True)
    hint = models.CharField(max_length=8, blank=True, default="", db_default="")  # the last characters of a secret
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "service_key"
        verbose_name = _("key of a service")

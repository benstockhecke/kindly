"""
The personal data export as a worker job (DA-01, ADR-0113).

Before, the web request built the whole export in memory; from about 90 MB of
raw data the kernel stopped the process and the person got nothing
(Art. 20 GDPR). Now:

1. The web process (``request_export``) writes what only it can read, the
   account part from the accounts database, into a new ``ExportFile``,
   encrypted with a fresh file key; the key itself is encrypted with the key
   for notes (worker and web process have it, the database does not).
2. The worker (``build``, job ``accounts.export``) writes a ZIP: the account
   part and one JSON Lines file per section (``core.contributions.export``),
   row by row, straight into encrypted chunks of ``CHUNK`` bytes. Nothing is
   held in memory beyond one page of rows and one chunk.
3. The page shows "being prepared", then the download (``plain_chunks``,
   streamed). After ``KEEP`` days the worker deletes the file; the
   housekeeping sends a notice without content when it is ready.

``read_archive`` turns a ZIP back into one dictionary in the earlier format
(``kindly-export/1``): for tests and for anyone who wants it in one piece.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import os
import zipfile
from datetime import timedelta
from types import SimpleNamespace

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from core import notes
from core.contributions import export

logger = logging.getLogger("kindly.export")

FORMAT = "kindly-export/2"
CHUNK = 1 << 20  # 1 MiB of the ZIP per encrypted chunk
KEEP = timedelta(days=7)
ACCOUNT_FILE = "account.json"


def _ref(export_file) -> str:
    return f"export-{export_file.uid}"


def _aad(export_file, what: str) -> bytes:
    return f"{_ref(export_file)}|{what}".encode()


def _key(export_file) -> bytes:
    return base64.b64decode(
        notes.decrypt(export_file.key_box, subject_id=export_file.subject_id, ref=_ref(export_file))["key"]
    )


def _json(value) -> bytes:
    return json.dumps(value, cls=DjangoJSONEncoder, ensure_ascii=False).encode()


# --- The web process: asking for an export -------------------------------------------------------


def request_export(user, account: dict):
    """A new export, unless one is being prepared (in the person's context)."""
    from core.models import ExportFile

    waiting = ExportFile.objects.filter(
        subject_id=user.subject_id, status__in=[ExportFile.PENDING, ExportFile.RUNNING]
    ).first()
    if waiting is not None:
        return waiting
    ExportFile.objects.filter(subject_id=user.subject_id).delete()  # one export at a time: the new one replaces it
    key = os.urandom(32)
    found = ExportFile(subject_id=user.subject_id)
    found.key_box = notes.encrypt({"key": base64.b64encode(key).decode()}, subject_id=user.subject_id, ref=_ref(found))
    nonce = os.urandom(12)
    found.account = nonce + ChaCha20Poly1305(key).encrypt(nonce, _json(account), _aad(found, "account"))
    found.save()
    return found


def latest(subject_id):
    from core.models import ExportFile

    return ExportFile.objects.filter(subject_id=subject_id).order_by("-created_at").first()


def plain_chunks(export_file):
    """The ZIP, chunk by chunk (decrypted). Each chunk is read in the person's
    own context: a streamed response outlives the request's context."""
    from core.models import ExportChunk
    from core.rls import subject_context

    key = _key(export_file)
    for seq in range(export_file.chunks):
        with subject_context(export_file.subject_id):
            ciphertext = (
                ExportChunk.objects.filter(export_id=export_file.pk, seq=seq).values_list("ciphertext", flat=True).get()
            )
        final = seq == export_file.chunks - 1
        yield ChaCha20Poly1305(key).decrypt(
            seq.to_bytes(12, "big"), bytes(ciphertext), _aad(export_file, f"{seq}|{'final' if final else 'more'}")
        )


# --- Writing the archive (worker, and in memory for tests) -------------------------------------


def write_archive(out, account: dict, person) -> None:
    """The ZIP into the binary stream ``out`` (need not be seekable)."""
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(ACCOUNT_FILE, json.dumps(account, cls=DjangoJSONEncoder, ensure_ascii=False, indent=1))
        files = [ACCOUNT_FILE]
        for key, section in export.items():
            value = section(person)
            if isinstance(value, (dict, str, int, float, bool)) or value is None:
                name = f"{key}.json"
                archive.writestr(name, _json(value))
            else:
                name = f"{key}.jsonl"
                with archive.open(name, "w", force_zip64=True) as part:
                    for row in value:
                        part.write(_json(row) + b"\n")
            files.append(name)
        archive.writestr("manifest.json", _json({"format": FORMAT, "exported_at": timezone.now(), "files": files}))


def read_archive(data: bytes) -> dict:
    """One dictionary in the format of a single JSON file (kindly-export/1)."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        result = json.loads(archive.read(ACCOUNT_FILE))
        for name in manifest["files"][1:]:
            text = archive.read(name).decode()
            key, kind = name.rsplit(".", 1)
            result[key] = json.loads(text) if kind == "json" else [json.loads(line) for line in text.splitlines()]
    return result


class _Chunks(io.RawIOBase):
    """A write-only stream that stores what it gets as encrypted chunks. The
    last chunk is marked final in its associated data, so a cut-off file
    cannot pass for a whole one."""

    def __init__(self, export_file, key: bytes):
        self.export_file, self.cipher, self.seq, self.size = export_file, ChaCha20Poly1305(key), 0, 0
        self.buffer = bytearray()

    def writable(self):
        return True

    def write(self, data) -> int:
        self.buffer.extend(data)
        while len(self.buffer) > CHUNK:
            self._store(bytes(self.buffer[:CHUNK]), final=False)
            del self.buffer[:CHUNK]
        return len(data)

    def _store(self, data: bytes, *, final: bool) -> None:
        from core.models import ExportChunk

        aad = _aad(self.export_file, f"{self.seq}|{'final' if final else 'more'}")
        ExportChunk.objects.create(
            subject_id=self.export_file.subject_id,
            export_id=self.export_file.pk,
            seq=self.seq,
            ciphertext=self.cipher.encrypt(self.seq.to_bytes(12, "big"), data, aad),
        )
        self.seq += 1
        self.size += len(data)

    def finish(self) -> None:
        self._store(bytes(self.buffer), final=True)
        self.buffer = bytearray()


# --- The worker ---------------------------------------------------------------------------------


def due(limit: int = 20) -> list[tuple[str, object]]:
    """Exports to build and expired ones to delete, across persons (policy worker_pending)."""
    from django.db.models import Q

    from core.models import ExportFile

    now = timezone.now()
    return [
        (str(pk), subject_id)
        for pk, subject_id in ExportFile.objects.filter(Q(status=ExportFile.PENDING) | Q(expires_at__lt=now))
        .order_by("created_at")
        .values_list("pk", "subject_id")[:limit]
    ]


def build(export_id: int, subject_id) -> bool:
    from core.models import ExportChunk, ExportFile
    from core.rls import session_subject

    with session_subject(subject_id):
        found = ExportFile.objects.filter(pk=export_id).first()
        if found is None:
            return False
        if found.expires_at is not None and found.expires_at < timezone.now():
            found.delete()  # its chunks follow (cascade)
            return True
        # One worker at a time holds the job (core.jobs); "running" here means
        # an earlier worker died on it: start again from the first chunk.
        if not ExportFile.objects.filter(pk=export_id, status__in=[ExportFile.PENDING, ExportFile.RUNNING]).update(
            status=ExportFile.RUNNING
        ):
            return False
        ExportChunk.objects.filter(export_id=export_id).delete()
        try:
            key = _key(found)
            account = bytes(found.account)
            account = json.loads(ChaCha20Poly1305(key).decrypt(account[:12], account[12:], _aad(found, "account")))
            stream = _Chunks(found, key)
            write_archive(stream, account, SimpleNamespace(subject_id=found.subject_id))
            stream.finish()
        except Exception as exc:  # noqa: BLE001 - marked failed, the page offers a new try
            logger.warning("export failed: %s", type(exc).__name__)
            ExportChunk.objects.filter(export_id=export_id).delete()
            ExportFile.objects.filter(pk=export_id).update(
                status=ExportFile.FAILED,
                error=type(exc).__name__[:100],
                finished_at=timezone.now(),
                expires_at=timezone.now() + KEEP,
            )
            return True
        now = timezone.now()
        ExportFile.objects.filter(pk=export_id).update(
            status=ExportFile.DONE, size=stream.size, chunks=stream.seq, finished_at=now, expires_at=now + KEEP
        )
        logger.info("export done chunks=%s", stream.seq)
    return True


# --- The housekeeping: the notice -----------------------------------------------------------------


def notify_ready() -> int:
    """One email per finished export, without content (at most once: marked first)."""
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.core.mail import send_mail
    from django.template.loader import render_to_string
    from django.utils import translation

    from core.address import language_for
    from core.models import ExportFile

    sent = 0
    for export_id, subject_id in ExportFile.objects.filter(
        status=ExportFile.DONE, notified_at__isnull=True
    ).values_list("pk", "subject_id"):
        if not ExportFile.objects.filter(pk=export_id, notified_at__isnull=True).update(notified_at=timezone.now()):
            continue
        user = get_user_model().objects.filter(subject_id=subject_id, is_active=True).first()
        if user is None:
            continue
        origins = getattr(settings, "CSRF_TRUSTED_ORIGINS", [])
        context = {"user": user, "url": (origins[0] if origins else "") + "/settings/export/", "days": KEEP.days}
        with translation.override(language_for(user)):
            send_mail(
                render_to_string("accounts/email/export_ready_subject.txt", context).strip(),
                render_to_string("accounts/email/export_ready_message.txt", context),
                settings.DEFAULT_FROM_EMAIL,
                [user.mail_to],
            )
        sent += 1
    return sent

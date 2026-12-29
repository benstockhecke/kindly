"""
File input (ADR-0011): encrypted storage of uploads and original files, and
their processing in the worker.

* ``BlobWriter`` (web and worker) stores bytes encrypted in chunks of 1 MiB.
  The web process writes an upload while it is still being received, so the
  plaintext never touches a disk and memory use stays constant.
* ``BlobReader`` (worker only) is a seekable file object over a blob; ZIP
  archives are read straight from the encrypted chunks.
* ``Archive`` wraps a ZIP file with limits against oversized or hostile
  archives (zip bombs, path tricks).
* ``process_uploads`` (worker) hands each waiting upload to its file source,
  stores the original files as ``RawFile`` and the records as ``RawRecord``
  (same upsert as the API sources), then deletes the uploaded archive.
"""

from __future__ import annotations

import hashlib
import io
import logging
import posixpath
import zipfile
from collections import OrderedDict
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_noop

from core.rls import session_subject
from core.routers import DATABASE

from . import crypto, housekeeping, registry
from .adapters import FileSource, InvalidResponse, SourceError
from .models import Blob, BlobChunk, FileUpload, ImportRun, RawFile, SourceConnection, SourceDevice

logger = logging.getLogger("kindly.files")

CHUNK_SIZE = 1024 * 1024
CACHED_CHUNKS = 8
# Limits for one archive. Generous for a memory card with years of data.
MAX_MEMBERS = 50_000
MAX_MEMBER_BYTES = 64 * 1024**2
MAX_TOTAL_BYTES = 16 * 1024**3
MAX_RATIO = 200  # uncompressed / compressed, for members above RATIO_FROM
RATIO_FROM = 64 * 1024  # many members of just under 1 MiB of zeros got through (test of 2026-12-07, U-2)
MAX_TOTAL_RATIO = 50  # the whole archive, once it unpacks to more than TOTAL_RATIO_FROM
TOTAL_RATIO_FROM = 256 * 1024**2
QUOTA_BYTES = 20 * 1024**3  # original files kept per person (U-2)
# An upload that never finished arriving is removed after this long.
STALE_RECEIVING = timedelta(hours=6)
STALE_PIECES = timedelta(days=2)
# A claimed upload whose worker died is picked up again after this long.
LEASE = timedelta(hours=1)


# --- Encrypted blobs ---------------------------------------------------------------


class BlobWriter:
    """Write bytes into a new encrypted blob. Call ``close()`` at the end."""

    def __init__(self, subject_id):
        self.subject_id = subject_id
        self.blob = Blob.objects.create(subject_id=subject_id, key_id="", wrapped_key=b"")
        self._key, kid, wrapped = crypto.new_file_key(subject_id=subject_id, blob_id=self.blob.pk)
        self.blob.key_id, self.blob.wrapped_key = kid, wrapped
        self.blob.save(update_fields=["key_id", "wrapped_key"])
        self._buffer = bytearray()
        self._pending: bytes | None = None  # last full chunk, held back until we know it is not the final one
        self._seq = 0
        self.size = 0
        self._sha = hashlib.sha256()

    def write(self, data: bytes) -> None:
        self.size += len(data)
        self._sha.update(data)
        self._buffer += data
        while len(self._buffer) >= CHUNK_SIZE:
            chunk = bytes(self._buffer[:CHUNK_SIZE])
            del self._buffer[:CHUNK_SIZE]
            if self._pending is not None:
                self._store(self._pending, final=False)
            self._pending = chunk

    def _store(self, data: bytes, final: bool) -> None:
        ciphertext = crypto.encrypt_chunk(self._key, data, blob_id=self.blob.pk, seq=self._seq, final=final)
        BlobChunk.objects.create(subject_id=self.subject_id, blob=self.blob, seq=self._seq, ciphertext=ciphertext)
        self._seq += 1

    def close(self) -> Blob:
        if self._pending is not None and not self._buffer:
            self._store(self._pending, final=True)
        else:
            if self._pending is not None:
                self._store(self._pending, final=False)
            self._store(bytes(self._buffer), final=True)  # possibly empty: marks the end
        self._buffer.clear()
        self._pending = None
        self._key = b""
        self.blob.size, self.blob.chunks, self.blob.complete = self.size, self._seq, True
        self.blob.save(update_fields=["size", "chunks", "complete"])
        return self.blob

    @property
    def sha256(self) -> str:
        return self._sha.hexdigest()


def store_blob(subject_id, data: bytes) -> Blob:
    writer = BlobWriter(subject_id)
    writer.write(data)
    return writer.close()


class BlobReader(io.RawIOBase):
    """Seekable, read-only view of a blob's plaintext (worker only)."""

    def __init__(self, blob: Blob):
        if not blob.complete:
            raise InvalidResponse(gettext_noop("the upload is incomplete"))
        self.blob = blob
        self._key = crypto.unwrap_file_key(
            blob.wrapped_key, kid=blob.key_id, subject_id=blob.subject_id, blob_id=blob.pk
        )
        self._pos = 0
        # A few decrypted chunks: ZIP readers jump between the central
        # directory and the members.
        self._cache: OrderedDict[int, bytes] = OrderedDict()

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self._pos, io.SEEK_END: self.blob.size}[whence]
        self._pos = max(0, base + offset)
        return self._pos

    def _chunk(self, seq: int) -> bytes:
        if seq in self._cache:
            self._cache.move_to_end(seq)
            return self._cache[seq]
        ciphertext = BlobChunk.objects.filter(blob=self.blob, seq=seq).values_list("ciphertext", flat=True).first()
        if ciphertext is None:
            raise InvalidResponse(gettext_noop("the upload is incomplete"))
        try:
            data = crypto.decrypt_chunk(
                self._key, ciphertext, blob_id=self.blob.pk, seq=seq, final=seq == self.blob.chunks - 1
            )
        except Exception:
            raise InvalidResponse(gettext_noop("a stored file is damaged")) from None
        self._cache[seq] = data
        if len(self._cache) > CACHED_CHUNKS:
            self._cache.popitem(last=False)
        return data

    def readinto(self, buffer) -> int:
        """Fills the buffer as far as the blob goes, across chunk boundaries."""
        done = 0
        while done < len(buffer) and self._pos < self.blob.size:
            seq, offset = divmod(self._pos, CHUNK_SIZE)
            data = self._chunk(seq)[offset : offset + len(buffer) - done]
            if not data:
                raise InvalidResponse(gettext_noop("a stored file is damaged"))
            buffer[done : done + len(data)] = data
            done += len(data)
            self._pos += len(data)
        return done


class PiecesReader(io.RawIOBase):
    """Seekable view of an upload that arrived in pieces (ADR-0160), each piece a blob of its own: the pieces one
    after the other, as one file (worker only)."""

    def __init__(self, blobs: list):
        self._blobs = blobs
        self._starts, start = [], 0
        for blob in blobs:
            self._starts.append(start)
            start += blob.size
        self.size = start
        self._pos = 0
        self._open: tuple[int, BlobReader] | None = None

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self._pos, io.SEEK_END: self.size}[whence]
        self._pos = max(0, base + offset)
        return self._pos

    def _reader(self, index: int) -> BlobReader:
        if self._open is None or self._open[0] != index:  # one piece open at a time: a few MiB of plaintext at most
            self._open = (index, BlobReader(self._blobs[index]))
        return self._open[1]

    def readinto(self, buffer) -> int:
        import bisect

        done = 0
        while done < len(buffer) and self._pos < self.size:
            index = bisect.bisect_right(self._starts, self._pos) - 1
            reader = self._reader(index)
            reader.seek(self._pos - self._starts[index])
            want = min(len(buffer) - done, self._blobs[index].size - (self._pos - self._starts[index]))
            data = reader.read(want)
            if not data:
                raise InvalidResponse(gettext_noop("a stored file is damaged"))
            buffer[done : done + len(data)] = data
            done += len(data)
            self._pos += len(data)
        return done


def read_blob(blob: Blob) -> bytes:
    with BlobReader(blob) as reader:
        return reader.read()


# --- Archives ------------------------------------------------------------------------


def used_bytes(subject_id) -> int:
    """Original files kept for the person, in bytes (U-2), with the announced size of uploads still arriving:
    otherwise many begun and never finished would fill the disk."""
    from django.db.models import Sum

    from .models import FileUpload, RawFile

    kept = RawFile.objects.filter(subject_id=subject_id).aggregate(total=Sum("size"))["total"] or 0
    arriving = FileUpload.objects.filter(subject_id=subject_id, status=FileUpload.Status.RECEIVING)
    return kept + (arriving.aggregate(total=Sum("size"))["total"] or 0)


class NotAnArchive(InvalidResponse):
    pass


class Archive:
    """
    A ZIP archive with limits. Member names are normalised to relative POSIX
    paths; anything absolute or leaving the archive (``..``) is rejected.
    """

    def __init__(self, fileobj):
        try:
            self._zip = zipfile.ZipFile(fileobj)
        except (zipfile.BadZipFile, OSError, ValueError):
            raise NotAnArchive(gettext_noop("the file is not a ZIP archive")) from None
        infos = [i for i in self._zip.infolist() if not i.is_dir()]
        if len(infos) > MAX_MEMBERS:
            raise InvalidResponse(gettext_noop("the archive contains too many files"))
        total = sum(i.file_size for i in infos)
        if total > MAX_TOTAL_BYTES:
            raise InvalidResponse(gettext_noop("the archive is too large"))
        if total > TOTAL_RATIO_FROM and total > MAX_TOTAL_RATIO * max(sum(i.compress_size for i in infos), 1):
            raise InvalidResponse(gettext_noop("a file in the archive is suspiciously compressed"))
        self._members: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            name = info.filename.replace("\\", "/")
            path = posixpath.normpath(name)
            if name.startswith("/") or path.startswith("..") or path in (".", ""):
                raise InvalidResponse(gettext_noop("the archive contains an invalid path"))
            if info.flag_bits & 0x1:
                raise InvalidResponse(gettext_noop("encrypted archives are not supported"))
            self._members[path] = info

    @property
    def paths(self) -> list[str]:
        return sorted(self._members)

    def size(self, path: str) -> int:
        return self._members[path].file_size

    def offset(self, path: str) -> int:
        """Position in the archive: reading in this order avoids jumping around."""
        return self._members[path].header_offset

    def read(self, path: str, limit: int | None = None) -> bytes:
        """The member's bytes; with ``limit`` only the first ``limit`` bytes."""
        info = self._members[path]
        if info.file_size > MAX_MEMBER_BYTES:
            raise InvalidResponse(gettext_noop("a file in the archive is too large"))
        if info.file_size > RATIO_FROM and info.file_size > MAX_RATIO * max(info.compress_size, 1):
            raise InvalidResponse(gettext_noop("a file in the archive is suspiciously compressed"))
        try:
            with self._zip.open(info) as member:
                if limit is not None:
                    return member.read(limit)
                data = member.read(MAX_MEMBER_BYTES + 1)
        except (zipfile.BadZipFile, OSError, ValueError, EOFError, NotImplementedError):
            raise InvalidResponse(gettext_noop("a file in the archive is damaged")) from None
        if len(data) > MAX_MEMBER_BYTES:
            raise InvalidResponse(gettext_noop("a file in the archive is too large"))
        return data

    def stream(self, path: str, max_bytes: int):
        """The member as a file object to read in pieces, for members larger than ``MAX_MEMBER_BYTES`` that a
        source parses as a stream (the Apple Health export: export.xml often has gigabytes). Same checks of size and
        compression; ``zipfile`` reads exactly the size the archive states."""
        info = self._members[path]
        if info.file_size > max_bytes:
            raise InvalidResponse(gettext_noop("a file in the archive is too large"))
        if info.file_size > RATIO_FROM and info.file_size > MAX_RATIO * max(info.compress_size, 1):
            raise InvalidResponse(gettext_noop("a file in the archive is suspiciously compressed"))
        try:
            return self._zip.open(info)
        except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
            raise InvalidResponse(gettext_noop("a file in the archive is damaged")) from None


class SingleFile:
    """A file uploaded on its own, presented like an archive with one member."""

    def __init__(self, fileobj, path: str, size: int):
        if size > MAX_MEMBER_BYTES:
            raise InvalidResponse(gettext_noop("a file in the archive is too large"))
        self._file, self._path, self._size = fileobj, path, size

    @property
    def paths(self) -> list[str]:
        return [self._path]

    def size(self, path: str) -> int:
        return self._size

    def offset(self, path: str) -> int:
        return 0

    def read(self, path: str, limit: int | None = None) -> bytes:
        if path != self._path:
            raise KeyError(path)
        self._file.seek(0)
        return self._file.read(self._size if limit is None else limit)


SNIFF_BYTES = 1024 * 1024


def open_upload(fileobj, size: int, source: FileSource):
    """A ZIP archive, or a single file the source recognises."""
    try:
        return Archive(fileobj)
    except NotAnArchive:
        fileobj.seek(0)
        path = source.single_file(fileobj.read(SNIFF_BYTES))
        if path is None:
            raise InvalidResponse(
                gettext_noop("the file is neither a ZIP archive nor a known file of this source")
            ) from None
        return SingleFile(fileobj, path, size)


# --- Processing in the worker ----------------------------------------------------------


def pending_uploads(limit: int = 10) -> list[tuple[int, object]]:
    """(upload id, subject id) of uploads to process, across subjects."""
    now = timezone.now()
    waiting = FileUpload.objects.filter(status=FileUpload.Status.UPLOADED)
    stuck = FileUpload.objects.filter(status=FileUpload.Status.PROCESSING, claimed_at__lt=now - LEASE)
    return list((waiting | stuck).order_by("created_at").values_list("pk", "subject_id")[:limit])


def stale_uploads() -> list[tuple[int, object]]:
    """Uploads that stopped arriving: in one request after 6 hours; in pieces (ADR-0160) when no piece came for two
    days, so a broken upload can go on the next day."""
    from django.db.models import Q
    from django.db.models.functions import Coalesce

    now = timezone.now()
    found = (
        FileUpload.objects.filter(status=FileUpload.Status.RECEIVING)
        .annotate(last=Coalesce("last_piece_at", "created_at"))
        .filter(
            Q(blob__isnull=False, created_at__lt=now - STALE_RECEIVING)
            | Q(blob__isnull=True, last__lt=now - STALE_PIECES)
        )
    )
    return list(found.values_list("pk", "subject_id"))


def process_uploads() -> int:
    housekeeping.heartbeat(len(pending_uploads(limit=1000)))
    for upload_id, subject_id in stale_uploads():
        with session_subject(subject_id):
            discard_upload(upload_id, gettext_noop("the upload was not completed"))
    done = 0
    for upload_id, subject_id in pending_uploads():
        done += process_upload(upload_id, subject_id)
    return done


def discard_upload(upload_id: int, message: str) -> None:
    with transaction.atomic(using=DATABASE):
        upload = FileUpload.objects.filter(pk=upload_id).first()
        if upload is None:
            return
        blob_id = upload.blob_id
        upload.status, upload.error, upload.finished_at = FileUpload.Status.FAILED, message, timezone.now()
        upload.save(update_fields=["status", "error", "finished_at"])
        if blob_id:
            Blob.objects.filter(pk=blob_id).delete()
        Blob.objects.filter(upload_id=upload_id).delete()


def process_upload(upload_id: int, subject_id) -> bool:
    """Import one upload. Returns False if another worker has it."""
    from .sync import Job, safe_message  # noqa: PLC0415 (avoid an import cycle)

    with session_subject(subject_id):
        now = timezone.now()
        claimed = (
            FileUpload.objects.filter(pk=upload_id)
            .filter(status__in=[FileUpload.Status.UPLOADED, FileUpload.Status.PROCESSING])
            .exclude(status=FileUpload.Status.PROCESSING, claimed_at__gte=now - LEASE)
            .update(status=FileUpload.Status.PROCESSING, claimed_at=now)
        )
        if not claimed:
            return False
        upload = FileUpload.objects.select_related("connection", "blob").get(pk=upload_id)
        conn = upload.connection
        try:
            source = registry.get(conn.source)
        except registry.UnknownSource:
            source = None
        run = ImportRun.objects.create(
            subject_id=subject_id,
            connection=conn,
            source=conn.source,
            kind=ImportRun.Kind.UPLOAD,
            adapter_version=getattr(source, "version", ""),
            started_at=now,
        )
        try:
            if not isinstance(source, FileSource):
                raise SourceError(gettext_noop("this source is no longer available"))
            pieces = list(Blob.objects.filter(upload=upload, complete=True).order_by("piece"))
            if upload.blob is None and not pieces:
                raise InvalidResponse(gettext_noop("the upload is incomplete"))
            if pieces and [b.piece for b in pieces] != list(range(len(pieces))):
                raise InvalidResponse(gettext_noop("the upload is incomplete"))
            with PiecesReader(pieces) if pieces else BlobReader(upload.blob) as reader:
                buffered = io.BufferedReader(reader, buffer_size=CHUNK_SIZE)
                archive = open_upload(buffered, reader.size if pieces else upload.blob.size, source)
                result = source.import_archive(archive, upload.device_tz)
                off = set(conn.switched_off or [])  # switched off by the person (ADR-0030)
                result.files = {
                    path: member for path, member in result.files.items() if source.data_type_of_file(path) not in off
                }
                result.records = {name: records for name, records in result.records.items() if name not in off}
                device = _device_for(conn, upload, result, now)
                _store_files(upload, conn, device.external_id, archive, result.files, now)
            for name, records in result.records.items():
                data_type = source.data_types[name]
                job = Job(
                    adapter=source,
                    data_type=data_type,
                    conn=conn,
                    state=None,
                    run=run,
                    now=now,
                    account=device.external_id,
                )
                for start in range(0, len(records), 500):
                    with transaction.atomic(using=DATABASE):
                        job.store(records[start : start + 500])
            upload.files_ignored = result.ignored
            upload.status, upload.error = FileUpload.Status.DONE, ""
            run.status = ImportRun.Status.SUCCESS
        except Exception as exc:
            if not isinstance(exc, SourceError):
                logger.warning("upload %s failed: %s", upload_id, type(exc).__name__)
            upload.status, upload.error = FileUpload.Status.FAILED, safe_message(exc)
            run.status, run.error = ImportRun.Status.FAILED, safe_message(exc)
        upload.finished_at = run.finished_at = timezone.now()
        blob_id = upload.blob_id
        upload.save(
            update_fields=[
                "status",
                "error",
                "finished_at",
                "files_new",
                "files_changed",
                "files_unchanged",
                "files_ignored",
            ]
        )
        run.save(update_fields=["status", "finished_at", "error", "created", "updated", "unchanged", "deleted"])
        from core import oplog  # ADR-0148

        oplog.record(
            "upload",
            conn.source,
            oplog.OK if run.status == ImportRun.Status.SUCCESS else oplog.FAILED,
            duration_ms=(run.finished_at - now).total_seconds() * 1000,
            count=(run.created or 0) + (run.updated or 0),
            code="" if run.status == ImportRun.Status.SUCCESS else "error",
        )
        if blob_id:
            # The archive is not kept: its files live on as RawFile (or it failed).
            Blob.objects.filter(pk=blob_id).delete()
        Blob.objects.filter(upload_id=upload.pk).delete()  # nor its pieces (ADR-0160)
        if upload.status == FileUpload.Status.DONE:
            from .sync import _translate  # noqa: PLC0415

            _translate(run, conn, account=device.external_id)
        housekeeping.count("uploads_ok" if upload.status == FileUpload.Status.DONE else "uploads_failed")
        housekeeping.forget_old_runs(conn)
        logger.info(
            "upload connection=%s source=%s status=%s files new=%d changed=%d unchanged=%d ignored=%d records created=%d updated=%d",
            conn.pk,
            conn.source,
            upload.status,
            upload.files_new,
            upload.files_changed,
            upload.files_unchanged,
            upload.files_ignored,
            run.created,
            run.updated,
        )
        return True


def _device_for(conn: SourceConnection, upload: FileUpload, result, now) -> SourceDevice:
    """
    The registered device the upload belongs to.

    * Files that name their device: that device, if registered. A device
      not yet registered takes a free slot, or is registered automatically
      when the connection has no device at all (first upload).
    * Files that name none (e.g. settings alone): the only device, or the one
      the user chose on upload.
    """
    from .sync import AccountMismatch  # noqa: PLC0415

    devices = {d.external_id: d for d in SourceDevice.objects.filter(connection=conn)}
    registered = {k: d for k, d in devices.items() if k}
    serial = result.account_id
    if serial:
        device = registered.get(serial)
        if device is None:
            if "" in devices:
                device = devices[""]
                device.external_id = serial
            elif not devices:
                device = SourceDevice(subject_id=conn.subject_id, connection=conn, external_id=serial)
            else:
                raise AccountMismatch(
                    gettext_noop("the files come from a device that is not registered; add it on the data sources page")
                )
    elif upload.device_hint and upload.device_hint in registered:
        device = registered[upload.device_hint]
    elif len(registered) == 1:
        device = next(iter(registered.values()))
    elif not registered:
        raise InvalidResponse(
            gettext_noop("the first upload must contain files that name the device, e.g. the whole card")
        )
    else:
        raise InvalidResponse(gettext_noop("these files do not name their device; choose the device when uploading"))
    device.last_upload_at = now
    if result.device_label:
        device.label = result.device_label[:100]
    if device.pk is None:
        device.save()
    else:
        device.save(update_fields=["external_id", "label", "last_upload_at"])
    return device


def _store_files(
    upload: FileUpload, conn: SourceConnection, account: str, archive: Archive, files: dict[str, str], now
) -> None:
    existing = {
        f.path: f
        for f in RawFile.objects.filter(
            source=conn.source,
            external_account_id=account,
            path__in=list(files),
        )
    }
    for path, member in sorted(files.items(), key=lambda item: archive.offset(item[1])):
        data = archive.read(member)
        digest = hashlib.sha256(data).hexdigest()
        old = existing.get(path)
        with transaction.atomic(using=DATABASE):
            if old is not None and old.sha256 == digest:
                RawFile.objects.filter(pk=old.pk).update(last_seen_at=now)
                upload.files_unchanged += 1
                continue
            blob = store_blob(conn.subject_id, data)
            if old is not None:
                first_seen = old.first_seen_at
                Blob.objects.filter(pk=old.blob_id).delete()  # takes the old RawFile with it
                upload.files_changed += 1
            else:
                first_seen = now
                upload.files_new += 1
            RawFile.objects.create(
                subject_id=conn.subject_id,
                source=conn.source,
                external_account_id=account,
                path=path,
                blob=blob,
                sha256=digest,
                size=len(data),
                first_seen_at=first_seen,
                last_seen_at=now,
            )

"""
Receiving uploads in the web process (ADR-0011).

Django normally writes uploaded files to a temporary file on disk. This
handler instead encrypts the bytes as they arrive and stores them as chunks
(``files.BlobWriter``): the plaintext never touches a disk, memory use stays
at about one chunk, and the web process cannot read the file afterwards. The
worker processes it later.
"""

from __future__ import annotations

from django.core.files.uploadhandler import FileUploadHandler, StopUpload

from .files import CHUNK_SIZE, BlobWriter
from .models import FileUpload

FIELD = "archive"


class ReceivedUpload:
    """What ends up in ``request.FILES[FIELD]``: a reference, not the content."""

    def __init__(self, upload: FileUpload, too_large: bool = False):
        self.upload, self.too_large = upload, too_large
        self.name = ""  # the original file name is not kept
        self.size = upload.size


class DiscardingUploadHandler(FileUploadHandler):
    """Installed first on every upload POST: if the request is turned away
    (not signed in, reauthentication needed), file bytes are thrown away
    instead of landing in a temporary file."""

    def receive_data_chunk(self, raw_data, start):
        return None

    def file_complete(self, file_size):
        return None


class EncryptingUploadHandler(FileUploadHandler):
    chunk_size = CHUNK_SIZE

    def __init__(self, request, *, connection, max_bytes: int):
        super().__init__(request)
        self.connection, self.max_bytes = connection, max_bytes
        self.writer: BlobWriter | None = None
        self.upload: FileUpload | None = None
        self.too_large = False

    def new_file(self, field_name, *args, **kwargs):
        super().new_file(field_name, *args, **kwargs)
        if field_name != FIELD or self.upload is not None:
            raise StopUpload(connection_reset=True)  # exactly one archive, nothing else
        subject_id = self.connection.subject_id
        self.writer = BlobWriter(subject_id)
        self.upload = FileUpload.objects.create(
            subject_id=subject_id,
            connection=self.connection,
            blob=self.writer.blob,
            device_tz="UTC",
        )

    def receive_data_chunk(self, raw_data, start):
        if self.writer is None:
            return raw_data
        if self.writer.size + len(raw_data) > self.max_bytes:
            self.too_large = True
            raise StopUpload(connection_reset=True)
        self.writer.write(raw_data)
        return None  # consumed: nothing for other handlers

    def file_complete(self, file_size):
        if self.writer is None:
            return None
        self.writer.close()
        self.upload.size = self.writer.size
        self.upload.save(update_fields=["size"])
        return ReceivedUpload(self.upload)

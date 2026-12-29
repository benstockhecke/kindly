"""
Upload an archive for a file source from the command line (ADR-0011), e.g. a
memory card that is too large for the browser:

    docker --context kindly-dev compose exec -T web \\
        python manage.py upload_archive name@example.com resmed --tz Europe/Berlin < card.zip

Runs in the web container and takes the same path as the upload page: the
bytes are encrypted for the worker while they are read, the worker imports
them. The account is looked up only to find its pseudonym.
"""

import sys
import zoneinfo

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.rls import ensure_subject, session_subject
from sources import registry
from sources.adapters import FileSource
from sources.files import CHUNK_SIZE, BlobWriter
from sources.models import Blob, FileUpload, SourceConnection


class Command(BaseCommand):
    help = "Upload an archive (from standard input) for a file source."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("source")
        parser.add_argument("--tz", default="Europe/Berlin", help="time zone of the device clock")

    def handle(self, email, source, tz, **options):
        try:
            adapter = registry.get(source)
        except registry.UnknownSource:
            raise CommandError("unknown source") from None
        if not isinstance(adapter, FileSource):
            raise CommandError("this source is not imported from files")
        if tz not in zoneinfo.available_timezones():
            raise CommandError("unknown time zone")
        user = get_user_model().objects.filter(email__iexact=email).first()
        if user is None:
            raise CommandError("no such account")
        ensure_subject(user.subject_id)
        with session_subject(user.subject_id):
            conn = SourceConnection.objects.filter(source=source).first()
            if conn is None:
                conn = SourceConnection.objects.create(
                    subject_id=user.subject_id,
                    source=source,
                    status=SourceConnection.Status.ACTIVE,
                    initial_depth_days=0,
                )
            writer = BlobWriter(user.subject_id)
            upload = FileUpload.objects.create(
                subject_id=user.subject_id,
                connection=conn,
                blob=writer.blob,
                device_tz=tz,
            )
            stream = sys.stdin.buffer
            while chunk := stream.read(CHUNK_SIZE):
                if writer.size + len(chunk) > adapter.max_upload_bytes:
                    Blob.objects.filter(pk=writer.blob.pk).delete()
                    upload.delete()
                    raise CommandError("the archive is too large")
                writer.write(chunk)
            writer.close()
            upload.size, upload.status = writer.size, FileUpload.Status.UPLOADED
            upload.save(update_fields=["size", "status"])
        self.stdout.write(f"received {writer.size} bytes; the worker imports them now")

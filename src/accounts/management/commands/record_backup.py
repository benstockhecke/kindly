"""Notes a run of deploy/backup.sh (or of the copy off the host) for the administration's overview (ADR-0151):

    python manage.py record_backup ok --bytes 123456 --release v0.22.0
    python manage.py record_backup failed
    python manage.py record_backup ok --offsite

Only when, whether and how large; never a path or anything of the content."""

from django.core.management.base import BaseCommand

from accounts.system import record_backup


class Command(BaseCommand):
    help = "Note a backup run (ok or failed) for the administration's overview."

    def add_arguments(self, parser):
        parser.add_argument("result", choices=["ok", "failed"])
        parser.add_argument("--bytes", type=int, default=None)
        parser.add_argument("--release", default="")
        parser.add_argument("--offsite", action="store_true", help="the copy off the host, not the backup itself")

    def handle(self, *args, result, bytes=None, release="", offsite=False, **options):
        record_backup(result == "ok", size_bytes=bytes, version=release, kind="offsite" if offsite else "backup")
        self.stdout.write(f"noted: {'offsite' if offsite else 'backup'} {result}")

"""Healthcheck of the worker container (test of 2026-12-07, DB-12): exit 1 when the worker has not noted a
pass for 20 minutes. A long upload can take longer; Docker then marks the container unhealthy, nothing
more."""

import sys
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Exit 0 when the worker ran recently."

    def handle(self, *args, **options):
        from sources.models import WorkerStatus

        status = WorkerStatus.objects.filter(pk=1).first()
        if status is None or timezone.now() - status.seen_at > timedelta(minutes=20):
            sys.exit(1)

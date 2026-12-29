"""
The worker (ADR-0005, ADR-0099): does the jobs the apps registered
(core.jobs), highest priority first, and runs the services beside them.

    python manage.py run_worker          # until SIGTERM
    python manage.py run_worker --once   # one pass, then exit

Several workers may run side by side: a job is taken by one of them only.
"""

import logging
import signal
import threading

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import DatabaseError, close_old_connections

from core import jobs

logger = logging.getLogger("kindly.worker")


class Command(BaseCommand):
    help = "Run the worker."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="one pass, then exit")

    def handle(self, *args, once=False, **options):
        stop = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
        logger.info("worker started")
        if not once:
            for key, service in jobs.services.items():
                threading.Thread(target=service, args=(stop,), name=key, daemon=True).start()
        while not stop.is_set():
            close_old_connections()
            try:
                done = jobs.work()
            except DatabaseError as exc:
                # Database restarting or similar: wait and try again.
                logger.warning("worker pass failed: %s", type(exc).__name__)
                done = 0
            if once:
                break
            if not done:
                stop.wait(settings.KINDLY_WORKER_POLL_SECONDS)
        logger.info("worker stopped")

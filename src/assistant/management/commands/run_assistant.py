"""
The assistant process (ADR-0083): answers chat messages with the person's
provider. Its own container, so a chat never waits behind an import.

    python manage.py run_assistant          # until SIGTERM
    python manage.py run_assistant --once   # one pass, then exit
"""

import logging
import signal
import threading
import time

from django.core.management.base import BaseCommand
from django.db import DatabaseError, close_old_connections

from assistant import service

logger = logging.getLogger("kindly.assistant")
POLL = 0.5  # seconds: a chat should feel quick
CLEAN_EVERY = 3600
FOODS_EVERY = 60  # names from food diaries into the shared directory (ADR-0089)
MORNING_EVERY = 60  # is someone's morning analysis due (ADR-0172)
FOLLOW_EVERY = 300  # the assistant's trainings follow the person's calendar (ADR-0191)


def advisor_lane(stop: threading.Event) -> None:
    """A second thread for an outside advisor's short questions (ADR-0191): answered within seconds, also while the
    main loop writes a long answer. Its own database connection, as every thread has."""
    while not stop.is_set():
        close_old_connections()
        try:
            done = service.process_advisor()
        except DatabaseError as exc:
            logger.warning("advisor pass failed: %s", type(exc).__name__)
            done = 0
        except Exception as exc:  # noqa: BLE001 - the lane keeps running
            logger.warning("advisor pass failed: %s", type(exc).__name__)
            done = 0
        if not done:
            stop.wait(POLL)
    close_old_connections()


class Command(BaseCommand):
    help = "Run the assistant process."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="one pass, then exit")

    def handle(self, *args, once=False, **options):
        stop = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
        logger.info("assistant started")
        if not once:
            threading.Thread(target=advisor_lane, args=(stop,), name="advisor", daemon=True).start()
        cleaned = foods = mornings = followed = 0.0
        while not stop.is_set():
            close_old_connections()
            try:
                if time.monotonic() - cleaned > CLEAN_EVERY:
                    service.clean_up()
                    cleaned = time.monotonic()
                if time.monotonic() - mornings > MORNING_EVERY:
                    from assistant import morning

                    morning.schedule()
                    from assistant import rhythm

                    rhythm.schedule()  # looks at the widget during the day (request, 2026-12-17
                    mornings = time.monotonic()
                if time.monotonic() - followed > FOLLOW_EVERY:
                    from assistant import follow

                    follow.follow_all()
                    from assistant import involve

                    involve.assess_all()  # appointments of shared calendars (ADR-0191, 2026-12-18)
                    followed = time.monotonic()
                done = service.process_pending()
                if once:
                    done += service.process_advisor()
                if not done and time.monotonic() - foods > FOODS_EVERY:
                    from nutrition.worker import resolve_pending

                    resolve_pending()
                    foods = time.monotonic()
            except DatabaseError as exc:
                logger.warning("assistant pass failed: %s", type(exc).__name__)
                done = 0
            if once:
                break
            if not done:
                stop.wait(POLL)
        logger.info("assistant stopped")

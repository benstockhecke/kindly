"""
The maintenance mode from the command line (ADR-0146), e.g. before an update while nobody is signed in to the
administration:

    docker compose exec web python manage.py maintenance on --message "Update" --until "2026-12-11 22:00"
    docker compose exec web python manage.py maintenance status
    docker compose exec web python manage.py maintenance off

``on`` prints the address that gives a browser access during the maintenance.
"""

from __future__ import annotations

from datetime import datetime

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from notices import maintenance


class Command(BaseCommand):
    help = "Switch the maintenance mode on or off, or show it."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["on", "off", "status"])
        parser.add_argument("--message", default="", help="text on the maintenance page")
        parser.add_argument("--until", default="", help="expected end, YYYY-MM-DD HH:MM (Europe/Berlin)")

    def handle(self, action, message, until, **options):
        if action == "on":
            end = None
            if until:
                try:
                    end = timezone.make_aware(datetime.strptime(until, "%Y-%m-%d %H:%M"))
                except ValueError as exc:
                    raise CommandError("--until: YYYY-MM-DD HH:MM") from exc
            value = maintenance.switch_on(message, end, by="manage.py")
            from accounts.audit_log import write

            write("changed", "maintenance", "maintenance on", actor_name="manage.py")
            self.stdout.write(f"maintenance on; access for a browser: https://<host>{maintenance.pass_path(value)}")
        elif action == "off":
            maintenance.switch_off()
            from accounts.audit_log import write

            write("changed", "maintenance", "maintenance off", actor_name="manage.py")
            self.stdout.write("maintenance off")
        else:
            state = maintenance.status()
            self.stdout.write(
                "off"
                if state is None
                else f"on since {state['since']}, by {state.get('by') or '?'}; "
                f"access: https://<host>{maintenance.pass_path()}"
            )

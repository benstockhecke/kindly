"""Application log as one JSON object per line (ADR-0013), standard library only."""

import json
import logging
import re
from datetime import UTC, datetime

# Addresses that are keys by themselves: the invitation, the guest link, the waiting list, the link to set a password
# (also the first administration account's). Whoever reads a log, or a log pasted into a report, must not get them.
SECRET_PATH = re.compile(r"(/(?:invite|s|warteliste|reset/key|confirm-email)/)[^/\s?\"']+")


def mask(text: str) -> str:
    return SECRET_PATH.sub(r"\1***", text)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": mask(record.getMessage()),
        }
        if record.exc_info:
            # Only the type: tracebacks can contain values from the program's state.
            entry["exception"] = record.exc_info[0].__name__ if record.exc_info[0] else ""
        return json.dumps(entry, ensure_ascii=False)

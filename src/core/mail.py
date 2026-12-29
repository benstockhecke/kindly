"""Sending mail with a line in the operations log (ADR-0148): how many mails, whether the server took them, and
the kind of error. Never an address, a subject or a text."""

from __future__ import annotations

import time

from django.core.mail.backends.smtp import EmailBackend


class LoggingBackend(EmailBackend):
    def send_messages(self, email_messages):
        from . import oplog

        started = time.monotonic()
        try:
            sent = super().send_messages(email_messages)
        except Exception as exc:
            oplog.record(
                "mail",
                "smtp",
                oplog.FAILED,
                duration_ms=oplog.since(started),
                count=len(email_messages or []),
                code=oplog.error_code(exc),
            )
            raise
        oplog.record(
            "mail",
            "smtp",
            oplog.OK if sent or not email_messages else oplog.FAILED,
            duration_ms=oplog.since(started),
            count=sent or 0,
        )
        return sent

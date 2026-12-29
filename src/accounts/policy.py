"""
The current security settings (``SecurityPolicy``), read cheaply.

Every request needs them (session timeouts, MFA rule). They are kept in the
process for a short while instead of being read from the database each
time; a change in the admin takes effect within ``TTL`` seconds in every
worker process, at once in the one that saved it.
"""

import time

from django.db import DatabaseError

TTL = 30
_cached: tuple[float, object] | None = None


def current():
    global _cached
    now = time.monotonic()
    if _cached is not None and now - _cached[0] < TTL:
        return _cached[1]
    from .models import SecurityPolicy

    try:
        policy = SecurityPolicy.objects.filter(pk=1).first() or SecurityPolicy()
    except DatabaseError:
        policy = SecurityPolicy()  # table missing (e.g. before migrate): defaults
    _cached = (now, policy)
    return policy


def forget() -> None:
    global _cached
    _cached = None

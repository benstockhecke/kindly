"""
Subject context for PostgreSQL Row-Level Security (ADR-0006, ADR-0008).

Every table with health data carries a policy that only lets through rows
whose ``subject_id`` equals the database setting ``kindly.subject_id`` (the
pseudonym of the person). Without that setting a query returns no rows at
all, so a forgotten ``.filter(...)`` cannot leak another person's data.

The setting lives on the connection to the data database. Two ways to set it:

* ``set_session_subject(subject_id)`` for the whole database session. The web
  middleware uses it at the start of each request and clears it at the end.
* ``subject_context(subject_id)`` for one block of code, inside a
  transaction; it restores the previous value on exit. ``session_subject``
  does the same session-wide, for blocks that commit several transactions
  (the worker stores each page in its own transaction).
"""

import uuid
from contextlib import contextmanager

from django.db import connections, transaction

from .routers import DATABASE

SETTING = "kindly.subject_id"


def _connection():
    return connections[DATABASE]


def _value(subject_id) -> str:
    if subject_id is None:
        return ""
    if not isinstance(subject_id, uuid.UUID):
        # Raises for anything that is not a UUID (e.g. an account id).
        subject_id = uuid.UUID(str(subject_id))
    return str(subject_id)


def current_subject_id() -> uuid.UUID | None:
    with _connection().cursor() as cursor:
        cursor.execute("SELECT current_setting(%s, true)", [SETTING])
        value = cursor.fetchone()[0]
    return uuid.UUID(value) if value else None


def set_session_subject(subject_id) -> None:
    with _connection().cursor() as cursor:
        cursor.execute("SELECT set_config(%s, %s, false)", [SETTING, _value(subject_id)])


@contextmanager
def session_subject(subject_id):
    previous = current_subject_id()
    set_session_subject(subject_id)
    try:
        yield
    finally:
        set_session_subject(previous)


@contextmanager
def subject_context(subject_id):
    """Run a block as ``subject_id``, in a transaction (savepoint if nested)."""
    value = _value(subject_id)
    with transaction.atomic(using=DATABASE):
        previous = current_subject_id()
        with _connection().cursor() as cursor:
            cursor.execute("SELECT set_config(%s, %s, true)", [SETTING, value])
        try:
            yield
        finally:
            with _connection().cursor() as cursor:
                cursor.execute("SELECT set_config(%s, %s, true)", [SETTING, _value(previous)])


def ensure_subject(subject_id) -> None:
    """Create the subject row if it does not exist yet (idempotent). In a
    request the context is set already and the row exists: one query then,
    not six (DA-10)."""
    from .models import Subject

    if subject_id is not None and Subject.objects.filter(pk=subject_id).exists():
        return  # visible only in the person's own context, so it is theirs
    with subject_context(subject_id):
        Subject.objects.get_or_create(pk=subject_id)


def distinct_of(table: str, column: str, subject_id) -> list[str]:
    """The distinct values of ``column`` for one person, read as a loose index
    scan (a recursive query that jumps from value to value in the index
    (subject_id, column, …)) instead of reading every row (DA-09: 56 ms for
    30 codes among 52,700 values). ``table`` and ``column`` come from code,
    never from a request."""
    sql = f"""WITH RECURSIVE found AS (
                (SELECT {column} AS v FROM {table} WHERE subject_id = %s ORDER BY {column} LIMIT 1)
                UNION ALL
                SELECT (SELECT {column} FROM {table} WHERE subject_id = %s AND {column} > found.v
                        ORDER BY {column} LIMIT 1) FROM found WHERE found.v IS NOT NULL)
              SELECT v FROM found WHERE v IS NOT NULL"""  # noqa: S608 - names from the code, the id a parameter
    with _connection().cursor() as cursor:
        cursor.execute(sql, [str(subject_id), str(subject_id)])
        return [row[0] for row in cursor.fetchall()]

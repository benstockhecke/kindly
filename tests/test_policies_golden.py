"""
The Row-Level Security policies, triggers and SQL functions of the data
database as one file (DA-28, SCH-10, ADR-0117). The policies of one table are
spread over up to four apps' migrations; what holds today is only visible in
the database. This test compares the database with tests/schema/policies.sql,
so every change of a policy shows in the review as a change of that file.

After a deliberate change, write the file anew and commit it with the change:

    KINDLY_WRITE_POLICIES=1 pytest tests/test_policies_golden.py -s   (prints it between markers)
"""

import os
from pathlib import Path

import pytest
from django.db import connections

pytestmark = pytest.mark.django_db

GOLDEN = Path(__file__).resolve().parent / "schema" / "policies.sql"


def current() -> str:
    lines = []
    with connections["data"].cursor() as cursor:
        cursor.execute("""SELECT tablename, policyname, permissive, array_to_string(roles, ','), cmd,
                                 coalesce(qual, ''), coalesce(with_check, '')
                            FROM pg_policies WHERE schemaname = 'public' ORDER BY tablename, policyname""")
        for table, name, permissive, roles, cmd, qual, check in cursor.fetchall():
            lines.append(f"-- policy {table}.{name} {permissive} {cmd} TO {roles}\n   USING {qual}\n   CHECK {check}")
        cursor.execute("""SELECT c.relname, t.tgname, pg_get_triggerdef(t.oid) FROM pg_trigger t
                            JOIN pg_class c ON c.oid = t.tgrelid
                           WHERE NOT t.tgisinternal ORDER BY c.relname, t.tgname""")
        for table, name, definition in cursor.fetchall():
            lines.append(f"-- trigger {table}.{name}\n{definition}")
        cursor.execute("""SELECT p.proname, pg_get_functiondef(p.oid) FROM pg_proc p
                            JOIN pg_namespace n ON n.oid = p.pronamespace
                           WHERE n.nspname = 'public' AND p.proname LIKE 'kindly%' ORDER BY p.proname""")
        for name, definition in cursor.fetchall():
            lines.append(f"-- function {name}\n{definition.strip()}")
    return "\n\n".join(lines) + "\n"


def test_the_policies_are_the_ones_in_the_golden_file():
    found = current()
    if os.environ.get("KINDLY_WRITE_POLICIES"):
        print("=====BEGIN POLICIES=====")
        print(found, end="")
        print("=====END POLICIES=====")
        pytest.skip("written to the output")
    assert found == GOLDEN.read_text(), "a policy, trigger or function changed: write tests/schema/policies.sql anew"

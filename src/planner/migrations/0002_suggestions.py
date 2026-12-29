"""
ADR-0046: someone a person shares with may suggest calendar entries, if the
share allows it (``'suggest_plan' = ANY(share.items)``, an account share;
only the sharing person changes ``items``, guard trigger of sharing 0006).

Inside the viewing context (``kindly.viewing_subject_id`` = the person) the
suggesting account may read, add and withdraw only its own suggestions:
``suggested_by`` is its own pseudonym and ``origin`` is "professional". A
new row must be "suggested"; withdrawing works only while it still waits.
The person's own entries stay invisible to them.
"""

from django.db import migrations

SHARE = """EXISTS (SELECT 1 FROM share s WHERE s.subject_id = planner_entry.subject_id
      AND s.grantee_id = kindly_current_subject_id()
      AND s.kind = 'account'
      AND s.revoked_at IS NULL
      AND (s.valid_until IS NULL OR s.valid_until > now())
      AND 'suggest_plan' = ANY(s.items))"""
OWN = """subject_id = kindly_current_viewing_subject_id()
      AND suggested_by = kindly_current_subject_id()
      AND origin = 'professional'"""

FORWARD = [
    f"CREATE POLICY suggest_read ON planner_entry FOR SELECT TO kindly_web USING ({OWN} AND {SHARE})",
    f"""CREATE POLICY suggest_add ON planner_entry FOR INSERT TO kindly_web
        WITH CHECK ({OWN} AND status = 'suggested' AND {SHARE})""",
    f"""CREATE POLICY suggest_withdraw ON planner_entry FOR DELETE TO kindly_web
        USING ({OWN} AND status = 'suggested' AND {SHARE})""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS suggest_withdraw ON planner_entry",
    "DROP POLICY IF EXISTS suggest_add ON planner_entry",
    "DROP POLICY IF EXISTS suggest_read ON planner_entry",
]


class Migration(migrations.Migration):
    dependencies = [("planner", "0001_initial"), ("sharing", "0009_domains_choices")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]

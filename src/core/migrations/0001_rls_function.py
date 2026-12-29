from django.db import migrations

# The pseudonym whose data the current database session may see (ADR-0006,
# ADR-0008). Empty or unset -> NULL -> every
# "subject_id = kindly_current_subject_id()" policy lets no rows through.
FUNCTION = """
CREATE OR REPLACE FUNCTION kindly_current_subject_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE
AS $$ SELECT NULLIF(current_setting('kindly.subject_id', true), '')::uuid $$;
"""


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.RunSQL(FUNCTION, "DROP FUNCTION IF EXISTS kindly_current_subject_id();"),
    ]

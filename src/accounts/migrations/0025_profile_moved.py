"""
DA-16 (data architecture review 2026-12-08, ADR-0116): packages, modules,
women's health, the equations for body fat and the year of birth moved to
the data database (core.ProfileSettings; copied and emptied here by core
0010). The model no longer has them; the columns stay one release with their
database defaults, so a rollback still starts (expand/contract), and are
dropped in the next one (accounts 0026, to be written then).
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("accounts", "0024_user_address")]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name="user", name=name)
                for name in ("birth_year", "body_formula", "womens_health", "modules", "packages")
            ],
            database_operations=[],
        ),
    ]

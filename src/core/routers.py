"""
Which database each app lives in (ADR-0008).

* ``data``: health data under a pseudonym, nothing that identifies a person.
* ``default``: accounts, email addresses, MFA, sessions, admin, cache.

There are no relations between the two: a model in one may not reference a
model in the other.
"""

DATABASE = "data"
# Apps whose tables live in the data database. New apps with health data are
# added here.
DATA_APPS = frozenset(
    {
        "core",
        "sources",
        "sharing",
        "health",
        "analysis",
        "home",
        "mind",
        "contacts",
        "documents",
        "planner",
        "reminders",
        "meds",
        "careplan",
        "visit",
        "women",
        "goals",
        "assistant",
        "nutrition",
        "consumption",
        "headache",
        "illness",
        "focus",
        "energy",
        "shifts",
        "recovery",
        "glucose",
        "offline",
    }
)


def database_for(app_label: str) -> str:
    return DATABASE if app_label in DATA_APPS else "default"


class DataRouter:
    def db_for_read(self, model, **hints):
        return database_for(model._meta.app_label)

    def db_for_write(self, model, **hints):
        return database_for(model._meta.app_label)

    def allow_relation(self, obj1, obj2, **hints):
        return database_for(obj1._meta.app_label) == database_for(obj2._meta.app_label)

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db == database_for(app_label)

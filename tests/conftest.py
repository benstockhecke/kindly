"""
Shared test fixtures. All users and addresses are synthetic (example.com is a
reserved domain that can never belong to a real person).
"""

import time
from contextlib import contextmanager

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.totp.internal.auth import TOTP, format_hotp_value, generate_totp_secret, hotp_value
from django.contrib.auth import get_user_model
from django.db import connections

from accounts.legal import CONSENT_VERSION

PASSWORD = "correct horse battery staple"


@pytest.fixture(autouse=True)
def _test_settings(settings):
    # The test client speaks plain HTTP; in production Caddy provides HTTPS.
    settings.SECURE_SSL_REDIRECT = False
    # No worker answers password checks in the tests: do not wait for one
    # (tests of the check itself set their own value).
    settings.KINDLY_PWNED_WAIT_SECONDS = 0
    # Security settings are cached per process; each test starts fresh.
    from accounts import policy

    policy.forget()
    from core import medical  # and the medical functions (ADR-0145)
    from modules import catalogue  # the catalogue's states are cached per process too (ADR-0143)

    catalogue.invalidate()
    medical.invalidate()
    yield
    policy.forget()
    catalogue.invalidate()
    medical.invalidate()


# --- Database roles (ADR-0006) ----------------------------------------------
#
# The test runner connects as the owner role, which creates the test database.
# Each test then switches to the role of the real process (SET LOCAL ROLE, so
# it ends with the test's transaction): missing privileges or policies fail
# in the tests just as they would in production.

ROLES = {"kindly_web", "kindly_worker", "kindly_owner"}


DATABASES = ["default", "data"]
# Who may connect to which database, as in docker/db/10-app-role.sh.
CONNECT = {"default": "kindly_web", "data": "kindly_web, kindly_worker"}


def pytest_collection_modifyitems(items):
    """All database tests use both databases (ADR-0008)."""
    for item in items:
        marker = item.get_closest_marker("django_db")
        if marker is not None and "databases" not in marker.kwargs:
            item.add_marker(pytest.mark.django_db(*marker.args, databases="__all__", **marker.kwargs), append=False)
        elif marker is None and "db" in item.fixturenames:
            item.add_marker(pytest.mark.django_db(databases="__all__"), append=False)


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    # Django creates the cache table after the migrations (and after the
    # post_migrate grants), so grant once more for the test databases. Also
    # restrict CONNECT like the real databases.
    from core.apps import apply_grants

    with django_db_blocker.unblock():
        for alias in DATABASES:
            apply_grants(sender=None, using=alias)
            with connections[alias].cursor() as cursor:
                name = connections[alias].settings_dict["NAME"]
                cursor.execute(f'REVOKE ALL ON DATABASE "{name}" FROM PUBLIC')
                cursor.execute(f'GRANT CONNECT ON DATABASE "{name}" TO {CONNECT[alias]}')


def set_role(role: str) -> None:
    assert role in ROLES
    for alias in DATABASES:
        with connections[alias].cursor() as cursor:
            cursor.execute(f"SET LOCAL ROLE {role}")


@pytest.fixture(autouse=True)
def _service_keys_read_anew():
    """Keys of services are kept per process for half a minute (sources/keys.py): never from one test to the next."""
    from sources import keys

    keys.forget()
    yield
    keys.forget()


@pytest.fixture(autouse=True)
def _run_as_web_role(request):
    """Every database test runs as kindly_web unless it switches explicitly."""
    if "db" not in request.fixturenames and request.node.get_closest_marker("django_db") is None:
        return
    request.getfixturevalue("db")
    set_role("kindly_web")


@contextmanager
def db_role(role: str):
    """Run a block as another database role, then switch back to web."""
    set_role(role)
    try:
        yield
    finally:
        set_role("kindly_web")


# The diary's topics (skills, activities, pain) stay off as before; tests
# switch them on like a person (switch_on).
TEST_MODULES = (
    "diary",
    "crisis",
    "early",
    "questionnaires",
    "meds",
    "plan",
    "lab",
    "visit",
    "emergency",
    "sleep",
    "cpap",
    "training",
    "nutrition",
    "goals",
    "analysis",
)
MODULE_OF_TOPIC = {"tension": "skills", "activation": "activities", "pain": "pain", "stress": "stress"}


def switch_on(client, topic, consent=True):
    """Switch a topic of the diary on, through its module (ADR-0058)."""
    from django.urls import reverse

    data = {"action": "on", "module": MODULE_OF_TOPIC[topic]}
    if consent:
        data["consent"] = "on"
    return client.post(reverse("modules:index"), data, follow=True)


@pytest.fixture
def make_user(db):
    def make(
        email="alice@example.com",
        *,
        verified=True,
        staff=False,
        password=PASSWORD,
        view_mode="full",
        modules=TEST_MODULES,
        consent=True,
        kind=None,
    ):
        # Most tests look at every tool (the detailed view); new accounts
        # start simple (ADR-0047, test_view_mode).
        # and every module but women's health (ADR-0058, test_modules)
        # the kind is chosen once, here (ADR-0142): kind="professional" for a professional account
        user = get_user_model().objects.create_user(
            email=email,
            password=password,
            is_staff=staff,
            view_mode=view_mode,
            **({"account_type": kind} if kind else {}),
            modules=list(modules or []),
            modules_chosen=modules is not None,
            welcomed=True,
            address_asked=True,  # the guided start and the address have own tests
            toured=True,  # the interactive introduction too (test_tour)
            # and the consent step too (ADR-0103, test_legal)
            health_consent_version=CONSENT_VERSION if consent else "",
        )
        EmailAddress.objects.create(user=user, email=email, primary=True, verified=verified)
        return user

    return make


@pytest.fixture
def totp_for():
    """Activate TOTP for a user; returns a function yielding the current code."""

    def activate(user):
        secret = generate_totp_secret()
        TOTP.activate(user, secret)

        def code():
            # A code made in the last seconds of its 30-second period may be
            # checked in the next one and fail (seen as a rare flaky test).
            if int(time.time()) % 30 >= 27:
                time.sleep(4)
            return format_hotp_value(hotp_value(secret, int(time.time()) // 30))

        return code, secret

    return activate


def login(client, email, password=PASSWORD):
    return client.post("/accounts/login/", {"login": email, "password": password})


def exported(client, user):
    """The data export as the person gets it (ADR-0113): ask for it, let the
    worker build it, download it, read the ZIP. Returns (data, download)."""
    from django.urls import reverse

    from accounts.exporting import build, read_archive
    from core.models import ExportFile
    from core.rls import subject_context

    asked = client.post(reverse("export_data"))
    assert asked.status_code == 302, asked.status_code
    with subject_context(user.subject_id):
        found = ExportFile.objects.filter(subject_id=user.subject_id).latest("created_at")
    with db_role("kindly_worker"):
        assert build(found.pk, user.subject_id)
    download = client.get(reverse("export_download", args=[found.uid]))
    assert download.status_code == 200, download.status_code
    return read_archive(b"".join(download.streaming_content)), download


def start_page(client, query: str = "") -> str:
    """What the start page shows (ADR-0162): the shell Django renders (head, menu, messages) and, as text, the data
    the app fetches for it. The texts the app writes itself are tested in frontend/src/features/home."""
    import json

    from django.urls import reverse

    shell = client.get(reverse("home") + query).content.decode()
    data = client.get("/api/v1/home/start").json()
    return shell + "\n" + json.dumps(data, ensure_ascii=False)


def app_page(client, name: str, api: str) -> str:
    """A page of the app as text (ADR-0162): the shell Django renders at the address ``name`` and the data the app
    fetches for it from ``api`` ("/api/v1/..."). The texts the app writes itself are tested in frontend/."""
    import json

    from django.urls import reverse

    shell = client.get(reverse(name))
    assert shell.status_code == 200 and b'id="app"' in shell.content, name
    return shell.content.decode() + "\n" + json.dumps(client.get(api).json(), ensure_ascii=False)


def _strings(found) -> list[str]:
    """Every text in what the API answered, as it stands (HTML parts unescaped)."""
    if isinstance(found, str):
        return [found]
    if isinstance(found, dict):
        return [text for value in found.values() for text in _strings(value)]
    if isinstance(found, list):
        return [text for value in found for text in _strings(value)]
    return []


def modules_page(client, query: str = "") -> dict:
    """ "Modules and packages" as the app gets it (GET /api/v1/modules), with ``text``: the shell Django renders
    and every text of the page. ``query`` as in the page's address: "?tab=modules"."""
    shell = client.get("/settings/modules/" + query)
    assert shell.status_code == 200 and b'id="app"' in shell.content
    found = client.get("/api/v1/modules" + query).json()
    found["text"] = "\n".join([shell.content.decode(), *_strings(found)])
    return found


def sources_page(client) -> str:
    """The overview of the data sources as text: the shell Django renders and what the app gets
    (GET /api/v1/sources); "module--<status>" stands for the look the app gives each source by its status."""
    shell = client.get("/sources/")
    assert shell.status_code == 200 and b'id="app"' in shell.content
    found = client.get("/api/v1/sources").json()
    looks = [f"module--{card['status']}" for card in found["connected"] + found["available"]]
    return "\n".join([shell.content.decode(), *_strings(found), *looks])


def source_page(client, source: str) -> str:
    """One data source as text: the shell and what the app gets (GET /api/v1/sources/<source>), with the parts the
    server words as HTML; "kindly-tasks" stands for the section where kindly's tasks go."""
    shell = client.get(f"/sources/{source}/")
    assert shell.status_code == 200 and b'id="app"' in shell.content, source
    found = client.get(f"/api/v1/sources/{source}").json()
    words = _strings(found)
    assert not any("{#" in text or "{%" in text or "{{" in text for text in words), "template code in the words"
    return "\n".join([shell.content.decode(), *words, "kindly-tasks" if found["tasks"] else ""])


def source_question(client, source: str, what: str, item: str = "") -> dict:
    """A question before a source is connected, removed or deleted, as the app gets it
    (GET /api/v1/sources/<source>/ask/<what>); ``text``: its words, and each field as name="..." type="...".
    ``what``: "connect", "disconnect", "delete-data", "delete-type", "device-add", "device-remove"."""
    found = client.get(f"/api/v1/sources/{source}/ask/{what}", {"item": item} if item else {}).json()
    page = found["page"] or {"title": "", "intro": "", "submit": "", "form": {"fields": [], "errors": []}}
    fields = [f'name="{f["name"]}" type="{f["kind"]}" {f["label"]} {f["value"]}' for f in page["form"]["fields"]]
    found["text"] = "\n".join([page["title"], page["intro"], page["submit"], *fields])
    return found


def share_form(client, role: str, **query) -> dict:
    """The form of a new share as the app gets it (GET /api/v1/sharing/new), with ``by_name``: its fields by name.
    ``query``: "usual", "contact"."""
    shell = client.get("/sharing/new/", {"role": role, **query})
    assert shell.status_code == 200 and b'id="app"' in shell.content
    found = client.get("/api/v1/sharing/new", {"role": role, **query}).json()
    found["by_name"] = {f["name"]: f for f in found["form"]["fields"]}
    return found


def my_shares(client) -> list[dict]:
    """The person's shares as the app gets them (GET /api/v1/sharing): active first, then ended."""
    shell = client.get("/sharing/")
    assert shell.status_code == 200 and b'id="app"' in shell.content
    found = client.get("/api/v1/sharing").json()
    return found["active"] + found["ended"]


def analyses_page(client) -> str:
    """The page "Analyses" as text: the shell Django renders and what the app gets (GET /api/v1/analysis), with the
    findings in the words of the analyses' templates."""
    import json

    shell = client.get("/analysis/")
    assert shell.status_code == 200 and b'id="app"' in shell.content
    return shell.content.decode() + "\n" + json.dumps(client.get("/api/v1/analysis").json(), ensure_ascii=False)


def analysis_result(client, pk) -> dict:
    """The result of one analysis as the app gets it (GET /api/v1/analysis/runs/<pk>), with ``text``: all its words."""
    shell = client.get(f"/analysis/run/{pk}/")
    assert shell.status_code == 200 and b'id="app"' in shell.content
    found = client.get(f"/api/v1/analysis/runs/{pk}").json()
    found["text"] = "\n".join([found["title"], found["meta"], found["before"], found["after"], found["about"]])
    assert "{#" not in found["text"] and "{%" not in found["text"], "template code in the words"
    return found


def topic_page(client, key: str) -> str:
    """The page of one topic as text: the shell Django renders at /topics/<key>/ and what the app gets
    (GET /api/v1/home/topics/<key>)."""
    import json

    shell = client.get(f"/topics/{key}/")
    assert shell.status_code == 200 and b'id="app"' in shell.content, key
    return (
        shell.content.decode() + "\n" + json.dumps(client.get(f"/api/v1/home/topics/{key}").json(), ensure_ascii=False)
    )


def women_page(client, page: str = "cycle", **query) -> str:
    """A page of women's health as text: the shell Django renders and what the app gets (GET /api/v1/women).
    ``page``: "cycle" or "menopause"; ``query``: "tab", "d", "m"."""
    import json

    from django.urls import reverse

    shell = client.get(reverse("women:menopause" if page == "menopause" else "women:index"))
    assert shell.status_code == 200 and b'id="app"' in shell.content
    data = client.get("/api/v1/women", {"page": page, **query}).json()
    return shell.content.decode() + "\n" + json.dumps(data, ensure_ascii=False)


def diary_page(client) -> str:
    """ "Today" of the diary as text: the shell and what the app gets (GET /api/v1/mind/diary)."""
    return app_page(client, "mind:diary", "/api/v1/mind/diary")


def diary_day(client, day) -> str:
    """One day of the diary as the app gets it (GET /api/v1/mind/day/<day>), as text."""
    import json

    return json.dumps(client.get(f"/api/v1/mind/day/{day}").json(), ensure_ascii=False)


def report_page(client, query: str = "", **extra) -> str:
    """The report for an appointment as text: the shell Django renders, the report itself (a document of the
    server's templates, which the app shows) and what else the app gets (GET /api/v1/visit/report).
    ``query`` as in the page's address: "?for=sleeplab&days=90"."""
    import json
    from urllib.parse import parse_qs

    from django.urls import reverse

    asked = {k: v[0] for k, v in parse_qs(query.lstrip("?")).items()}
    shell = client.get(reverse("visit:report") + query, **extra)
    assert shell.status_code == 200 and b'id="app"' in shell.content
    data = client.get(
        "/api/v1/visit/report", {"kind": asked.get("for", ""), "days": asked.get("days", "")}, **extra
    ).json()
    document = data.pop("document")
    return shell.content.decode() + "\n" + document + "\n" + json.dumps(data, ensure_ascii=False)


def meds_page(client, only: str = "medication") -> str:
    """The medications (or the supplements) as text: the shell Django renders, with what it has to say, and the
    data the app fetches (GET /api/v1/meds). The texts the app writes itself are tested in frontend/."""
    return app_page(client, "meds:supplements" if only == "supplement" else "meds:index", f"/api/v1/meds?only={only}")


def med_form(client, uid) -> str:
    """One medication as the form gets it (GET /api/v1/meds/<uid>), as text."""
    import json

    return json.dumps(client.get(f"/api/v1/meds/{uid}").json(), ensure_ascii=False)


def calendar_week(client, **query) -> str:
    """A week of the calendar as text, as the app gets it (GET /api/v1/calendar; "w": weeks from now, "d": a
    day of the week wanted). How the app lays it out is tested in frontend/."""
    import json

    return json.dumps(client.get("/api/v1/calendar", query).json(), ensure_ascii=False)


def value_tile(client, code: str) -> dict:
    """The tile of one value on "My values" as the app gets it (GET /api/v1/health/values)."""
    found = client.get("/api/v1/health/values").json()
    tiles = found["key"] + [tile for area in found["areas"] for tile in area["tiles"]]
    return next(tile for tile in tiles if tile["code"] == code)

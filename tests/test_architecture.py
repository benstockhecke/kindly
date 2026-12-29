"""
Layers of the apps (ADR-0098): an app imports only from lower layers, or
from an app listed before it in its own layer. Upwards, apps contribute by
registering (core.contributions, AppConfig.ready) or through signals, never
by import. Imports inside functions count: they only hide the dependency.

The exceptions are today's violations. The list may only get shorter: a new
violation fails, and so does an exception that is no longer needed.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"

# Lowest first. Within a layer, an app may import from the apps before it.
LAYERS = [
    ("foundation", ["core"]),
    ("data", ["contacts", "sources", "health"]),
    ("evaluation and capture", ["analysis", "documents", "reminders", "questionnaires", "sources.*"]),
    (
        "modules",
        [
            "nutrition",
            "goals",
            "meds",
            "mind",
            "planner",
            "careplan",
            "selfcare",
            "illness",
            "women",
            "visit",
            "consumption",
            "headache",
            "focus",
            "energy",
            "shifts",
            "recovery",
            "glucose",
            "assistant",
        ],
    ),
    ("composition", ["feedback", "public", "accounts", "sharing", "modules", "home", "notices", "offline", "api"]),
]
RANK = {unit: (layer, place) for layer, (_name, units) in enumerate(LAYERS) for place, unit in enumerate(units)}
# Packages of sources/ that are its core, not source packages.
SOURCES_CORE = {"management", "templatetags", "templates", "migrations"}
# Wiring only: settings, URLs, WSGI. May import anything.
NOT_LAYERED = {"config"}

# "importing -> imported": violations still allowed (ADR-0098). Empty since the
# clean-up; a new entry needs a reason in the ADR.
EXCEPTIONS: set[str] = set()


def apps() -> set[str]:
    return {p.name for p in SRC.iterdir() if (p / "__init__.py").exists()}


def unit_of(module: str) -> str | None:
    """The unit a dotted module belongs to: the app, or "sources.*" for the
    source packages (the packages in sources/, e.g. sources/garmin/)."""
    parts = module.split(".")
    if parts[0] not in apps():
        return None
    if (
        parts[0] == "sources"
        and len(parts) > 1
        and parts[1] not in SOURCES_CORE
        and (SRC / "sources" / parts[1] / "__init__.py").exists()
    ):
        return "sources.*"
    return parts[0]


def imported_modules(path: Path):
    """(line, dotted module) of every import in a file, relative ones resolved."""
    package = path.relative_to(SRC).with_suffix("").parts
    package = package[:-1] if package[-1] != "__init__" else package[:-1]
    tree = ast.parse(path.read_text(), str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = list(package[: len(package) - node.level + 1])
                stem = ".".join(base + ([node.module] if node.module else []))
            else:
                stem = node.module or ""
            yield node.lineno, stem
            for alias in node.names:  # "from sources import garmin"
                yield node.lineno, f"{stem}.{alias.name}"


def violations() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC)
        if "migrations" in rel.parts or rel.parts[0] in NOT_LAYERED or len(rel.parts) < 2:
            continue
        source = unit_of(".".join(rel.with_suffix("").parts))
        if source is None:
            continue
        seen = set()
        for line, module in imported_modules(path):
            target = unit_of(module)
            if target is None or target == source or (target, line) in seen:
                continue
            seen.add((target, line))
            if RANK[target] >= RANK[source]:
                found.setdefault(f"{source} -> {target}", []).append(f"{rel}:{line} {module}")
    return found


def test_every_app_has_a_layer():
    units = (apps() - NOT_LAYERED) | {"sources.*"}
    assert units == set(RANK), "add the app to LAYERS (ADR-0098)"


def test_no_new_imports_upwards():
    found = violations()
    new = {pair: where for pair, where in found.items() if pair not in EXCEPTIONS}
    assert not new, "imports against the layers (ADR-0098); register instead:\n" + "\n".join(
        f"{pair}: {', '.join(where)}" for pair, where in new.items()
    )


def test_exceptions_only_shrink():
    gone = EXCEPTIONS - set(violations())
    assert not gone, f"no longer needed, remove from EXCEPTIONS: {sorted(gone)}"


def test_requests_to_the_internet_go_through_core_net():
    """SEC-SSRF-01: only public addresses, the checked address pinned (core/net.py)."""
    import re

    pattern = re.compile(r"httpx\.(Client|AsyncClient|get|post|put|patch|delete|request|stream)\(")
    found = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if p.name != "net.py" and pattern.search(p.read_text(encoding="utf-8"))
    ]
    assert found == []


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "192.168.0.20",
        "192.168.1.1",
        "169.254.169.254",
        "::1",
        "::ffff:192.168.0.1",
        "fd00::1",
        "224.0.0.1",
        "0.0.0.0",
    ],
)
def test_internal_addresses_are_never_reached(address):
    import httpx

    from core import net

    assert not net.public(address)
    with net.client(timeout=2) as client, pytest.raises(httpx.ConnectError):
        client.get(f"http://{'[' + address + ']' if ':' in address else address}/")
    assert net.public("8.8.8.8")


@pytest.mark.django_db
def test_a_column_added_later_has_a_default_in_the_database():
    """DB-15: an older release, started against the new schema after a rollback, does not know a new column;
    without a default in the database its inserts fail (connecting a source ended in HTTP 500)."""
    from django.apps import apps
    from django.core.exceptions import FieldDoesNotExist
    from django.db import migrations
    from django.db.migrations.loader import MigrationLoader
    from django.db.models.fields import NOT_PROVIDED

    ours = {p.name for p in SRC.iterdir() if (p / "migrations").is_dir()}
    # field -> why no database default is needed
    before_any_release = {"accounts.user.subject_id": "added in the first week, before the first release"}
    missing = []
    for (app, _name), migration in MigrationLoader(None, ignore_no_migrations=True).disk_migrations.items():
        if app not in ours:
            continue
        for op in migration.operations:
            if not isinstance(op, migrations.AddField) or op.field.many_to_many:
                continue
            try:
                field = apps.get_model(app, op.model_name)._meta.get_field(op.name)
            except (LookupError, FieldDoesNotExist):
                continue  # removed again later
            if (
                not field.null
                and field.db_default is NOT_PROVIDED
                and f"{app}.{op.model_name}.{op.name}" not in before_any_release
            ):
                missing.append(f"{app}.{op.model_name}.{op.name}")
    assert missing == [], "add db_default= to these fields"


def test_cookies_and_redirects_keep_the_name_while_the_wire_uses_the_checked_address(monkeypatch):
    """request, 2026-12-16: fddb's session did not hold since 2026-12-08. The transport had written the address into
    the request, so the client filed the session cookie under the address and never sent it back to the name."""
    import httpx

    from core import net

    wire = []

    def fake_wire(self, request):
        wire.append(request)
        if request.url.path == "/login":
            return httpx.Response(
                302,
                headers={"Location": "/home", "Set-Cookie": "session=s1; path=/; secure"},
            )
        return httpx.Response(200, text="ok")

    monkeypatch.setattr(net, "resolve", lambda host, port: "93.184.216.34")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fake_wire)
    with net.client(base_url="https://example.org") as client:
        first = client.post("/login")
        assert first.request.url.host == "example.org" and first.url.host == "example.org"
        assert client.cookies.get("session", domain="example.org") == "s1"
        assert client.get("/diary").status_code == 200
        followed = client.get("/login", follow_redirects=True)
    assert followed.url == httpx.URL("https://example.org/home")
    assert all(r.url.host == "93.184.216.34" for r in wire)  # the wire goes to the checked address
    assert all(r.headers["host"] == "example.org" and r.extensions["sni_hostname"] == "example.org" for r in wire)
    assert [r.headers.get("cookie") for r in wire[1:]] == ["session=s1", "session=s1", "session=s1"]

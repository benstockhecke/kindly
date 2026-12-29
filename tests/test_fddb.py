"""
fddb module (ADR-0038) against a synthetic fddb (httpx.MockTransport).

The pages imitate the structure of fddb's English diary page (2026-12);
names and numbers are invented.
"""

import logging
from datetime import UTC, date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from django.urls import reverse

from core.rls import subject_context
from sources import crypto, registry
from sources.adapters import AuthError, FetchRequest, InvalidResponse, Strategy, TransientError
from sources.fddb import page
from sources.fddb.adapter import FDDB_TZ, FddbAdapter, account_id, day_window
from sources.models import SourceConnection, SourceCredential
from test_health import observations, translate
from test_sync import records, runs, work

USER, PASSWORD = "synthetic-eater", "Synthetic-Pass-0000!"
LOGOUT = '<ul class="topbar-links"><li><a href="https://fddb.info/db/i18n/account/?lang=en&amp;action=logout">Logout</a></li></ul>'
LOGIN = '<ul class="topbar-links"><li><a href="https://fddb.info/db/i18n/account/?lang=en">Login</a></li></ul>'


# The page frame around the diary, also on an empty day (seen on the real page, 2026-12).
CHART = '<table class="md-chart"><tr><td></td></tr></table>'


def _cell(text, cls="myday-table-std-td"):
    return f'<td class="{cls}"><span class="stext">{text}</span></td>'


def diary_html(entries, signed_in=True, extra_column=False) -> str:
    """entries: [(meal, time, "150 g Name", kcal, fat, carbs, protein)]."""
    head = "<tr><th>Product</th><th>Calorific value&nbsp;<img src=''></th><th>Fat</th><th>Carbohydrates</th><th>Protein</th>"
    head += "<th>Alcohol</th></tr>" if extra_column else "</tr>"
    rows, meal, sums = [], None, [0.0, 0.0, 0.0, 0.0]
    for m, t, name, kcal, fat, carbs, protein in entries:
        if m != meal:
            meal = m
            count = sum(1 for e in entries if e[0] == m)
            rows.append(
                f'<tr class="myday-mealtotal"><td><span class="stext">{m}: {count} products</span></td>'
                + "".join(_cell("–") for _ in range(5 if extra_column else 4))
                + "</tr>"
            )
        rows.append(
            f'<tr><td class="myday-table-std-td"><span class="mydayshowtime" style="display:none;">{t}&nbsp;</span>'
            f'<a href="https://fddb.info/db/en/food/x/index.html">{name}</a></td>'
            + _cell(f'{kcal * 4.184:.0f} kJ <span class="md-kcal">({kcal:,} kcal)</span>')
            + _cell(f"{fat} g")
            + _cell(f"{carbs} g")
            + _cell(f"{protein} g")
            + (_cell("0 g") if extra_column else "")
            + "</tr>"
        )
        sums = [sums[0] + kcal, sums[1] + fat, sums[2] + carbs, sums[3] + protein]
    footer = (
        '<tr><td class="myday-table-std-td-footer"></td>'
        + _cell(
            f'{sums[0] * 4.184:.0f} kJ <span class="md-kcal">({sums[0]:,.0f} kcal)</span>', "myday-table-std-td-footer"
        )
        + "".join(_cell(f"{v:.1f} g", "myday-table-std-td-footer") for v in sums[1:])
        + (_cell("0 g", "myday-table-std-td-footer") if extra_column else "")
        + "</tr>"
    )
    # a signed-out visitor never sees the entries
    table = f'<table class="myday-table-std">{head}{"".join(rows)}{footer}</table>' if entries and signed_in else ""
    nutrients = (
        '<table class="fddb-myday-nutrients"><tr><td>Thereof sugar</td><td><b>12.5 g</b></td></tr>'
        "<tr><td>Dietary fibre</td><td>21 g</td></tr><tr><td>Salt</td><td>850 mg</td></tr></table>"
    )
    return (
        f"<html><body>{LOGOUT if signed_in else LOGIN}<div><h3>{len(entries)} Products</h3>"
        f"{table}{nutrients if table else ''}</div>{CHART}</body></html>"
    )


MEALS = {
    date(2026, 11, 29): [
        ("Breakfast", "07:45", "60 g Synthetic Oats", 220, 4.1, 35.0, 8.0),
        ("Breakfast", "07:46", "200 ml Synthetic Milk", 128, 7.0, 9.6, 6.8),
        ("Dinner", "19:10", "1 Portion Synthetic Stew", 1450, 52.0, 160.0, 70.0),
    ],
    date(2026, 11, 30): [("Lunch", "12:30", "Synthetic Own Soup", 410, 12.0, 50.0, 20.0)],
}


class FakeFddb:
    def __init__(self):
        self.days = dict(MEALS)
        self.requests: list[httpx.Request] = []
        self.sessions: set[str] = set()
        self.page_override = None
        self.location = "https://fddb.info/db/i18n/myday20/"

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = urlparse(str(request.url))
        query = parse_qs(url.query)
        if url.path == "/db/i18n/account/" and query.get("action") == ["login"]:
            form = parse_qs(request.content.decode())
            if form.get("loginemailorusername") == [USER] and form.get("loginpassword") == [PASSWORD]:
                token = f"s{len(self.sessions)}"
                self.sessions.add(token)
                return httpx.Response(
                    302,
                    headers={
                        "Location": self.location,
                        "Set-Cookie": f"fddb={token}; Path=/; Secure; HttpOnly",
                    },
                )
            form = "<form action='?action=login'><input name='loginpassword' type='password'></form>"
            return httpx.Response(200, text=f"<html>{LOGIN}{form}</html>")  # refused: its form again
        if url.path == "/db/i18n/account/":
            if "fddb=" in request.headers.get("cookie", ""):  # a session goes on
                return httpx.Response(200, text=f"<html>{LOGOUT}</html>")
            return httpx.Response(200, text=f"<html>{LOGIN}</html>", headers={"Set-Cookie": "fddb=anon; Path=/"})
        if url.path == "/db/i18n/myday20/":
            cookie = request.headers.get("cookie", "")
            signed = any(f"fddb={s}" in cookie for s in self.sessions)
            if "p" not in query:  # where the sign-in leads: the diary of today
                return httpx.Response(200, text=diary_html([], signed_in=signed))
            start = datetime.fromtimestamp(int(query["p"][0]), tz=FDDB_TZ).date()
            if self.page_override is not None:
                return httpx.Response(200, text=self.page_override)
            return httpx.Response(200, text=diary_html(self.days.get(start, []), signed_in=signed))
        return httpx.Response(404)


@pytest.fixture
def fddb():
    server = FakeFddb()
    adapter = FddbAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None)
    adapter.limiter = None  # no waiting in tests
    adapter.server = server
    return adapter


CREDS = {"username": USER, "password": PASSWORD}


def window(first: date, days: int) -> FetchRequest:
    start = datetime.combine(first, datetime.min.time(), tzinfo=FDDB_TZ)
    return FetchRequest("diary", Strategy.TIME_WINDOW, start=start, end=start + timedelta(days=days))


# --- The page ------------------------------------------------------------------------------------


def test_the_diary_page_is_read_with_meals_times_and_totals():
    found = page.diary(diary_html(MEALS[date(2026, 11, 29)]))
    assert [e["name"] for e in found["entries"]] == ["Synthetic Oats", "Synthetic Milk", "Synthetic Stew"]
    first = found["entries"][0]
    assert first["amount"] == "60 g" and first["meal"] == "Breakfast" and first["time"] == "07:45"
    assert (first["kcal"], first["fat"], first["carbs"], first["protein"]) == (220, 4.1, 35.0, 8.0)
    assert found["entries"][2]["meal"] == "Dinner" and found["entries"][2]["kcal"] == 1450  # "1,450 kcal"
    totals = found["totals"]
    assert totals["kcal"] == 1798 and totals["sugar"] == 12.5 and totals["fibre"] == 21 and totals["salt"] == 0.85


def test_an_extra_column_does_not_shift_the_values():
    found = page.diary(diary_html(MEALS[date(2026, 11, 30)], extra_column=True))
    assert found["entries"][0]["protein"] == 20.0 and found["totals"]["kcal"] == 410
    assert found["entries"][0]["name"] == "Synthetic Own Soup" and found["entries"][0]["amount"] == ""


def test_a_signed_in_page_without_a_sign_out_link_is_read():
    """request, 2026-12-13: fddb failed again and again though the sign-in worked; fddb's new page head has no link to
    sign out. Only the sign-in form means signed out."""
    html = diary_html(MEALS[date(2026, 11, 30)]).replace(LOGOUT, '<header class="header-search"></header>')
    assert page.diary(html)["entries"]
    with pytest.raises(page.LoggedOut):
        page.diary(diary_html(MEALS[date(2026, 11, 30)], signed_in=False))


def test_entries_of_the_diary_count_as_signed_in_even_with_a_login_link_elsewhere():
    """A signed-in page still failed with "login-link". Only the owner sees the diary's
    entries, so they win over a "Login" link of a shop or an app; an empty day still needs a page not signed out."""
    shop = '<a href="https://shop.example/account">Login</a>'
    html = diary_html(MEALS[date(2026, 11, 30)]).replace(LOGOUT, shop)
    assert page.diary(html)["entries"][0]["name"] == "Synthetic Own Soup"
    with pytest.raises(page.LoggedOut) as out:
        page.diary(diary_html([]).replace(LOGOUT, shop))
    assert str(out.value) == "login-link shop.example; frame"


def test_a_changed_page_never_gives_numbers():
    broken = diary_html(MEALS[date(2026, 11, 30)]).replace("<th>Fat</th>", "<th>Fett?</th>")
    with pytest.raises(page.PageChanged):
        page.diary(broken)
    moved = diary_html(MEALS[date(2026, 11, 29)]).replace("(1,450 kcal)", "(14 kcal)")
    with pytest.raises(page.PageChanged):  # the entries no longer add up
        page.diary(moved)
    with pytest.raises(page.LoggedOut):
        page.diary(diary_html(MEALS[date(2026, 11, 30)], signed_in=False))
    assert page.diary(diary_html([])) == {"entries": [], "totals": {}}
    # an empty day is recognised by the page frame; without it the page changed
    with pytest.raises(page.PageChanged):
        page.diary(diary_html([]).replace(CHART, ""))


def test_a_day_is_asked_for_from_two_in_the_morning_german_time():
    start, end = day_window(date(2026, 11, 29))
    assert datetime.fromtimestamp(start, FDDB_TZ).hour == 2 and end - start == 24 * 3600 - 1
    winter, summer = day_window(date(2026, 3, 28)), day_window(date(2026, 3, 29))  # clocks change in between
    assert winter[1] + 1 == summer[0]  # no gap, no overlap


# --- The adapter ---------------------------------------------------------------------------------


def test_it_signs_in_once_and_reads_each_day(fddb):
    found = fddb.fetch(CREDS, window(date(2026, 11, 28), 3))
    by_day = {r.key: r for r in found.records}
    assert by_day["2026-11-28"].deleted  # nothing that day
    assert len(by_day["2026-11-29"].payload["entries"]) == 3
    assert by_day["2026-11-29"].occurred_at == datetime(2026, 11, 28, 23, 0, tzinfo=UTC)
    logins = [r for r in fddb.server.requests if "action=login" in str(r.url)]
    assert len(logins) == 1
    assert found.account_id == account_id(USER) and USER not in found.account_id


def test_the_password_goes_only_to_fddb_by_https_and_never_into_the_log(fddb, caplog):
    with caplog.at_level(logging.DEBUG):
        fddb.fetch(CREDS, window(date(2026, 11, 29), 2))
    assert all(r.url.scheme == "https" and r.url.host == "fddb.info" for r in fddb.server.requests)
    from urllib.parse import quote_plus

    carrying = [r for r in fddb.server.requests if quote_plus(PASSWORD).encode() in r.content]
    assert len(carrying) == 1 and carrying[0].method == "POST"
    assert PASSWORD not in caplog.text and USER not in caplog.text
    # the page the sign-in leads to is opened as a browser does, on fddb.info only and without the password
    landed = [r for r in fddb.server.requests if r.url.path == "/db/i18n/myday20/" and b"p=" not in r.url.query]
    assert len(landed) == 1 and landed[0].method == "GET"


def test_the_sign_in_leads_only_to_fddb(fddb):
    """2026-12-15: fddb leads the sign-in to "https://fddb.info//db/i18n/account/"; the page is opened, a page on
    another host never."""
    for location, opened in (
        ("https://fddb.info//db/i18n/account/", "/db/i18n/account/"),
        ("https://evil.example/db/", None),
        ("//evil.example/db/", None),
        ("http://fddb.info/db/", None),
    ):
        fddb.server.requests.clear()
        fddb.server.location = location
        fddb._client = None
        fddb.fetch(CREDS, window(date(2026, 11, 30), 1))
        after = [r.url.path for r in fddb.server.requests if r.method == "GET" and b"p=" not in r.url.query][1:]
        assert after == ([opened] if opened else []), (location, after)
        assert all(r.url.host == "fddb.info" for r in fddb.server.requests)


def test_a_wrong_password_is_reported_as_a_sign_in_problem(fddb):
    with pytest.raises(AuthError):
        fddb.verify({"username": USER, "password": "wrong"})


def test_an_ended_session_signs_in_again(fddb):
    fddb.fetch(CREDS, window(date(2026, 11, 29), 1))
    fddb.server.sessions.clear()  # fddb ended the session
    found = fddb.fetch(CREDS, window(date(2026, 11, 30), 1))
    assert found.records[0].payload["entries"][0]["name"] == "Synthetic Own Soup"
    assert len([r for r in fddb.server.requests if "action=login" in str(r.url)]) == 2


def test_a_session_that_does_not_hold_says_why_without_anything_personal(fddb):
    """request, 2026-12-14: "fddb funktioniert noch nicht". The detail tells how the sign-in went and what looked
    signed out: status, path, cookie names, never their values, the user name or the password."""
    fddb.server.page_override = diary_html([], signed_in=False)
    assert fddb.verify(CREDS).external_id  # fddb took the sign-in: connected, the fetch tries again later
    with pytest.raises(TransientError) as failed:  # not "needs attention": that stopped every fetch (2026-12-18)
        fddb.fetch(CREDS, window(date(2026, 11, 29), 1))
    detail = failed.value.detail
    assert detail.startswith("login 302 /db/i18n/myday20/ -> 200; cookies fddb;"), detail
    assert detail.endswith("login-link /db/i18n/account/; frame"), detail
    assert USER not in detail and PASSWORD not in detail and "s0" not in detail.split("cookies")[1]
    login = next(r for r in fddb.server.requests if "action=login" in str(r.url))
    assert parse_qs(login.content.decode(), keep_blank_values=True)["returnurl"] == [""]  # as the browser sends it


def test_a_changed_page_stops_the_import_with_a_clear_message(fddb):
    fddb.server.page_override = (
        f"<html>{LOGOUT}<table class='myday-table-std'><tr><th>New</th></tr><tr><td>x</td></tr></table></html>"
    )
    with pytest.raises(InvalidResponse, match="changed its page"):
        fddb.fetch(CREDS, window(date(2026, 11, 29), 1))


# --- Together with sync and mapping ------------------------------------------------------------------


@pytest.fixture
def installed(fddb):
    original = registry.get("fddb")
    registry.register(fddb)
    yield fddb
    registry.register(original)


@pytest.mark.django_db
def test_the_diary_becomes_values_of_the_area_nutrition(installed, make_user, caplog, monkeypatch):
    from sources import sync

    alice = make_user("alice@example.com")
    monkeypatch.setattr(sync.timezone, "now", lambda: datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
    _connected(alice)
    with caplog.at_level(logging.DEBUG):
        work()
    assert PASSWORD not in caplog.text
    assert all(r.status == "success" for r in runs(alice))
    assert set(records(alice, "diary")) == {"2026-11-29", "2026-11-30"}
    translate(alice)
    values = observations(alice)
    assert float(values["kindly:nutrition.energy"].value) in (1798.0, 410.0)
    assert "kindly:nutrition.protein" in values and values["kindly:nutrition.energy"].provenance == "app"


def _connected(user, initial_depth_days=7):
    with subject_context(user.subject_id):
        conn = SourceConnection.objects.create(
            subject_id=user.subject_id, source="fddb", initial_depth_days=initial_depth_days
        )
        kid, ciphertext = crypto.encrypt(CREDS, subject_id=user.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(subject_id=user.subject_id, connection=conn, key_id=kid, ciphertext=ciphertext)
    assert PASSWORD.encode() not in bytes(ciphertext)
    return conn


@pytest.mark.django_db
def test_a_session_that_does_not_hold_never_stops_the_fetches(installed, make_user):
    """request, 2026-12-18: "der fddb Abruf ist noch immer gestört". A lost session counted as a refused sign-in and
    stopped every fetch until the person checked the connection by hand; now it is tried again later."""
    from test_sync import state

    alice = make_user("alice@example.com")
    conn = _connected(alice)
    work()  # connected and fetched
    installed.server.page_override = diary_html([], signed_in=False)
    work(alice)
    with subject_context(alice.subject_id):
        conn.refresh_from_db()
    failed = state(alice, "diary")
    assert conn.status == SourceConnection.Status.ACTIVE
    assert failed.last_error_kind == "temporary" and failed.failures == 1
    installed.server.page_override = None  # fddb holds the session again: the next pass fetches
    work(alice)
    assert state(alice, "diary").failures == 0


@pytest.mark.django_db
def test_connections_stopped_by_the_lost_cookies_are_checked_again(make_user):
    """From 2026-12-08 to 2026-12-16 every sign-in with a session failed (core/net.py) and stopped its connection;
    the migration lets the worker check each once more."""
    import importlib

    from django.db import connections

    from conftest import db_role
    from core.routers import DATABASE

    stuck = importlib.import_module("sources.migrations.0027_check_stuck_connections_again")
    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    conns = [_connected(alice), _connected(bob)]
    for user, conn in zip((alice, bob), conns, strict=True):
        with subject_context(user.subject_id):
            SourceConnection.objects.filter(pk=conn.pk).update(
                status=SourceConnection.Status.NEEDS_ATTENTION, status_detail="x"
            )
    with db_role("kindly_owner"), connections[DATABASE].cursor() as cursor:  # as the migration runs
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")  # the test's own rows, still in its transaction
        for statement in stuck.FORWARD:
            cursor.execute(statement)
    for user, conn in zip((alice, bob), conns, strict=True):
        with subject_context(user.subject_id):
            conn.refresh_from_db()
        assert (conn.status, conn.status_detail) == (SourceConnection.Status.PENDING, "")


@pytest.mark.django_db
def test_connecting_asks_for_consent_to_the_risks(make_user):
    from test_sharing import signed_in

    make_user("alice@example.com")
    client = signed_in("alice@example.com")
    url = reverse("sources:connect", args=["fddb"])
    from conftest import source_question

    html = source_question(client, "fddb", "connect")["text"]
    assert client.get(url).status_code == 200 and 'name="credential_username"' in html and 'type="password"' in html
    assert "Bitte vor dem Verbinden lesen" in html  # the notes on the risk, in the server's words
    refused = client.post(url, {"credential_username": USER, "credential_password": PASSWORD, "initial_depth_days": 90})
    assert refused.status_code == 302 and refused.url == url
    told = client.post(
        "/api/v1/sources/fddb/ask/connect",
        {"values": {"credential_username": USER, "credential_password": PASSWORD, "initial_depth_days": "90"}},
        content_type="application/json",
    ).json()
    assert [f["name"] for f in told["page"]["form"]["fields"] if f["errors"]] == ["risk"]
    assert PASSWORD not in str(told)  # never rendered back
    done = client.post(
        url, {"credential_username": USER, "credential_password": PASSWORD, "initial_depth_days": 90, "risk": "on"}
    )
    assert done.status_code == 302 and done.url == reverse("sources:detail", args=["fddb"])
    with subject_context(_subject("alice@example.com")):
        assert SourceCredential.objects.count() == 1


def _subject(email):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(email=email).subject_id

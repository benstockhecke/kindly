"""
kindly's door for an outside advisor (ADR-0191): MCP at /mcp with sign-in by OAuth 2.1 (PKCE), registration only
for Claude's return address, the person's consent with the second factor, the four tools, the log and taking the
access back. Synthetic data only.
"""

import base64
import hashlib
import json
from urllib.parse import parse_qs, urlparse

import pytest
from django.urls import reverse

REDIRECT = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "synthetic-verifier-" + "x" * 40


def challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def rpc(client, token, method, params=None, ident=1):
    body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if ident is not None:
        body["id"] = ident
    return client.post(
        "/mcp", json.dumps(body), content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}", secure=True
    )


def sign_in(person_client, outsider):
    """Register as Claude does, let the person agree, and fetch a token."""
    registered = outsider.post(
        "/o/register/",
        json.dumps({"redirect_uris": [REDIRECT], "client_name": "Claude"}),
        content_type="application/json",
        secure=True,
    )
    assert registered.status_code == 201
    client_id = registered.json()["client_id"]
    query = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT,
        "scope": "advisor",
        "state": "synthetic-state",
        "code_challenge": challenge(VERIFIER),
        "code_challenge_method": "S256",
    }
    page = person_client.get("/o/authorize/", query, secure=True)
    assert page.status_code == 200 and "Claude" in page.content.decode()
    agreed = person_client.post("/o/authorize/", {**query, "allow": "Authorize"}, secure=True)
    assert agreed.status_code == 302 and agreed["Location"].startswith(REDIRECT)
    back = parse_qs(urlparse(agreed["Location"]).query)
    assert back["state"] == ["synthetic-state"]
    token = outsider.post(
        "/o/token/",
        {
            "grant_type": "authorization_code",
            "code": back["code"][0],
            "redirect_uri": REDIRECT,
            "client_id": client_id,
            "code_verifier": VERIFIER,
        },
        secure=True,
    )
    assert token.status_code == 200, token.content
    return token.json()["access_token"], client_id


@pytest.mark.django_db(databases=["default", "data"])
def test_an_advisor_signs_in_with_the_persons_consent_and_uses_the_tools(make_user, totp_for, monkeypatch):
    from django.test import Client

    from test_sharing import signed_in

    outsider = Client()
    # without a token: where to sign in
    first = outsider.post("/mcp", "{}", content_type="application/json", secure=True)
    assert first.status_code == 401 and "oauth-protected-resource" in first["WWW-Authenticate"]
    about = outsider.get("/.well-known/oauth-protected-resource", secure=True).json()
    assert about["resource"].endswith("/mcp") and about["scopes_supported"] == ["advisor"]
    server = outsider.get("/.well-known/oauth-authorization-server", secure=True).json()
    assert server["code_challenge_methods_supported"] == ["S256"] and server["registration_endpoint"].endswith(
        "/o/register/"
    )
    # only Claude's return address may register
    foreign = outsider.post(
        "/o/register/",
        json.dumps({"redirect_uris": ["https://evil.example/cb"]}),
        content_type="application/json",
        secure=True,
    )
    assert foreign.status_code == 400
    # ChatGPT may register too (request, 2026-12-16, with its fixed or its per-connector address
    for uri in ("https://chatgpt.com/connector_platform_oauth_redirect", "https://chatgpt.com/connector/oauth/a1B2"):
        ok = outsider.post(
            "/o/register/", json.dumps({"redirect_uris": [uri]}), content_type="application/json", secure=True
        )
        assert ok.status_code == 201, uri
    for uri in ("https://chatgpt.com/connector/oauth/a/../b", "https://chatgpt.com/connector/oauth/"):
        bad = outsider.post(
            "/o/register/", json.dumps({"redirect_uris": [uri]}), content_type="application/json", secure=True
        )
        assert bad.status_code == 400, uri
    assert server["authorization_response_iss_parameter_supported"] is True

    person = make_user("uma@example.com")
    client = signed_in("uma@example.com")
    # without the second factor nobody gets in
    plain = outsider.post(
        "/o/register/", json.dumps({"redirect_uris": [REDIRECT]}), content_type="application/json", secure=True
    ).json()["client_id"]
    refused = client.get(
        "/o/authorize/",
        {
            "response_type": "code",
            "client_id": plain,
            "redirect_uri": REDIRECT,
            "code_challenge": challenge(VERIFIER),
            "code_challenge_method": "S256",
        },
        secure=True,
    )
    assert refused.status_code == 403
    totp_for(person)
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    token, client_id = sign_in(client, outsider)

    hello = rpc(outsider, token, "initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
    assert hello["protocolVersion"] == "2025-06-18" and hello["capabilities"] == {"tools": {"listChanged": False}}
    assert rpc(outsider, token, "notifications/initialized", ident=None).status_code == 202
    names = [t["name"] for t in rpc(outsider, token, "tools/list").json()["result"]["tools"]]
    assert names == ["get_guidance", "check_plan_v2", "ask_kindly_v2", "get_reply", "report_decision", "set_load_rules"]

    def call(name, args):
        result = rpc(outsider, token, "tools/call", {"name": name, "arguments": args}).json()["result"]
        return json.loads(result["content"][0]["text"]), result["isError"]

    waiting, failed = call("get_guidance", {})
    assert not failed and waiting["status"] == "analysing"  # the assistant analyses the day first
    from test_advisor import analysis

    analysis(person, {"energy": "high", "limits": [], "wishes": [], "sleep": {}})
    seen, failed = call("get_guidance", {})
    assert not failed and seen["energy"] == "high" and seen["rules"]
    assert call("get_guidance", {"date": "2020-01-01"})[1]  # the past: refused
    from django.utils import timezone

    day = timezone.localdate().isoformat()
    checked, failed = call(
        "check_plan", {"items": [{"title": "Meeting", "date": day, "start": "10:00", "end": "11:00"}]}
    )
    assert not failed and checked["result"] == "ok"
    stored, failed = call("report_decision", {"check_id": checked["check_id"], "decision": "followed"})
    assert stored["stored"] is True and "kindly" in stored  # kindly follows the decision in its own calendar
    _err, failed = call("ask_kindly", {"question": "x"})
    assert failed  # too short
    # a question is answered by the assistant process, which sees the waiting message only once it is committed:
    # the tools never run in one transaction (request, 2026-12-17: every ask_kindly ended in "could not answer now")
    from django.db import connections

    from assistant import advisor
    from core.routers import DATABASE

    outside = len(connections[DATABASE].atomic_blocks)
    depth = []
    monkeypatch.setattr(
        advisor,
        "ask",
        lambda *a: depth.append(len(connections[DATABASE].atomic_blocks)) or {"answer": "Ja."},
    )
    assert call("ask_kindly_v2", {"question": "Passt ein Lauf?"}) == ({"answer": "Ja."}, False)
    # a client that kept the old list (claude.ai keeps a tool's fields under its name) still gets through
    assert call("ask_kindly", {"question": "Passt ein Lauf?"}) == ({"answer": "Ja."}, False)
    assert depth == [outside, outside]

    # the person sees it and takes the access back
    page = client.get(reverse("assistant:settings")).content.decode()
    assert "Claude" in page and "Meeting" in page
    client.post(reverse("assistant:settings"), {"action": "advisor_revoke"})
    assert rpc(outsider, token, "tools/list").status_code == 401


@pytest.mark.django_db(databases=["default", "data"])
@pytest.mark.parametrize("way", ["new password", "sessions ended", "second factor gone"])
def test_a_connected_advisor_does_not_outlive_the_recovery_of_an_account(way, make_user, totp_for):
    """Whoever connected an advisor from a session that was not theirs is out with a new password, with the end of
    all sessions by the administration, and without the second factor."""
    from allauth.account.signals import password_changed
    from allauth.mfa.models import Authenticator
    from django.test import Client

    from test_sharing import signed_in

    person = make_user("uma@example.com")
    client, outsider = signed_in("uma@example.com"), Client()
    totp_for(person)
    client.post(
        reverse("assistant:settings"),
        {"action": "key", "provider": "anthropic", "api_key": "sk-synthetic-0000000000000000000000000000"},
    )
    client.post(reverse("assistant:settings"), {"action": "consent", "agree": "on"})
    token, _client_id = sign_in(client, outsider)
    assert rpc(outsider, token, "tools/list").status_code == 200
    if way == "new password":
        request = client.get("/", secure=True).wsgi_request
        password_changed.send(sender=type(person), request=request, user=person)
        assert rpc(outsider, token, "tools/list").status_code == 401
    elif way == "sessions ended":
        from accounts.administration import end_sessions

        end_sessions(person)
        assert rpc(outsider, token, "tools/list").status_code == 401
    else:
        Authenticator.objects.filter(user=person).delete()
        answer = rpc(outsider, token, "tools/call", {"name": "get_guidance", "arguments": {}}).json()["result"]
        assert answer["isError"]

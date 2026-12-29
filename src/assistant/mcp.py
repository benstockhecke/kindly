"""
kindly's door for an outside advisor (ADR-0191): a small MCP server (Model Context Protocol, the way Claude and other
assistants call tools of another service) at ``/mcp``, with sign-in by OAuth 2.1.

How a time advisor in claude.ai gets in:

1. It calls ``/mcp`` without a token and gets 401 with where to read about the sign-in
   (``/.well-known/oauth-protected-resource``, RFC 9728), and from there kindly's sign-in server
   (``/.well-known/oauth-authorization-server``, RFC 8414).
2. It registers itself (``/o/register/``, RFC 7591), only with a return address on the list ``KINDLY_MCP_REDIRECTS``
   (Claude's and ChatGPT's), as a public client: it proves itself with PKCE, it has no secret.
3. The person signs in to kindly (with their second factor) and agrees on kindly's own page (``/o/authorize/``).
4. With the token it calls the four tools (assistant/advisor.py). django-oauth-toolkit does the tokens.

The protocol part is plain JSON-RPC over one POST (MCP "Streamable HTTP" without streams): ``initialize``,
``tools/list``, ``tools/call``, ``ping``. No session, nothing kept between calls but the log.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

logger = logging.getLogger("kindly.assistant")

SCOPE = "advisor"
VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")


def tools_version() -> str:
    """A short version of the tools offered: it changes whenever a tool or its description does."""
    import hashlib

    return "2." + hashlib.sha256(json.dumps(TOOLS, sort_keys=True).encode()).hexdigest()[:8]


MOST_BODY = 64 * 1024

# A client may keep the fields of a tool it once saw, under its name (claude.ai, 2026-12-18: get_reply came, but
# check_plan stayed without info_only even after connecting anew). A tool whose fields change gets a new name; the
# old name still works for a client that kept it.
FORMER = {"check_plan": "check_plan_v2", "ask_kindly": "ask_kindly_v2"}

TOOLS = [
    {
        "name": "get_guidance",
        "description": "kindly's view of a day for planning: the person's energy, limits the plan must respect (hard: a "
        "firm health limit), what should find room (wishes with minutes and time of day), tonight's sleep window, "
        "and the trainings kindly put into its own calendar. Plain words only; kindly never gives values or "
        "findings. Call it before planning a day.",
        "inputSchema": {
            "type": "object",
            "properties": {"date": {"type": "string", "description": "YYYY-MM-DD, today up to 14 days ahead"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "check_plan_v2",
        "description": "Before you put appointments into the person's calendar or change them, let kindly check them: "
        "per item ok, concerns or veto, with reasons. A veto stands for a firm health limit: then do not write it, "
        "ask the person what to do, and report their decision with report_decision. Concerns: you may plan it; tell "
        "the person. Give each item with title, date, start and end (HH:MM; both empty for all day), change (new, "
        "move: give the new time, cancel) and training (true for exercise). Appointments already in the "
        "calendar that do not involve the person (someone else's, only for information) name in info_only.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 12,
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "date": {"type": "string", "description": "YYYY-MM-DD"},
                            "start": {"type": "string", "description": "HH:MM"},
                            "end": {"type": "string", "description": "HH:MM"},
                            "change": {"type": "string", "enum": ["new", "move", "cancel"]},
                            "training": {"type": "boolean"},
                        },
                        "required": ["title", "date"],
                        "additionalProperties": False,
                    },
                },
                "info_only": {
                    "type": "array",
                    "maxItems": 30,
                    "items": {"type": "string", "maxLength": 80},
                    "description": "titles (or their beginnings) of appointments on those days that do not involve "
                    "the person, only for information (e.g. someone else's in a shared calendar): not counted as "
                    "their busy time",
                },
            },
            "required": ["items"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ask_kindly_v2",
        "description": "Talk with kindly's own assistant, the person's health advisor: it knows the person's data, "
        "its memory and the calendar, and answers in plain words (never values or findings). Use it to ask what fits "
        "and to exchange arguments: after a veto or concerns from check_plan_v2, give your reasons with its check_id; "
        "kindly's assistant weighs them and gives its verdict now (verdict: ok, concerns or veto). Go on in the same "
        "conversation with the conversation_id it returns. A reply can take up to a minute: with status "
        "'answering', call get_reply later instead of asking again. At most 40 a day.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "maxLength": 2000, "description": "your question or arguments"},
                "conversation_id": {"type": "string", "description": "to go on in a conversation; empty: a new one"},
                "check_id": {"type": "string", "description": "the check of check_plan_v2 it is about, if any"},
            },
            "required": ["question"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_reply",
        "description": "The reply of kindly's assistant in a conversation, when ask_kindly_v2 said 'answering'.",
        "inputSchema": {
            "type": "object",
            "properties": {"conversation_id": {"type": "string"}},
            "required": ["conversation_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "report_decision",
        "description": "After a veto or concerns from check_plan_v2, tell kindly what the person decided: followed "
        "(kindly's advice), overruled (the plan as it was) or changed (something else), with their reason in a "
        "few words if they gave one. kindly keeps decisions against its advice in mind. When the person followed kindly's "
        "advice to drop or move one of kindly's own trainings, kindly does it in its own calendar now (with the ways "
        "there and back) and says so under 'kindly' (changed_in_kindly_calendar); with status 'answering' fetch it "
        "with get_reply.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "check_id": {"type": "string"},
                "decision": {"type": "string", "enum": ["followed", "overruled", "changed"]},
                "note": {"type": "string", "maxLength": 200},
            },
            "required": ["check_id", "decision"],
            "additionalProperties": False,
        },
    },
    {
        "name": "set_load_rules",
        "description": "Appointments whose title begins with one of these words never count as load (how full a day "
        "is, the veto on a long day), e.g. daily routines that happen anyway: 'Duschen', 'Abendroutine'. They still "
        "hold their time. Only on the person's word: add or remove beginnings, with the person's reason; called "
        "without add and remove it lists the rules. The person sees and changes the list in kindly too.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "add": {"type": "array", "items": {"type": "string", "maxLength": 80}, "maxItems": 20},
                "remove": {"type": "array", "items": {"type": "string", "maxLength": 80}, "maxItems": 20},
                "why": {"type": "string", "maxLength": 200},
            },
            "additionalProperties": False,
        },
    },
]


def _words(value) -> list[str]:
    return [str(w) for w in value[:20]] if isinstance(value, list) else []


def _base(request) -> str:
    return f"https://{request.get_host()}"


def resource_metadata(request):
    """RFC 9728: what protects /mcp."""
    base = _base(request)
    return JsonResponse(
        {
            "resource": f"{base}/mcp",
            "authorization_servers": [base],
            "scopes_supported": [SCOPE],
            "bearer_methods_supported": ["header"],
            "resource_name": settings.KINDLY_BRAND_NAME,
        }
    )


def server_metadata(request):
    """RFC 8414: kindly's sign-in server."""
    base = _base(request)
    return JsonResponse(
        {
            "issuer": base,
            "authorization_endpoint": f"{base}/o/authorize/",
            "token_endpoint": f"{base}/o/token/",
            "revocation_endpoint": f"{base}/o/revoke_token/",
            "registration_endpoint": f"{base}/o/register/",
            "scopes_supported": [SCOPE],
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"],
            # RFC 9207: the answer names its issuer (ChatGPT then uses its fixed return address)
            "authorization_response_iss_parameter_supported": True,
        }
    )


def redirect_allowed(uri: str) -> bool:
    """A return address on the list ``KINDLY_MCP_REDIRECTS``; an entry ending in ``*`` allows one more path segment
    (ChatGPT's per-connector address ``https://chatgpt.com/connector/oauth/<id>``)."""
    import re

    for allowed in settings.KINDLY_MCP_REDIRECTS:
        if allowed.endswith("*"):
            if uri.startswith(allowed[:-1]) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", uri[len(allowed) - 1 :]):
                return True
        elif uri == allowed:
            return True
    return False


REGISTRATIONS_PER_HOUR = 20


@csrf_exempt
def register(request):
    """RFC 7591: a client registers itself, only with a return address on the list (Claude's)."""
    from oauth2_provider.models import get_application_model

    if request.method != "POST":
        return HttpResponse(status=405)
    if len(request.body) > 8 * 1024:
        return JsonResponse({"error": "invalid_client_metadata"}, status=400)
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"error": "invalid_client_metadata"}, status=400)
    uris = data.get("redirect_uris") if isinstance(data, dict) else None
    if not isinstance(uris, list) or not uris or not all(isinstance(u, str) and redirect_allowed(u) for u in uris):
        return JsonResponse(
            {"error": "invalid_redirect_uri", "error_description": "this return address is not allowed"}, status=400
        )
    Application = get_application_model()
    recent = Application.objects.filter(created__gte=timezone.now() - timedelta(hours=1)).count()
    if recent >= REGISTRATIONS_PER_HOUR:
        return JsonResponse({"error": "temporarily_unavailable"}, status=429)
    name = str(data.get("client_name") or "MCP client")[:80]
    app = Application.objects.create(
        name=name,
        client_type=Application.CLIENT_PUBLIC,
        authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
        redirect_uris=" ".join(uris),
        skip_authorization=False,
        client_secret="",
    )
    return JsonResponse(
        {
            "client_id": app.client_id,
            "client_id_issued_at": int(app.created.timestamp()),
            "client_name": name,
            "redirect_uris": uris,
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
            "scope": SCOPE,
        },
        status=201,
    )


def _unauthorized(request) -> HttpResponse:
    found = HttpResponse(status=401)
    found["WWW-Authenticate"] = (
        f'Bearer resource_metadata="{_base(request)}/.well-known/oauth-protected-resource", scope="{SCOPE}"'
    )
    return found


def _user(request):
    """The person the token belongs to, or None."""
    from oauth2_provider.oauth2_backends import get_oauthlib_core

    if not request.headers.get("Authorization", "").startswith("Bearer "):
        return None
    valid, found = get_oauthlib_core().verify_request(request, scopes=[SCOPE])
    if not valid or found.user is None or not found.user.is_active:
        return None
    return found.user


def _reply(ident, result=None, error=None) -> dict:
    body = {"jsonrpc": "2.0", "id": ident}
    if error is not None:
        body["error"] = error
    else:
        body["result"] = result
    return body


def _text(data, failed: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}], "isError": failed}


def _call(user, name: str, args: dict) -> dict:
    from core.rls import session_subject

    from . import advisor
    from .views import allowed, has_second_factor

    if not allowed(user) or not has_second_factor(user):  # as for the chat, on every call
        return _text({"error": "the assistant is not available for this account"}, failed=True)
    subject_id = user.subject_id
    try:
        # as the person, but not in one transaction: a question to the model is a waiting message the assistant
        # process must see at once (request, 2026-12-17: every ask_kindly ended in "kindly could not answer now")
        with session_subject(subject_id):
            if name == "get_guidance":
                day = timezone.localdate()
                if args.get("date"):
                    try:
                        day = date.fromisoformat(str(args["date"]))
                    except ValueError as error:
                        raise advisor.AdvisorError("date as YYYY-MM-DD") from error
                if not timezone.localdate() <= day <= timezone.localdate() + timedelta(days=14):
                    raise advisor.AdvisorError("date from today up to 14 days ahead")
                return _text(advisor.guidance(subject_id, day))
            if name == "check_plan_v2":
                return _text(advisor.check(subject_id, args.get("items"), args.get("info_only")))
            if name == "ask_kindly_v2":
                return _text(
                    advisor.ask(
                        subject_id,
                        str(args.get("question") or ""),
                        str(args.get("conversation_id") or ""),
                        str(args.get("check_id") or ""),
                    )
                )
            if name == "get_reply":
                return _text(advisor.reply(subject_id, str(args.get("conversation_id") or "")))
            if name == "set_load_rules":
                from planner import routines

                changed = routines.change(
                    subject_id,
                    _words(args.get("add")),
                    _words(args.get("remove")),
                    str(args.get("why") or ""),
                    "planner",
                )
                return _text({**changed, "rules": [r["start"] for r in changed["rules"]]})
            if name == "report_decision":
                return _text(
                    advisor.decide(
                        subject_id, str(args.get("check_id") or ""), str(args.get("decision") or ""), args.get("note")
                    )
                )
    except advisor.Analysing:
        return _text(advisor.ANALYSING)
    except advisor.AdvisorError as error:
        return _text({"error": str(error)}, failed=True)
    return _text({"error": f"unknown tool {name}"}, failed=True)


@csrf_exempt
def endpoint(request):
    """The MCP endpoint: JSON-RPC by POST, a token of the person required for everything."""
    if request.method != "POST":
        return HttpResponse(status=405, headers={"Allow": "POST"})
    user = _user(request)
    if user is None:
        return _unauthorized(request)
    if len(request.body) > MOST_BODY:
        return JsonResponse(_reply(None, error={"code": -32600, "message": "too large"}), status=413)
    try:
        message = json.loads(request.body or b"")
    except ValueError:
        return JsonResponse(_reply(None, error={"code": -32700, "message": "parse error"}), status=400)
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return JsonResponse(_reply(None, error={"code": -32600, "message": "invalid request"}), status=400)
    method, ident = message["method"], message.get("id")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}
    if "id" not in message:  # a notification (e.g. notifications/initialized): nothing to answer
        return HttpResponse(status=202)
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {"listChanged": False}},
            # the version changes with the tools, so a client that keeps the list knows to fetch it again (Ben,
            # 2026-12-18: claude.ai kept the old list after an update); without a session no notification can go out
            "serverInfo": {"name": f"{settings.KINDLY_BRAND_NAME}-health-advisor", "version": tools_version()},
            "instructions": (
                f"{settings.KINDLY_BRAND_NAME} is the person's health advisor. Read get_guidance before planning; "
                "let check_plan_v2 check what you want to put into the calendar; a veto means: do not write it. When "
                "you see it differently, talk it over with kindly's assistant (ask_kindly_v2 with the check_id): both "
                "of you give your reasons; if the veto stands, ask the person, then report_decision. A list that still "
                "names check_plan and ask_kindly is older: they work, without the newer fields. Daily routines the person "
                "does not want counted as load go into set_load_rules, on the person's word."
            ),
        }
        return JsonResponse(_reply(ident, result))
    if method == "ping":
        return JsonResponse(_reply(ident, {}))
    if method == "tools/list":
        return JsonResponse(_reply(ident, {"tools": TOOLS}))
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        name = FORMER.get(name, name)  # an old name, from a client that kept the old list
        if name not in {t["name"] for t in TOOLS}:
            return JsonResponse(_reply(ident, error={"code": -32602, "message": "unknown tool"}))
        logger.info("advisor tool called: %s", name)  # the name only, never what was asked
        return JsonResponse(_reply(ident, _call(user, name, args)))
    return JsonResponse(_reply(ident, error={"code": -32601, "message": "method not found"}))


def authorize_view():
    """kindly's page where the person lets an advisor in (built lazily: the OAuth app must be loaded)."""
    from oauth2_provider.views import AuthorizationView

    from .views import allowed, has_second_factor

    class Authorize(AuthorizationView):
        template_name = "assistant/authorize.html"

        def dispatch(self, request, *args, **kwargs):
            user = request.user
            if user.is_authenticated and (not allowed(user) or not has_second_factor(user)):
                from django.shortcuts import render

                return render(
                    request,
                    "assistant/authorize.html",
                    {"blocked": True, "second_factor": has_second_factor(user)},
                    status=403,
                )
            return super().dispatch(request, *args, **kwargs)

    return Authorize.as_view()

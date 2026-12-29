"""
The start page as the assistant gets to know it (ADR-0180): what was just shown, widget by widget, with the areas
of the values behind it. The assistant app keeps it and decides, when it reads, what the person allows.
"""

from __future__ import annotations


def _lines(widget: dict, body: dict, ctx) -> tuple[list[str], set]:
    """(lines, areas of the values behind them) of one widget; ([], set()) for a widget that is only named."""
    kind = body.get("kind")
    if kind == "advice":
        return [f"{i['title']}: {i['text']}" for i in body.get("items") or []], set()
    if kind == "assistant_board":
        found = []
        for block in body.get("blocks") or []:
            words = [str(block.get(k) or "") for k in ("title", "text", "question") if block.get(k)]
            if words:
                found.append(": ".join(words))
        return found, set()
    if kind == "value":
        concept = ctx["concepts"].get(widget["s"].get("code"))
        return ([str(body.get("sentence") or "")], set(concept.domains or ())) if concept else ([], set())
    if kind == "hrv" and body.get("name"):
        from . import views

        code = ((views._hrv(widget, ctx).get("status")) or {}).get("code")
        feature = ctx["features"].get(code)
        if feature is None:
            return [], set()
        lines = [f"{body['name']}: {body['text']}"] + ([str(body["together"])] if body.get("together") else [])
        return lines, set(feature.domains or ())
    return [], set()


def remember(user, statement: dict | None, fresh, widgets: list[dict], layout, ctx) -> None:
    """Hands the page to the assistant's memory; only for a person whose assistant is set up, and never in the
    way of the page itself."""
    import logging

    try:
        from assistant import overview
        from assistant.views import _ready, settings_of

        from . import widgets as W

        if not _ready(settings_of(user.subject_id)):
            return
        said = None
        if statement:
            text = " ".join(str(statement.get(k) or "") for k in ("overall", "notable")).strip()
            codes = [set(ctx["concepts"][c].domains or ()) for c in fresh if c in ctx["concepts"]]
            said = {"text": text, "codes": codes}
        shown = []
        for raw, built in zip(layout, widgets):
            lines, domains = _lines(raw, built["body"], ctx)
            shown.append(
                {
                    "type": raw["type"],
                    "name": str(W.KINDS[raw["type"]].name),  # the kind of widget, which says nothing about the person
                    "title": built["title"],  # may name a value: only for who may read its area
                    "lines": lines,
                    "domains": domains,
                }
            )
        overview.remember(user.subject_id, said, shown)
    except Exception:  # noqa: BLE001 - the page comes first; the reason goes to the log, without content
        logging.getLogger(__name__).exception("the start page could not be handed to the assistant")

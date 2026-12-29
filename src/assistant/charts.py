"""
Charts in the chat (request, 2026-12-15: "Diagramme einbetten … die LLM soll die gleichen Freiheiten haben wie ich
unter Analyse, allerdings natürlich nur für freigegebene Dinge").

The model only says *what* to show, in the words of the analysis workspace (analysis/boards.py): the kind of chart,
the values, up to four periods (a period of its own choosing is a closer look at part of a chart), the days to
include, grouping, smoothing. kindly checks the wish like a board the person built, reads the numbers itself and
computes the chart; the model never hands over a number to draw. Only values whose areas the person allowed (the
same rule as get_values and get_analyses), only values with data.

The computed chart is stored with the answer (sealed like its text) and drawn by the site's chart library
(static/js/boardcharts.js) in the chat window and in the chat widget.
"""

from __future__ import annotations

from django.utils import timezone

MAX_CHARTS = 3  # per answer

# the words the model uses, mapped onto the board's short keys
_TRANSFORMS = ("none", "avg7", "avg", "dev", "log")


def allowed(subject_id, domains) -> tuple[dict, set[str]]:
    """(the feature catalogue, the codes the assistant may draw: data stored and an allowed area)."""
    from analysis import data

    features = data.feature_catalogue()
    stored = data.stored_features(subject_id)
    return features, {c for c in stored if c in features and set(features[c].domains) & set(domains)}


def values(subject_id, domains) -> list[dict]:
    """What the assistant can draw: code, name and area, grouped by area like the editor of the workspace."""
    from analysis import boards

    features, codes = allowed(subject_id, domains)
    return [{k: v[k] for k in ("code", "name", "area")} for v in boards.options(features, codes)["values"]]


def _value(raw) -> dict | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("code"), str):
        return None
    value = {"f": raw["code"], "t": raw.get("transform") if raw.get("transform") in _TRANSFORMS else "none"}
    if value["t"] == "avg":
        value["w"] = raw.get("window")
    return value


def wished(args: dict) -> dict:
    """The model's wish as the raw config of a one-chart board (checked afterwards by boards.clean)."""
    chart = {
        "id": "c1",
        "type": args.get("type") or "line",
        "title": args.get("title") or "",
        "width": 3,
        "filter": args.get("days") or "all",
        "values": [v for v in (_value(v) for v in args.get("values") or []) if v],
        "x": _value(args.get("x")),
        "lag": args.get("lag", 0),
        "group": args.get("group"),
        "sums": args.get("sums") is True,
        "mark": args.get("mark"),
        "scale": args.get("scale"),
        "res": args.get("resolution"),
        "ma": args.get("moving_averages") or [],
        "trend": args.get("trend") is True,
        "curve": args.get("curve") is True,
    }
    periods = []
    for p in args.get("periods") or []:
        if isinstance(p, dict) and p.get("preset"):
            periods.append({"preset": str(p["preset"])})
        elif isinstance(p, dict):
            periods.append({"start": p.get("start"), "end": p.get("end"), "name": p.get("name") or ""})
    return {"periods": periods, "charts": [chart]}


def show(subject_id, domains, args: dict) -> tuple[dict | None, dict]:
    """(the chart for the chat or None, what the model is told)."""
    from analysis import boards, data

    features, codes = allowed(subject_id, domains)
    raw = wished(args if isinstance(args, dict) else {})
    named = {v["f"] for v in raw["charts"][0]["values"]} | (
        {raw["charts"][0]["x"]["f"]} if raw["charts"][0]["x"] else set()
    )
    refused = sorted(named - codes)
    if refused:
        return None, {"error": "not allowed or no data; take codes from list_chart_values", "codes": refused}
    config = boards.clean(raw, codes)
    if not config["charts"]:
        return None, {"error": "this chart needs other values (a scatter: x and one value; every kind: a value)"}
    today = timezone.localdate()
    since = boards.since_of(config, today)
    frame = data.matrix(boards.codes_of(config), since=since)
    result = boards.compute(config, frame, features, today)
    shown = result["charts"]["c1"]
    title = config["charts"][0]["title"]
    if not title:
        if shown.get("x") and shown.get("y"):
            title = f"{shown['y']['name']} ↔ {shown['x']['name']}"
        elif shown.get("value"):
            title = shown["value"]["name"]
        else:
            title = " · ".join(v["name"] for v in shown.get("values") or [])
    chart = {"title": str(title)[:120], "chart": shown, "periods": result["periods"]}
    told = {
        "shown": "The person sees the chart under your answer.",
        "title": chart["title"],
        "periods": result["periods"],
    }
    told.update(_summary(shown))
    return chart, told


def _summary(shown: dict) -> dict:
    """The figures the workspace shows with a chart, for the model to talk about; never the single days."""
    found = {}
    if shown.get("stats"):  # over time: per value and period
        found["stats"] = shown["stats"]
    if shown.get("x") and isinstance(shown.get("periods"), list):  # X against Y: the line through the points
        found["trend_per_period"] = [p.get("trend") for p in shown["periods"]]
        found["when"] = str(shown.get("when") or "")
    if shown.get("value") and shown.get("trend") is not None:  # patterns
        found["trend"] = shown["trend"]
    return found

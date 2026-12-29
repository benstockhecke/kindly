"""
How results are shown (ADR-0017, section 5, and its addendum on usability).

The result pages follow what is known about showing many correlations to
people (Jones & Kelly 2018, Exist study): fewer, more interesting items help
more than a long list filtered by significance alone. So:

* the main list holds only connections that are stable, not expected by
  construction (a training raises the day's active calories) and at least
  of moderate strength, one per pair of values (the strongest delay; the
  others are named in its numbers), grouped by the two areas they connect,
  the strongest first, a few per group, the strongest groups only;
* weaker, expected and unstable ones stay available, folded away;
* every item is one short line in plain words with the time order of the two
  values (night before / same day / next night); the numbers are one click
  away (progressive disclosure).

Pure functions on stored results, so old orders are shown the same way.
"""

from __future__ import annotations

import math
import re

from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext, pgettext

from health.units import DURATION_UNITS, amount, is_duration, minutes_text

from .features import (
    CLOCK_TIMES,
    COMPOSITES,
    FAMILY_NAMES,
    KNOWN_TWINS,
    PLURAL,
    clock,
    constructed,
    obvious,
    outside,
    therapy,
)

SHOWN_PER_GROUP = 3
MAIN_LEVEL = 3  # moderate or clear
SHOWN_GROUPS = 8  # the other pairs of areas are folded away
# very weak / weak / moderate / clear, for the partial correlation of day-to-day connections within one person, which
# lie typically at 0.1-0.25 (ADR-0165; the old 0.1/0.3/0.5 fitted the inflated slope per standard deviation)
LEVELS = (0.1, 0.2, 0.3)


def short_name(feature, code: str) -> str:
    """The name without its explanation in brackets ("HRV (night average,
    RMSSD)" -> "HRV"); the full name is in the details."""
    name = str(feature.name) if feature else code
    shorter = re.sub(r"\s*\([^)]*\)\s*$", "", name)
    return shorter or name


def days_a_week(share: float, *, change: bool = False) -> str:
    """A yes/no value's average (a share of days) in days: "on 3 of 7 days"; a change in it: "1 day a week"
    (request, 2026-12-12: "Trainingstag … im Schnitt 1 statt 0")."""
    days = round(share * 7)
    if change:
        return ngettext("%(n)s day a week", "%(n)s days a week", days) % {"n": days}
    return ngettext("on %(n)s of 7 days", "on %(n)s of 7 days", days) % {"n": days}


def level(effect: float) -> int:
    """1 (very weak) to 4 (clear)."""
    return 1 + sum(abs(effect) >= limit for limit in LEVELS)


def _direction(feature, higher: bool) -> str:
    if feature is not None and feature.up:
        return str(feature.up if higher else feature.down)
    return _("higher") if higher else _("lower")


def _night(feature) -> bool:
    return bool(feature and feature.night)


def timing(first, second, lag: int) -> str:
    """When the second value was measured, seen from the first one. Night
    values belong to the day of waking up (a lag of 0 between a day and a
    night value means: the night before that day)."""
    if _night(first) and _night(second):
        return (
            _("in the same night")
            if lag == 0
            else (_("in the next night") if lag == 1 else _("%(n)s nights later") % {"n": lag})
        )
    if not _night(first) and not _night(second):
        return (
            _("on the same day")
            if lag == 0
            else (_("on the next day") if lag == 1 else _("%(n)s days later") % {"n": lag})
        )
    if _night(first):  # night, then day
        return _("on the day after") if lag == 0 else _("%(n)s days later") % {"n": lag + 1}
    # day, then night
    if lag == 0:
        return _("in the night before")
    return _("in the following night") if lag == 1 else _("in the %(n)s. night after") % {"n": lag}


def finding(item: dict, features: dict, known=None) -> dict:
    """One connection as the page shows it. ``known``: the connections backed by studies (evidence.rules())."""
    first_code, second_code, lag = item["x"], item["y"], item["lag"]
    first, second = features.get(first_code), features.get(second_code)
    if outside(second) and not outside(first):
        if lag:
            return None  # the weather after a value of the person: it cannot be the outcome
        first_code, second_code, first, second = second_code, first_code, second, first  # the weather first
    why = constructed(first, second, lag)  # before turning the pair round for the sentence
    plain = None if why else obvious(first, second, lag)
    if lag == 0 and not _night(first) and _night(second):
        # same calendar day, but the night came first: say it in that order
        first_code, second_code, first, second = second_code, first_code, second, first
    families = frozenset({getattr(first, "family", first_code), getattr(second, "family", second_code)})
    effect = item["effect"]
    # how often the second value lay on the same side of its middle as the first: 0.5 + arcsin(r) / π
    # (AN-15; natural frequencies, Gigerenzer & Edwards 2003)
    share = round(100 * (0.5 + math.asin(max(-1.0, min(1.0, abs(effect)))) / math.pi))
    return {
        "first_code": first_code,
        "second_code": second_code,
        "lag": lag,
        "first": short_name(first, first_code),
        "second": short_name(second, second_code),
        "first_full": str(first.name) if first else first_code,
        "second_full": str(second.name) if second else second_code,
        "first_word": _direction(first, True),
        "first_low_word": _direction(first, False),
        "second_word": _direction(second, effect > 0),
        "when": timing(first, second, lag),
        "level": level(effect),
        "effect": effect,
        "low": item.get("low"),
        "high": item.get("high"),
        "n": item.get("n"),
        "q": item.get("q"),
        "stable": item.get("stable", False),
        "share": share,
        # the 95 % range includes 0, or it does not hold once the other delays are counted too (AN-02):
        # no clear direction, whatever the number says
        "uncertain": (item.get("low") is not None and item["low"] <= 0 <= item["high"]) or item.get("clear") is False,
        "few_days": bool(item.get("few_days")),
        "expected": why is not None,
        "obvious": plain is not None,
        "why": str(why or plain or ""),
        "families": families,
        "pair": frozenset({first_code, second_code}),
        "also": [],
        # ADR-0071: a connection with a therapy value is never shown without this hint, never on the start page
        "therapy": therapy(first_code) or therapy(second_code),
        # ADR-0156: what qualified studies say about this pair, and whether the person's data point the same way
        "backed": _backed(item, features, known, effect),
    }


def _backed(item: dict, features: dict, known, effect: float) -> list:
    from . import evidence

    if known is None:
        known = evidence.rules()
    return evidence.describe(evidence.matching(known, features, item["x"], item["y"], item["lag"]), effect)


def _area(family: str) -> str:
    return str(FAMILY_NAMES.get(family, family))


# Presented discovery pages of finished runs, in this process (ADR-0100): a
# finished run never changes, so its page is kept by run, version of this
# text and language. In memory only, never written anywhere.
PRESENT_VERSION = 6  # 3: backed by studies (ADR-0156); 4: partial correlation (ADR-0165)
_PRESENTED: dict = {}
KEEP_PRESENTED = 32


def discovery_of(run, features: dict) -> dict:
    """``discovery`` of a finished run, presented once per process. Shared:
    callers read it and never change it."""
    from django.utils.translation import get_language

    key = (run.pk, run.recipe_version, run.finished_at, PRESENT_VERSION, get_language())
    page = _PRESENTED.get(key)
    if page is None:
        page = discovery(run.result, features)
        if len(_PRESENTED) >= KEEP_PRESENTED:
            _PRESENTED.pop(next(iter(_PRESENTED)))
        _PRESENTED[key] = page
    return page


def _joined(names: list) -> str:
    if len(names) == 1:
        return names[0]
    return _("%(some)s and %(last)s") % {"some": ", ".join(names[:-1]), "last": names[-1]}


def twin_groups(result: dict, known: bool = True) -> list[list[str]]:
    """Values that move in step, as groups (the person's own data and, with ``known``, KNOWN_TWINS)."""
    parent: dict = {}

    def root(code):
        while parent.get(code, code) != code:
            code = parent[code]
        return code

    for x, y, *_rest in [*result.get("twins", []), *(KNOWN_TWINS if known else ())]:
        a, b = root(x), root(y)
        if a != b:
            parent[max(a, b)] = min(a, b)
    groups: dict = {}
    for code in parent:
        groups.setdefault(root(code), {root(code)}).add(code)
    return [sorted(g) for g in groups.values()]


def combine(every: list, result: dict, features: dict) -> list:
    """request, 2026-12-09: values that move in step (steps and distance) are one finding, their names joined; a score
    next to what it is computed from (the sleep rating and HRV or sleep duration), with the same value on the other
    side and the same delay, follows along in the finding on what goes in."""
    rep = {code: group[0] for group in twin_groups(result) for code in group}
    rep_of = lambda code: rep.get(code, code)  # noqa: E731
    kept, groups = [], {}
    for f in sorted(every, key=lambda f: -abs(f["effect"])):
        if rep_of(f["first_code"]) == rep_of(f["second_code"]):  # the two move in step: nothing to find
            f.update(expected=True, why=_("The two move almost in step on the same day."))
            kept.append(f)
            continue
        key = (rep_of(f["first_code"]), rep_of(f["second_code"]), f["lag"], f["effect"] > 0, f["obvious"])
        leader = groups.get(key)
        if leader is None:
            groups[key] = f
            f.update(
                first_codes=[f["first_code"]],
                second_codes=[f["second_code"]],
                firsts=[f["first"]],
                seconds=[f["second"]],
                merged=[],
                follows=[],
            )
            kept.append(f)
            continue
        leader["merged"].append(f)
        for side in ("first", "second"):
            if f[f"{side}_code"] not in leader[f"{side}_codes"]:
                leader[f"{side}_codes"].append(f[f"{side}_code"])
                leader[f"{side}s"].append(f[side])
        # one word for all of them, or the plain one when they differ (longer steps?)
        if f["first_word"] != leader["first_word"]:
            leader["first_word"] = _("higher")
        if f["second_word"] != leader["second_word"]:
            leader["second_word"] = _("higher") if leader["effect"] > 0 else _("lower")
    for f in kept:
        f.setdefault("firsts", [f["first"]])
        f.setdefault("seconds", [f["second"]])
        f.setdefault("merged", [])
        f.setdefault("follows", [])
        # the numbers and the picture are of the strongest pair only: their names alone
        f["first_one"], f["second_one"], f["first_one_many"] = f["first"], f["second"], f["first_code"] in PLURAL
        f["first"], f["second"] = _joined(f["firsts"]), _joined(f["seconds"])
        f["first_many"] = len(f["firsts"]) > 1 or f["first_code"] in PLURAL
        f["second_many"] = len(f["seconds"]) > 1 or f["second_code"] in PLURAL
    # a score follows along in the finding on what it is computed from
    leaders = [f for f in kept if not f["expected"]]  # an obvious one takes its score into the folded list too
    found = []
    for f in kept:
        moved = False
        for side, other in (("second", "first"), ("first", "second")):
            composite = COMPOSITES.get(f[f"{side}_code"])
            if composite is None or len(f.get(f"{side}s", [])) > 1:
                continue
            parts, why = composite
            for g in leaders:
                if g is f or g["lag"] != f["lag"] or rep_of(g[f"{other}_code"]) != rep_of(f[f"{other}_code"]):
                    continue
                part = features.get(g[f"{side}_code"])
                if g[f"{side}_code"] in parts or getattr(part, "family", None) in parts:
                    g["follows"].append(
                        {
                            "code": f[f"{side}_code"],
                            "name": f[side],
                            "word": f[f"{side}_word"]
                            if side == "second"
                            else (f["first_word"] if f["effect"] * g["effect"] > 0 else f["first_low_word"]),
                            "why": str(why),
                            "effect": f["effect"],
                            "side": side,
                        }
                    )
                    moved = True
                    break
            if moved:
                break
        if not moved:
            found.append(f)
    for g in found:  # one explanation for the scores computed the same way, after the last of them (request, 2026-12-12
        first_seen = {}
        for x in g["follows"]:
            first_seen.setdefault(x["why"], len(first_seen))
        follows = g["follows"] = sorted(g["follows"], key=lambda x: first_seen[x["why"]])
        for x, after in zip(follows, follows[1:], strict=False):
            if x["why"] == after["why"]:
                x["why"] = ""
    return found


def discovery(result: dict, features: dict) -> dict:
    """Groups for the page: main (stable, not expected), expected, obvious,
    unstable."""
    from . import evidence

    known = evidence.rules()
    every = combine(
        [f for f in (finding(f, features, known) for f in result.get("findings", [])) if f is not None],
        result,
        features,
    )
    plain = [f for f in every if f["obvious"]]
    items = [f for f in every if not f["obvious"]]
    strongest: dict = {}
    for f in sorted((f for f in items if f["stable"] and not f["expected"]), key=lambda f: -abs(f["effect"])):
        if f["pair"] in strongest:
            strongest[f["pair"]]["also"].append(f)
        else:
            strongest[f["pair"]] = f
    candidates = list(strongest.values())
    main = [f for f in candidates if f["level"] >= MAIN_LEVEL]
    groups: dict = {}
    for f in sorted(main, key=lambda f: -abs(f["effect"])):
        title = " · ".join(sorted(_area(family) for family in f["families"]))
        groups.setdefault(title, []).append(f)
    ordered = sorted(groups.items(), key=lambda g: -abs(g[1][0]["effect"]))
    return {
        "groups": [
            {"title": title, "shown": rows[:SHOWN_PER_GROUP], "more": rows[SHOWN_PER_GROUP:]}
            for title, rows in ordered[:SHOWN_GROUPS]
        ],
        "more_groups": [{"title": title, "rows": rows} for title, rows in ordered[SHOWN_GROUPS:]],
        "main_count": len(main),
        "weaker": [f for f in candidates if f["level"] < MAIN_LEVEL],
        "expected": [f for f in items if f["expected"]],
        "obvious": plain,
        "unstable": [f for f in items if not f["stable"] and not f["expected"]],
        "not_listed": max(0, result.get("significant", 0) - len(items)),
        "twins": [[short_name(features.get(c), c) for c in group] for group in twin_groups(result, known=False)],
    }


def highlights(page: dict, count: int, therapy: bool = True) -> list:
    """The strongest connections of a discovery page (one per pair), for the
    overview of the analysis page; ``therapy`` False leaves out those with a
    therapy value (the start page, ADR-0071)."""
    rows = [f for group in page["groups"] for f in group["shown"] if therapy or not f["therapy"]]
    return sorted(rows, key=lambda f: -abs(f["effect"]))[:count]


def _number(value, decimals: int) -> str:
    return formats.number_format(round(value, decimals), decimals, force_grouping=True)


DOT_W, DOT_H, DOT_TOP, DOT_BOTTOM = 300, 152, 16, 108  # the picture's frame (SVG units)


def dotplot(parts: dict | None, item: dict, features: dict) -> dict | None:
    """A dot chart of methods.thirds for a finding: the second value's mean
    (dot) and middle half (whisker) on the days with a low, middle and high
    first value. None if there is too little data or the plain means point
    the other way than the adjusted connection (the picture would mislead)."""
    if not parts:
        return None
    first, second = features.get(item["first_code"]), features.get(item["second_code"])
    rows = parts["parts"]
    if (rows[2]["mean"] - rows[0]["mean"]) * item["effect"] <= 0:
        return None
    xd = getattr(first, "decimals", 1)
    yd = getattr(second, "decimals", 1)
    from health.units import is_duration, shown_unit

    def own(v, feature, decimals):  # a time of day as a clock time, a duration in hours and minutes
        code = getattr(feature, "code", "")
        if code in CLOCK_TIMES:
            return clock(v)
        if is_duration(getattr(feature, "unit", None), code.removeprefix("obs:")):
            return amount(v, feature.unit, decimals, code=code.removeprefix("obs:"))
        return _number(v, decimals)

    def unit_of(feature):
        code = getattr(feature, "code", "")
        return "" if code in CLOCK_TIMES or not feature else shown_unit(feature.unit, code.removeprefix("obs:"))

    unit = unit_of(second)
    low = min(r["q1"] for r in rows)
    high = max(r["q3"] for r in rows)
    span = (high - low) or 1.0
    y = lambda v: DOT_BOTTOM - (v - low) / span * (DOT_BOTTOM - DOT_TOP)  # noqa: E731
    latest = parts.get("latest")
    names = (_("low"), _("middle"), _("high"))
    # bounds that would read the same ("16–16", "up to 16", "from 16"): one decimal more, up to two (request, 2026-12-12
    edges = (rows[0]["x_high"], rows[1]["x_low"], rows[1]["x_high"], rows[2]["x_low"])
    for _more in range(2):
        shown_edges = [own(v, first, xd) for v in edges]
        if shown_edges[1] != shown_edges[2] and shown_edges[0] != shown_edges[3]:
            break
        xd += 1
    ranges = (
        _("up to %(v)s") % {"v": own(rows[0]["x_high"], first, xd)},
        "%s–%s" % (own(rows[1]["x_low"], first, xd), own(rows[1]["x_high"], first, xd)),
        _("from %(v)s") % {"v": own(rows[2]["x_low"], first, xd)},
    )
    dots = []
    for i, r in enumerate(rows):
        # coordinates as text: the template would write a float with a decimal comma
        dots.append(
            {
                "x": 50 + i * 100,
                "y": f"{y(r['mean']):.1f}",
                "top": f"{y(r['q3']):.1f}",
                "bottom": f"{y(r['q1']):.1f}",
                "value": own(r["mean"], second, yd),
                "name": names[i],
                "range": ranges[i],
                "n": r["n"],
                "latest": bool(latest and latest["part"] == i),
            }
        )
    result = {
        "dots": dots,
        "unit": unit,
        "width": DOT_W,
        "height": DOT_H,
        "summary": " · ".join(f"{d['name']}: {d['value']} {unit}".strip() for d in dots),
    }
    if latest:
        from datetime import date

        result["latest"] = {
            "value": own(latest["value"], first, xd),
            "unit": unit_of(first),
            "day": date.fromisoformat(latest["day"]),
            "part": names[latest["part"]],
        }
    return result


# --- Striking patterns of single values (ADR-0023) ------------------------------------------------------

PATTERN_CARDS = 6
PATTERNS_PER_FAMILY = 2
MINI_W, MINI_H, MINI_TOP, MINI_BOTTOM, MINI_LEFT, MINI_RIGHT = 300, 110, 10, 88, 8, 292


def _scale(values, top=MINI_TOP, bottom=MINI_BOTTOM):
    low, high = min(values), max(values)
    span = (high - low) or 1.0
    return lambda v: bottom - (v - low) / span * (bottom - top)


def _xs(count, left=MINI_LEFT, right=MINI_RIGHT):
    return [left + (right - left) * (i + 0.5) / count for i in range(count)]


def _path(points) -> str:
    return "".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points))


def pattern_cards(patterns: list, features: dict, twins=()) -> list:
    """The strongest patterns as cards: a sentence and a small picture (SVG
    coordinates as text: the template would write floats with a comma). A value that moves in step with one
    already shown, with a pattern of the same kind, is named on that card (request, 2026-12-09."""
    from datetime import date

    from django.utils.dates import WEEKDAYS, WEEKDAYS_ABBR

    cards, per_family, shown = [], {}, {}
    rep = {code: group[0] for group in twins for code in group}
    for item in patterns:
        feature = features.get(item["code"])
        if feature is None or outside(feature):  # the weather: no pattern of its own (request, 2026-12-08
            continue
        twin = (item["kind"], rep.get(item["code"]))
        if twin[1] is not None and twin in shown:
            shown[twin]["also"].append(short_name(feature, item["code"]))
            continue
        family = feature.family
        if per_family.get(family, 0) >= PATTERNS_PER_FAMILY:
            continue
        per_family[family] = per_family.get(family, 0) + 1
        name, decimals = short_name(feature, item["code"]), feature.decimals

        def value(v, code=item["code"], feature=feature, decimals=decimals):
            if feature.share:
                return days_a_week(v)
            if code in CLOCK_TIMES:
                return clock(v)
            return amount(v, feature.unit, decimals, code=code.removeprefix("obs:"))

        card = {"code": item["code"], "name": name, "kind": item["kind"], "size": item["size"], "also": []}
        shown[twin] = card
        w = words(feature, item["code"])  # later, longer, more or higher (request, 2026-12-09
        if item["kind"] == "weekday":
            means = item["means"]
            y = _scale(means)
            xs = _xs(7)
            card["dots"] = [
                {
                    "x": f"{xs[i]:.1f}",
                    "y": f"{y(m):.1f}",
                    "label": str(WEEKDAYS_ABBR[i]),
                    "value": value(m),
                    "high": m == max(means),
                }
                for i, m in enumerate(means)
            ]
            if item["weekend"]:
                higher = item["weekend_mean"] > item["weekday_mean"]
                card["text"] = _("%(more)s at the weekend: %(we)s instead of %(wd)s on weekdays") % {
                    "more": w["more"] if higher else w["less"],
                    "we": value(item["weekend_mean"]),
                    "wd": value(item["weekday_mean"]),
                }
            else:
                hi, lo = means.index(max(means)), means.index(min(means))
                card["text"] = _("%(most)s on %(high)s (%(hv)s), %(least)s on %(low)s (%(lv)s)") % {
                    "most": w["most"],
                    "least": w["least"],
                    "high": WEEKDAYS[hi],
                    "hv": value(means[hi]),
                    "low": WEEKDAYS[lo],
                    "lv": value(means[lo]),
                }
        elif item["kind"] in ("change", "trend"):
            weekly = item["weekly"]
            values = [v for _d, v in weekly]
            y = _scale(values)
            xs = _xs(len(weekly))
            card["path"] = _path(zip(xs, map(y, values)))
            if item["kind"] == "change":
                day = date.fromisoformat(item["day"])
                cut = next((i for i, (d, _v) in enumerate(weekly) if date.fromisoformat(d) >= day), len(weekly) - 1)
                cx = xs[cut]
                card["cut"] = f"{cx:.1f}"
                card["steps"] = _path([(MINI_LEFT, y(item["before"])), (cx, y(item["before"]))]) + _path(
                    [(cx, y(item["after"])), (MINI_RIGHT, y(item["after"]))]
                )
                card["text"] = _("%(more)s since %(day)s: on average %(after)s instead of %(before)s") % {
                    "more": w["more"] if item["after"] > item["before"] else w["less"],
                    "day": formats.date_format(day, "SHORT_DATE_FORMAT"),
                    "before": value(item["before"]),
                    "after": value(item["after"]),
                }
            else:
                n = len(values)
                mx = (n - 1) / 2
                slope = sum((i - mx) * (v - sum(values) / n) for i, v in enumerate(values)) / (
                    sum((i - mx) ** 2 for i in range(n)) or 1
                )
                mean = sum(values) / n
                card["steps"] = _path([(xs[0], y(mean - slope * mx)), (xs[-1], y(mean + slope * mx))])
                total = item["slope"] * item["months"]
                if feature.share:
                    change = days_a_week(abs(total), change=True)
                elif item["code"] in CLOCK_TIMES:
                    change = minutes_text(abs(total))
                else:
                    change = amount(abs(total), feature.unit, decimals, code=item["code"].removeprefix("obs:"))
                card["text"] = _("%(more)s over time: by %(total)s in %(months)s months") % {
                    "more": w["more"] if total > 0 else w["less"],
                    "total": change,
                    "months": _number(item["months"], 0),
                }
        else:  # rhythm
            values = [v if v is not None else 0.0 for v in item["values"]]
            y = _scale([*values, 0.0, item["bound"]])
            xs = _xs(len(values))
            zero = y(0.0)
            card["bars"] = [
                {
                    "x": f"{x - 2.5:.1f}",
                    "y": f"{min(y(v), zero):.1f}",
                    "h": f"{abs(zero - y(v)):.1f}",
                    "peak": i + 1 == item["lag"],
                }
                for i, (x, v) in enumerate(zip(xs, values))
            ]
            card["text"] = _("recurring every %(n)s days") % {"n": item["lag"]}
        cards.append(card)
        if len(cards) >= PATTERN_CARDS:
            break
    return cards


# --- The trend analysis (ADR-0025, ADR-0026) ----------------------------------------------------------------


def period_words(window: int) -> str:
    if not window:
        return _("since your records began")
    return ngettext("in the last %(n)s day", "in the last %(n)s days", window) % {"n": window}


def trend_card(item: dict, features: dict) -> dict | None:
    """One trend as a card: a sentence, the period, a small picture (the
    days or weekly means with Sen's line) and a link to explore it."""
    from datetime import date
    from urllib.parse import urlencode

    from django.urls import reverse

    feature = features.get(item["code"])
    series = item.get("series") or []
    if feature is None or len(series) < 2:
        return None
    name, decimals = short_name(feature, item["code"]), feature.decimals

    def value(v, sign=False):
        if item["code"] in CLOCK_TIMES and not sign:  # a time of day, not an amount
            return clock(v)
        if item["code"] in CLOCK_TIMES:  # a shift of a time of day: minutes and hours
            return minutes_text(v, sign=sign)
        return amount(
            v,
            feature.unit,
            decimals + (1 if abs(v) < 10**-decimals * 5 else 0),
            code=item["code"].removeprefix("obs:"),
            sign=sign,
        )

    first, last = date.fromisoformat(series[0][0]), date.fromisoformat(series[-1][0])
    start = date.fromisoformat(item["start"])
    span = max(1, (last - first).days)
    values = [v for _d, v in series]
    line_from = item["from"] + item["slope"] / 30 * (first - start).days
    line_to = item["from"] + item["slope"] / 30 * (last - start).days
    y = _scale([*values, line_from, line_to])

    def x_of(day):
        return MINI_LEFT + (MINI_RIGHT - MINI_LEFT) * ((date.fromisoformat(day) - first).days / span)

    # Plain words (request, 2026-12-08: "has risen by about …, from … to …"; the direction is in the verb, the numbers
    # without a sign; the pace per month only where the period is longer than a month.
    numbers = {
        "period": period_words(item["window"]),
        "slope": value(abs(item["slope"])),
        "total": value(abs(item["change"])),
        "from": value(item["from"]),
        "to": value(item["to"]),
    }
    # Without a verb after the name (request, 2026-12-09: "Schritte ist" reads wrong), in the value's own words:
    # a time of day gets later, a duration longer, an amount more.
    numbers["more"] = words(feature, item["code"])["more" if item["slope"] > 0 else "less"]
    if item["direction"] == "none":
        template = _("no clear direction %(period)s (from %(from)s to %(to)s).")
    elif item["window"] and item["window"] <= 45:
        template = _("%(more)s %(period)s, by about %(total)s (from %(from)s to %(to)s).")
    else:
        template = _("%(more)s %(period)s: by about %(slope)s a month, %(total)s in all (from %(from)s to %(to)s).")
    text = template % numbers
    return {
        "code": item["code"],
        "name": name,
        "window": item["window"],
        "direction": item["direction"],
        "size": item["size"],
        "text": text,
        "path": _path((x_of(d), y(v)) for d, v in series),
        "line": _path([(x_of(series[0][0]), y(line_from)), (x_of(series[-1][0]), y(line_to))]),
        "low": value(item["low"], sign=True),
        "high": value(item["high"], sign=True),
        "explore": reverse("analysis:explore") + "?" + urlencode({"trend": item["code"], "days": item["window"] or 0}),
    }


def trend_cards(result: dict, features: dict, size: float = 0.5) -> dict:
    """The striking trends of a result at the person's threshold ``size``
    (standard deviations, ADR-0027)."""
    cards = [
        c
        for c in (
            trend_card(i, features)
            for i in result.get("striking", [])
            if i["size"] >= size and not outside(features.get(i["code"]))
        )
        if c
    ]
    flat = sorted(short_name(features[c], c) for c in result.get("flat", []) if c in features)
    return {
        "rising": [c for c in cards if c["direction"] == "rising"],
        "falling": [c for c in cards if c["direction"] == "falling"],
        "cards": cards,
        "flat": flat,
    }


# --- The daily state of HRV and sleep regularity (ADR-0026) ---------------------------------------------


def hrv_status(run) -> dict | None:
    """The latest 7-day HRV against the normal range, as a sentence."""
    from datetime import date

    result = run.result if run else None
    if not result:
        return None
    if result.get("reason"):
        return {"run": run, "text": _("Too few nights with an HRV value for a normal range yet."), "state": None}
    latest = result["latest"]
    state = latest["state"]
    words = {
        "below": _("below your normal range"),
        "above": _("above your normal range"),
        "within": _("within your normal range"),
    }[state]
    text = _("%(value)s ms (7-day average, %(day)s): %(words)s of %(low)s–%(high)s ms.") % {
        "value": _number(latest["value"], 0),
        "day": formats.date_format(date.fromisoformat(latest["day"]), "SHORT_DATE_FORMAT"),
        "words": words,
        "low": _number(latest["low"], 0),
        "high": _number(latest["high"], 0),
    }
    return {
        "run": run,
        "text": text,
        "state": state,
        "chart": {"type": "band", "band": result["days"][-120:], "unit": "ms", "decimals": 0},
    }


def sleep_status(run) -> dict | None:
    result = run.result if run else None
    if not result:
        return None
    if result.get("reason"):
        return {"run": run, "text": _("Too few recorded nights in a row yet."), "sri": None}
    months = result.get("months") or []
    text = _("Sleep Regularity Index %(sri)s of 100, from %(pairs)s pairs of days.") % {
        "sri": _number(result["sri"], 0),
        "pairs": result["pairs"],
    }
    return {
        "run": run,
        "text": text,
        "sri": result["sri"],
        "months_raw": months,
        "months": [
            {"month": m["month"], "sri": _number(m["sri"], 0), "width": f"{max(0.0, m['sri']):.0f}"}
            for m in months[-6:]
        ],
    }


def normal_status(run, features: dict) -> dict | None:
    """The daily normal ranges (ADR-0028) as sentences: per value its latest
    7-day average against its range, in the words of health.assess (the
    same on every page, ADR-0071), and a note when several are outside on
    their unfavourable side at once."""
    from datetime import date

    from health import assess
    from health.units import label

    result = run.result if run else None
    if not result or not result.get("values"):
        return None
    fresh, items = set(result.get("fresh", [])), []
    for v in result["values"]:
        feature = features.get(v["code"])
        if feature is None or not assess.rated(v["code"], run.subject_id):
            continue
        latest, unit, decimals = v["latest"], label(feature.unit), feature.decimals
        concept_code = v["code"].removeprefix("obs:")

        decimals = assess.edge_places(latest["value"], latest, feature)  # 38 ms is not "above 34 – 38 ms"

        def shown(x, feature=feature, decimals=decimals, concept_code=concept_code):
            return amount(x, feature.unit, decimals, code=concept_code)

        words = assess._words(latest["state"], concept_code)
        rating = f"{words} ({shown(latest['low'])} – {shown(latest['high'])})"
        limit = assess.guideline(concept_code, latest["value"])
        if limit:
            rating = assess.with_guideline(rating, latest["state"], limit)
        text = _("%(value)s (7-day average, %(day)s): %(rating)s.") % {
            "value": shown(latest["value"]),
            "rating": rating,
            "day": formats.date_format(date.fromisoformat(latest["day"]), "SHORT_DATE_FORMAT"),
        }
        if latest.get("ill"):
            text += " " + _("You noted that you are ill: these days do not count for your usual range.")
        if v.get("cycle"):
            text += " " + _(
                "Your cycle is taken into account: in the second half of a cycle this value usually differs a little."
            )
        items.append(
            {
                "code": v["code"],
                "name": short_name(feature, v["code"]),
                "text": text,
                "state": latest["state"],
                "attention": latest["state"] == v["worse"] and bool(latest.get("lasting")) and v["code"] in fresh,
                "fresh": v["code"] in fresh,
                "days": v["days"],
                "latest": latest,
                "worse": v["worse"],
                "no_norm": assess.no_norm(concept_code),
                "chart": {
                    "type": "band",
                    "band": v["days"][-120:],
                    "unit": unit,
                    "decimals": decimals,
                    "duration": DURATION_UNITS.get(feature.unit) if is_duration(feature.unit, concept_code) else None,
                },
            }
        )
    together = None
    from .recipes import TOGETHER

    names = [i["name"] for i in items if i["code"] in result.get("together", [])]
    if len(names) >= TOGETHER:
        together = _(
            "%(names)s are outside your usual range at the same time, on the side that usually goes with "
            "strain or too little recovery. That often follows hard training, short nights, stress or "
            "alcohol. Perhaps your body would welcome a little more rest now. %(brand)s cannot tell the "
            "reason; if you feel unwell, talk to your doctor."
        ) % {"names": ", ".join(names)}
    return {"run": run, "items": items, "together": together}


def daily_status(today: dict, features: dict) -> dict:
    """What the daily analyses of recovery and sleep say today."""
    return {
        "normal": normal_status(today.get("normal_ranges", (None, False))[0], features),
        "sleep": sleep_status(today.get("sleep_regularity", (None, False))[0]),
    }


# --- Patterns in time (ADR-0095) -------------------------------------------------------------------------


AMOUNT_UNITS = frozenset({"/d", "km", "m", "kcal", "g", "1"})  # counted or added up: more and less


def words(feature, code: str) -> dict:
    """Plain words for "more" and "most" of a value (request, 2026-12-09: "Nicht am höchsten, sondern am spätesten"):
    a time of day is later, a duration longer, an amount more, anything else higher."""
    from health.series import ADDITIVE

    from .features import EARLIER, LATER, LONGER, OFTENER

    up = getattr(feature, "up", None)  # with a context: "latest" elsewhere means the newest value
    if code in CLOCK_TIMES or up == LATER or (feature is not None and feature.down == EARLIER):
        return {
            "more": pgettext("comparison", "later"),
            "less": pgettext("comparison", "earlier"),
            "most": pgettext("comparison", "latest"),
            "least": pgettext("comparison", "earliest"),
        }
    if up == OFTENER or getattr(feature, "share", False):
        return {
            "more": pgettext("comparison", "more often"),
            "less": pgettext("comparison", "less often"),
            "most": pgettext("comparison", "most often"),
            "least": pgettext("comparison", "least often"),
        }
    if code in PLURAL and up != LONGER:  # counted: steps, drinks, tasks
        return {
            "more": pgettext("comparison", "more"),
            "less": pgettext("comparison", "less"),
            "most": pgettext("comparison", "most"),
            "least": pgettext("comparison", "least"),
        }
    if up == LONGER:
        return {
            "more": pgettext("comparison", "longer"),
            "less": pgettext("comparison", "shorter"),
            "most": pgettext("comparison", "longest"),
            "least": pgettext("comparison", "shortest"),
        }
    if code.removeprefix("obs:") in ADDITIVE or getattr(feature, "unit", None) in AMOUNT_UNITS:
        return {
            "more": pgettext("comparison", "more"),
            "less": pgettext("comparison", "less"),
            "most": pgettext("comparison", "most"),
            "least": pgettext("comparison", "least"),
        }
    return {
        "more": pgettext("comparison", "higher"),
        "less": pgettext("comparison", "lower"),
        "most": pgettext("comparison", "highest"),
        "least": pgettext("comparison", "lowest"),
    }


def timing_cards(items: list, features: dict, limit: int = 9, twins=()) -> list:
    """Weekday, season and cycle as plain sentences, one per value and kind; values that move in step and show
    the same rhythm (steps and distance, request, 2026-12-09 in one sentence. Written without a verb after the name
    ("Steps: most on Tuesday"), so that it reads right for every name, one or many."""
    from django.utils.dates import WEEKDAYS

    rep = {code: group[0] for group in twins for code in group}
    merged: dict = {}
    for item in items:
        feature = features.get(item["code"])
        if feature is None or outside(feature):  # the weather: no rhythm of its own (request, 2026-12-08
            continue
        if item["kind"] in ("weekday", "shift"):
            shape = (item["high"], item["low"])
        elif item["kind"] == "season":
            shape = item["winter"] > item["summer"]
        else:
            shape = item.get("before", 0) > item.get("early", 0)
        key = (item["kind"], rep.get(item["code"], item["code"]), shape)
        merged.setdefault(key, []).append(item)

    cards = []
    for (kind, _rep, _shape), group in merged.items():
        item = group[0]
        feature = features.get(item["code"])
        w = words(feature, item["code"])
        if (
            len(group) > 1
            and len({tuple(sorted(words(features.get(g["code"]), g["code"]).items())) for g in group}) > 1
        ):
            w = words(None, "")
        name = _joined([short_name(features.get(g["code"]), g["code"]) for g in group])

        def value(key, pick=None, group=group):
            found = []
            for g in group:
                f = features.get(g["code"])
                v = g[key] if pick is None else g[key][pick(g)]
                found.append(
                    clock(v)
                    if g["code"] in CLOCK_TIMES
                    else amount(v, f.unit, f.decimals, code=g["code"].removeprefix("obs:"))
                )
            return " · ".join(found)

        if kind == "weekday":
            text = _("%(name)s: %(most)s on %(high_day)s (%(high)s), %(least)s on %(low_day)s (%(low)s).") % {
                "name": name,
                "most": w["most"],
                "least": w["least"],
                "high_day": WEEKDAYS[item["high"]],
                "high": value("means", lambda g: g["high"]),
                "low_day": WEEKDAYS[item["low"]],
                "low": value("means", lambda g: g["low"]),
            }
            note = _("over all your weeks")
        elif kind == "season":
            text = _("%(name)s: %(more)s in winter than in summer (%(w)s instead of %(s)s).") % {
                "name": name,
                "more": w["more"] if item["winter"] > item["summer"] else w["less"],
                "w": value("winter"),
                "s": value("summer"),
            }
            note = ngettext("the same in %(n)s year", "the same in each of %(n)s years", item["years"]) % {
                "n": item["years"]
            }
        elif kind == "shift":  # Zielgruppen Z9
            from .timing import after_shift as label_of

            text = _("%(name)s: %(most)s %(high_day)s (%(high)s), %(least)s %(low_day)s (%(low)s).") % {
                "name": name,
                "most": w["most"],
                "least": w["least"],
                "high_day": label_of(item["high"]),
                "high": value("means", lambda g: g["high"]),
                "low_day": label_of(item["low"]),
                "low": value("means", lambda g: g["low"]),
            }
            note = _("over the days with a shift entered")
        else:
            text = _(
                "%(name)s: %(more)s in the five days before your period than early in the cycle (%(b)s instead "
                "of %(e)s)."
            ) % {
                "name": name,
                "more": w["more"] if item["before"] > item["early"] else w["less"],
                "b": value("before"),
                "e": value("early"),
            }
            note = _("in %(agree)s of %(n)s cycles") % {"agree": item["agree"], "n": item["cycles"]}
        cards.append({"code": item["code"], "kind": kind, "text": text, "note": note})
        if len(cards) >= limit:
            break
    return cards


# --- Before and after, the seasons (ADR-0165) ---------------------------------------------------------------------


def _shown(feature, code: str, value: float, sign: bool = False) -> str:
    return amount(
        value,
        feature.unit if feature else "",
        feature.decimals if feature else 1,
        code=code.removeprefix("obs:"),
        sign=sign,
    )


def event_cards(result: dict, features: dict, subject_id) -> list[dict]:
    """Each known event with the values that changed unusually after it, measured against the person's own past."""
    from datetime import date

    from . import events

    cards = []
    for event in result.get("events", []):
        rows = []
        for row in event.get("values", []):
            feature = features.get(row["code"])
            share = max(1, round(100 * row["share"]))
            rows.append(
                {
                    "name": short_name(feature, row["code"]),
                    "before": _shown(feature, row["code"], row["before_mean"]),
                    "after": _shown(feature, row["code"], row["after_mean"]),
                    "change": _shown(feature, row["code"], row["change"], sign=True),
                    "share": share,
                    "unusual": bool(row.get("unusual")),
                }
            )
        cards.append(
            {
                "title": events.label(subject_id, event),
                "day": date.fromisoformat(event["day"]),
                "unusual": [r for r in rows if r["unusual"]],
                "usual": [r["name"] for r in rows if not r["unusual"]],
                "empty": not rows,
            }
        )
    return cards


SEASON_WORDS = {
    # key: (what one step of X is, its size in X's unit)
    "sunrise_wake": (gettext_lazy("an hour later sunrise"), 1.0),
    "daylight_sleep": (gettext_lazy("an hour more daylight"), 1.0),
    "daylight_pulse": (gettext_lazy("an hour more daylight"), 1.0),
    "temperature_systolic": (gettext_lazy("10 °C warmer"), 10.0),
    "temperature_diastolic": (gettext_lazy("10 °C warmer"), 10.0),
}


def season_cards(result: dict, features: dict) -> list[dict]:
    """The questions about the seasons in words: clear (in every year the same), not clear, or why not asked."""
    cards = []
    for pair in result.get("pairs", []):
        x, y = features.get(pair["x"]), features.get(pair["y"])
        step_words, step = SEASON_WORDS.get(pair["key"], ("", 1.0))
        card = {
            "x": short_name(x, pair["x"]),
            "y": short_name(y, pair["y"]),
            "key": pair["key"],
            "reason": pair.get("reason"),
        }
        if pair["key"] == "sunrise_wake":
            card["y"] = _("Waking up on free days")
        if "slope" in pair:
            change = pair["slope"] * step
            if pair["key"] == "sunrise_wake":  # minutes of waking up per hour of sunrise
                card["change"] = minutes_text(change, 0, True)
            else:
                card["change"] = _shown(y, pair["y"], change, sign=True)
            card.update(step=str(step_words), clear=bool(pair.get("clear")), years=len(pair.get("years") or []))
        cards.append(card)
    return cards

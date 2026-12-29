"""
Layer 4 (ADR-0015, ADR-0016): which episodes belong together.

A *method* takes the episodes of one kind (sleep: the watch's night and the
CPAP's mask-on intervals; training: Hevy and the watch) and returns groups.
Methods are pure functions with a name, a description, where the idea comes
from and a version; the person chooses one per kind and sets its parameters
(``LinkingChoice``). Their own decisions ("not part of this group",
"these belong together") always win: they name raw records, so they survive
recomputation and a change of method.

Groups are computed when shown, never stored: there is nothing that could go
stale, and a new method or version takes effect at once. Nothing in the model
is changed or merged; the pages combine the episodes of a group.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from django.utils.translation import gettext_lazy as _

TRAINING = "kindly:episode.training"
SLEEP = "kindly:episode.sleep"
CPAP = "kindly:episode.cpap"

REJECTED = "rejected"
JOINED = "joined"


@dataclass(frozen=True)
class Param:
    name: str
    label: object
    minimum: int
    maximum: int
    unit: object = ""


@dataclass(frozen=True)
class Method:
    key: str
    version: int
    name: object
    description: object
    reference: str  # where the idea comes from (URL), or ""
    func: object
    params: tuple[Param, ...] = ()


@dataclass(frozen=True)
class Kind:
    key: str  # also the sharing area whose shares may read the person's choice (ADR-0016)
    label: object
    episode_kinds: tuple[str, ...]
    methods: tuple[str, ...]  # offered, the first is the default
    defaults: dict  # parameter defaults for this kind
    main_and_naps: bool = False


@dataclass
class Group:
    episodes: list
    main: bool | None = None  # sleep: main sleep of its day or at the same time (True), or a nap (False)

    @property
    def start(self) -> datetime | None:
        starts = [e.start for e in self.episodes if e.start]
        return min(starts) if starts else None

    @property
    def end(self) -> datetime | None:
        ends = [e.end for e in self.episodes if e.end]
        return max(ends) if ends else None

    @property
    def day(self) -> date:
        return max(e.day for e in self.episodes)

    @property
    def records(self) -> list[int]:
        return sorted({e.raw_record_id for e in self.episodes})  # a CPAP day can give several intervals

    @property
    def span(self) -> timedelta:
        return (self.end - self.start) if self.start and self.end else timedelta(0)


# --- Methods ------------------------------------------------------------------------------------


def _timed(episodes):
    with_time = sorted((e for e in episodes if e.start and e.end), key=lambda e: (e.start, e.raw_record_id))
    without = [e for e in episodes if not (e.start and e.end)]
    return with_time, without


def _none(episodes, params):
    return [[e] for e in episodes]


def _wake_day(episodes, params):
    by_day: dict = {}
    for e in episodes:
        by_day.setdefault(e.day, []).append(e)
    return list(by_day.values())


def _overlap(episodes, params):
    """Union of pairs from different sources that overlap by at least
    min_overlap % of the shorter one."""
    share = params["min_overlap"] / 100
    timed, without = _timed(episodes)
    parent = list(range(len(timed)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(timed):
        for j in range(i + 1, len(timed)):
            b = timed[j]
            if b.start >= a.end:
                break  # sorted by start: nothing later overlaps a
            shorter = min(a.end - a.start, b.end - b.start)
            shared = min(a.end, b.end) - max(a.start, b.start)
            if a.source != b.source and shorter > timedelta(0) and shared >= shorter * share:
                parent[find(i)] = find(j)
    groups: dict = {}
    for i, e in enumerate(timed):
        groups.setdefault(find(i), []).append(e)
    return list(groups.values()) + [[e] for e in without]


def _window(episodes, params):
    """Merge intervals (of any source) that overlap or are at most gap
    minutes apart, like the sleep window of GGIR."""
    gap = timedelta(minutes=params["gap"])
    timed, without = _timed(episodes)
    groups, end = [], None
    for e in timed:
        if groups and e.start <= end + gap:
            groups[-1].append(e)
            end = max(end, e.end)
        else:
            groups.append([e])
            end = e.end
    return groups + [[e] for e in without]


MIN_OVERLAP = Param("min_overlap", _("Minimum overlap"), 1, 100, "%")
GAP = Param("gap", _("Largest gap"), 0, 240, _("minutes"))

METHODS = {
    m.key: m
    for m in (
        Method(
            "window",
            1,
            _("Time window"),
            _(
                "Recordings of all sources belong together if they overlap or the gap between them is at most the "
                "largest gap; short breaks (taking off the mask at night) do not split the night."
            ),
            "https://www.nature.com/articles/s41598-018-31266-z",
            _window,
            (GAP,),
        ),
        Method(
            "overlap",
            1,
            _("Overlap"),
            _(
                "Two recordings from different sources belong together if they overlap by at least the minimum overlap "
                "of the shorter one."
            ),
            "",
            _overlap,
            (MIN_OVERLAP,),
        ),
        Method(
            "wake_day",
            1,
            _("Day of waking up"),
            _(
                "Everything that belongs to the same day of waking up is one night. Simple, but a nap ends up in the "
                "night."
            ),
            "",
            _wake_day,
        ),
        Method("none", 1, _("None"), _("Every recording stands on its own."), "", _none),
    )
}

KINDS = {
    k.key: k
    for k in (
        Kind(
            "sleep",
            _("Sleep"),
            (SLEEP, CPAP),
            ("window", "overlap", "wake_day", "none"),
            {"gap": 60, "min_overlap": 50},
            main_and_naps=True,
        ),
        Kind("training", _("Training"), (TRAINING,), ("overlap", "window", "none"), {"gap": 0, "min_overlap": 50}),
    )
}


# --- Choosing and resolving ---------------------------------------------------------------------------


def chosen(kind: Kind, choice=None) -> tuple[Method, dict]:
    """The person's method and parameters, or the default; parameters are
    clamped to the method's limits, so a stored value can never break it."""
    method = METHODS[kind.methods[0]]
    stored = {}
    if choice is not None and choice.method in kind.methods:
        method, stored = METHODS[choice.method], choice.params or {}
    params = {}
    for p in method.params:
        try:
            value = int(stored.get(p.name, kind.defaults[p.name]))
        except (TypeError, ValueError):
            value = kind.defaults[p.name]
        params[p.name] = max(p.minimum, min(p.maximum, value))
    return method, params


def resolve(kind: Kind, episodes, choice=None, decisions=()) -> list[Group]:
    """Groups, newest first. ``decisions``: (first record, second record,
    "joined" | "rejected"). Method, then joins, then separations."""
    method, params = chosen(kind, choice)
    groups = [list(g) for g in method.func(list(episodes), params) if g]

    # Joins: union the groups that hold a joined pair.
    where = {e.raw_record_id: i for i, g in enumerate(groups) for e in g}
    parent = list(range(len(groups)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    rejected = set()
    for first, second, decision in decisions:
        if decision == JOINED and first in where and second in where:
            parent[find(where[first])] = find(where[second])
        elif decision == REJECTED:
            rejected.add((first, second))
    merged: dict = {}
    for i, g in enumerate(groups):
        merged.setdefault(find(i), []).extend(g)

    # Separations: no rejected pair stays in one group.
    result = []
    for members in merged.values():
        parts: list[list] = []
        for e in sorted(members, key=lambda e: (e.start.timestamp() if e.start else 0, e.day, e.raw_record_id)):
            for part in parts:
                if not any(tuple(sorted((e.raw_record_id, o.raw_record_id))) in rejected for o in part):
                    part.append(e)
                    break
            else:
                parts.append([e])
        result += [Group(p) for p in parts]

    if kind.main_and_naps:
        longest: dict = {}
        for g in result:
            if g.day not in longest or g.span > longest[g.day].span:
                longest[g.day] = g
        for g in result:
            main = longest[g.day]
            # A group kept apart from the main sleep by the person but at the same time is the
            # same night, not a nap.
            g.main = g is main or bool(
                g.start and g.end and main.start and main.end and g.start < main.end and main.start < g.end
            )
    return sorted(result, key=lambda g: (g.day, g.start.timestamp() if g.start else 0), reverse=True)

"""
Contributions (ADR-0098): how a higher app adds to a lower one without the
lower one importing it. The lower app owns a list or a provider here; the
higher app adds to it in ``AppConfig.ready()``. Each one says who fills it
and who reads it.

``Provider``: one function a higher app supplies (e.g. health translates
what sources imported). ``Contributions``: a list several apps add to
(e.g. every app exports and deletes its own data), kept in the order of
``INSTALLED_APPS`` unless an item says otherwise.
"""

from __future__ import annotations


class Provider:
    """One function supplied by a higher app."""

    def __init__(self, purpose: str, default=None):
        self.purpose = purpose
        self._default = default
        self._func = None

    def provide(self, func):
        self._func = func
        return func

    def __call__(self, *args, **kwargs):
        func = self._func or self._default
        if func is None:
            raise LookupError(f"nothing provides: {self.purpose}")
        return func(*args, **kwargs)


class Contributions:
    """A list higher apps add to; ``key`` makes adding twice harmless."""

    def __init__(self, purpose: str):
        self.purpose = purpose
        self._items: dict = {}
        self._order: dict = {}

    def add(self, key: str, item, order: int = 0) -> None:
        """``order`` places the item; equal ones stay in the order they came."""
        self._items[key] = item
        self._order[key] = order

    def get(self, key: str, default=None):
        return self._items.get(key, default)

    def keys(self):
        return sorted(self._items, key=lambda k: self._order[k])

    def items(self):
        return [(k, self._items[k]) for k in self.keys()]

    def __iter__(self):
        return iter([self._items[k] for k in self.keys()])

    def __len__(self) -> int:
        return len(self._items)


# --- Data: sources and the common model -----------------------------------------------

# health -> sources.sync: translate what an import brought; returns (mapped, warnings).
translate_import = Provider(
    "translate imported records into the common model", default=lambda conn, account=None: (0, 0)
)
# health -> sources: whether kindly evaluates a data type of a source (has a mapper).
is_mapped = Provider("whether a data type is evaluated", default=lambda source, data_type: False)
# health -> sources.views: the newest value of each quantity a source delivered.
latest_values = Provider("the newest values of a source", default=lambda source, limit=12: [])
# nutrition -> health.views (meals page): (subject_id, day, meals) -> (nutrients or None,
# rows of nutrient groups), the estimate of what the day's meals contained (ADR-0056).
meal_nutrients = Provider("the nutrients of a day's meals", default=lambda subject_id, day, meals: (None, []))
# analysis -> health.views: {code: latest 7-day average with its range} from the
# daily normal ranges (ADR-0071), for rating the values.
normal_ranges = Provider("the person's normal ranges", default=lambda subject_id: {})


# --- The person's AI (assistant) ----------------------------------------------------------

# assistant -> nutrition: (subject_id) -> a short model call (system, text) -> answer
# with the person's own key (ADR-0083), or None when they have none.
ai_completion = Provider("a short model call with the person's key", default=lambda subject_id: None)


# illness, women, shifts, energy -> core.circumstances: (subject_id, today) -> the keys of the circumstances that
# hold now (ADR-0179); read by every general suggestion (analysis.advice, health.readiness, health.trainings).
circumstances = Contributions("the person's circumstances now")


# modules -> assistant.abilities: the map of kindly in words, the same for everybody (ADR-0181):
# {"places": [lines of the navigation and the settings], "topics": [(key, name, description, modules)]}.
kindly_map = Provider("the map of kindly: places and topics", default=lambda: {"places": [], "topics": []})


# --- People (sharing) ----------------------------------------------------------------------

# sharing -> planner, careplan: {subject id: the name the person knows them by}.
people_names = Provider("names of the people behind pseudonyms", default=lambda subject_ids: {})
# sharing -> mind (the diary): {"note_targets": [(share, name)], "my_notes": [...]},
# whom the person can leave a note for the next session and what they wrote (ADR-0051).
session_notes = Provider("notes for the next session", default=lambda user: {"note_targets": [], "my_notes": []})


# --- The person's account ---------------------------------------------------------------

# Every app -> accounts.data: the sections of the personal data export, each a
# function (person) -> JSON-ready value or an iterable of rows, in the person's
# Row-Level Security context. They run in the worker (ADR-0113): ``person`` has
# only ``subject_id``, and only the data database can be reached. A long
# section returns a generator (``.iterator(chunk_size=…)``), so it is written
# row by row. ``order`` keeps the sections in a fixed order. Deletion needs no
# list: deleting the pseudonym deletes all data in the database (ADR-0008).
export = Contributions("sections of the personal data export")
# Apps with tables in the accounts database -> accounts.data: their sections,
# (user) -> JSON-ready value, built in the web process when the export is asked for.
export_account = Contributions("sections of the export from the accounts database")
# Apps with free text inside JSON -> core.sealed.seal_subject (worker job "core.seal",
# ADR-0116): a function (subject_id) -> bool that encrypts what is still plain text.
sealers = Contributions("steps that encrypt old plain text of one person")


# --- The start page and the folder (home) -------------------------------------------------

# reminders, goals -> home: functions (subject_id, day) -> [{"title", "time", "url"}],
# what is due today (the "Today" widget, ADR-0047).
today_lines = Contributions("what is due today")
# meds, visit -> home.folder: functions (subject_id) -> tile dict or None, the
# tiles of the health folder (ADR-0047), in ``order``.
folder_tiles = Contributions("tiles of the health folder")


# --- My entries (health.journal) ----------------------------------------------------------

# mind ("exercise"), questionnaires ("questionnaire") -> health.journal: the line
# of text for an own entry of that kind, (record) -> str.
journal_texts = Contributions("the text of an own entry in the journal")
# meds -> health.journal: further rows of a kind, (subject_id, start, end) -> [row];
# each row: {"day", "time", "at", "text", "url"}.
journal_rows = Contributions("further rows of the journal")


# --- Housekeeping (accounts' housekeeping command) -----------------------------------------------------------
# Called every few minutes by the housekeeping service, next to the reminders; e.g. sharing's daily message mail
# (ADR-0149). Each a function (now) -> int, the number of mails sent.
every_few_minutes = Contributions("work the housekeeping service does every few minutes")


# --- The administration (accounts.attention, ADR-0152) ------------------------------------------------------------

# modules, notices -> accounts.attention: what needs an administration account's attention, for the overview and the
# counts in the menu. Each item: a function (user) -> list of accounts.attention.Item.
admin_attention = Contributions("what needs the attention of the administration")
# modules.nav -> feedback.administration: the name of a page of the person's side for a path ("Meine Daten › Schlaf"),
# shown with a report instead of the bare path (ADR-0152, AP7.1); "" when it is no known page.
page_title = Provider("the name of a page of the person's side", default=lambda path: "")

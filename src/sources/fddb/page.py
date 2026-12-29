"""
Reading fddb's diary page (ADR-0038). fddb has no interface for programs,
so the module reads the same page a browser shows, in English (the labels
below are fddb's English ones). Only the standard library is used.

The page (myday20, as of 2026-12) has one table ``myday-table-std``:
a header row (Product | Calorific value | Fat | Carbohydrates | Protein),
for accounts that group by meals a row per meal ("Lunch: 2 products",
class ``myday-mealtotal``), a row per entry (time hidden in
``span.mydayshowtime``, the amount and name as the first cell's text) and
a last row with the day's totals. Below it, tables ``fddb-myday-nutrients``
list further values by label ("Thereof sugar", "Dietary fibre", ...).
An empty day has no diary table; the page then still has ``md-chart``.

Anything unexpected raises ``PageChanged``: a changed page must never give
wrong numbers. Learned from the behaviour of ha-fddb (MIT); no code taken.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urlsplit


class PageChanged(Exception):
    """The page does not look as expected (fddb changed it)."""


class LoggedOut(Exception):
    """The page belongs to a session that is not signed in."""


# --- A small tree of the page --------------------------------------------------------------------

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)  # Node or str
    parent: Node | None = None

    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def text(self) -> str:
        parts = []
        for child in self.children:
            parts.append(child if isinstance(child, str) else child.text())
        return " ".join(" ".join(parts).replace("\xa0", " ").split())

    def walk(self):
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.walk()

    def find_all(self, tag: str, cls: str | None = None) -> list[Node]:
        return [n for n in self.walk() if n.tag == tag and (cls is None or cls in n.classes())]

    def find(self, tag: str, cls: str | None = None) -> Node | None:
        return next(iter(self.find_all(tag, cls)), None)

    def cells(self, tag: str = "td") -> list[Node]:
        """Direct cells of a row."""
        return [c for c in self.children if isinstance(c, Node) and c.tag == tag]


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs}, parent=self.current)
        self.current.children.append(node)
        if tag not in VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Node(tag, {k: v or "" for k, v in attrs}, parent=self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node is not None and node.tag != tag:  # tolerate unclosed tags
            node = node.parent
        if node is not None and node.parent is not None:
            self.current = node.parent

    def handle_data(self, data):
        if data.strip():
            self.current.children.append(data)


def tree(html: str) -> Node:
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root


# --- Values ---------------------------------------------------------------------------------------

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?|\.\d+")
_KCAL = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*kcal", re.IGNORECASE)
_KJ = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*kj", re.IGNORECASE)
_WITH_UNIT = re.compile(r"(\d[\d,]*(?:\.\d+)?|\.\d+)\s*(μg|µg|ug|mcg|mg|g|kg)\b", re.IGNORECASE)
GRAMS = {"ug": 1e-6, "mcg": 1e-6, "μg": 1e-6, "µg": 1e-6, "mg": 1e-3, "g": 1.0, "kg": 1000.0}
KJ_PER_KCAL = 4.184


def _float(text: str) -> float:
    return float(text.replace(",", ""))  # the English page: "1,234.5"


def number(text: str) -> float:
    match = _NUMBER.search(text or "")
    if match is None:
        raise PageChanged("a number was expected")
    return _float(match.group(0))


def kcal(text: str) -> float:
    """ "2749 kJ (657 kcal)" -> 657; only kJ: converted."""
    if (match := _KCAL.search(text)) is not None:
        return _float(match.group(1))
    if (match := _KJ.search(text)) is not None:
        return round(_float(match.group(1)) / KJ_PER_KCAL, 1)
    return number(text)


def grams(text: str) -> float | None:
    """ "2.5 g", "350 mg" -> grams; None without a known mass unit."""
    match = _WITH_UNIT.search(text or "")
    if match is None:
        return None
    return round(_float(match.group(1)) * GRAMS[match.group(2).lower()], 6)


# --- The diary page -------------------------------------------------------------------------------

HEADERS = {  # column -> labels (English page, German just in case)
    "kcal": ("calorific value", "brennwert", "calories", "kalorien"),
    "fat": ("fat", "fett"),
    "carbs": ("carbohydrates", "kohlenhydrate"),
    "protein": ("protein", "eiweiß", "eiweiss"),
}
# Further values of the day, by their label in the nutrient tables.
LABELS = {
    "sugar": ("thereof sugar", "davon zucker"),
    "fibre": ("dietary fibre", "dietary fiber", "ballaststoffe"),
    "alcohol": ("alcohol", "alkohol"),
    "salt": ("salt", "salz"),
}
_GROUP = re.compile(r"^(.*?)\s*:\s*\d+\s+(products?|produkte?)$", re.IGNORECASE)
_TIME = re.compile(r"^(\d{1,2}):(\d{2})")
_AMOUNT = re.compile(r"^(\d[\d.,/]*\s+\S+)\s+(.+)$")


def signed_out_mark(root: Node) -> str:
    """What says the page is signed out, "" when nothing does: for the error's detail, never the page's text."""
    links = root.find_all("a")
    if any("action=logout" in a.attrs.get("href", "") for a in links):
        return ""
    if any(a.text().lower() in ("logout", "abmelden", "sign out", "log out") for a in links):
        return ""
    if any("action=login" in f.attrs.get("action", "") for f in root.find_all("form")):
        return "login-form"
    login = next((a for a in links if a.text().lower() in ("login", "anmelden", "sign in", "log in")), None)
    if login is not None:
        # where the link leads, without its query: tells fddb's own sign-in from a shop's or an app's (2026-12-15)
        href = urlsplit(login.attrs.get("href", ""))
        return f"login-link {href.path[:30] if href.netloc in ('', 'fddb.info') else href.netloc[:30]}".strip()
    if any(i.attrs.get("name") in ("loginemailorusername", "loginpassword") for i in root.find_all("input")):
        return "login-field"
    return ""


def _columns(table: Node) -> dict[str, int]:
    header = next((r for r in table.find_all("tr") if r.cells("th")), None)
    if header is None:
        raise PageChanged("the diary table has no header")
    labels = [h.text().lower() for h in header.cells("th")]
    found = {}
    for key, names in HEADERS.items():
        index = next((i for i, label in enumerate(labels) if label in names), None)
        if index is None:
            raise PageChanged(f"column {key} not found")
        found[key] = index
    found["width"] = len(labels)
    return found


def _values(cells: list[Node], columns: dict) -> dict:
    def cell(key):
        node = cells[columns[key]]
        small = node.find("span", "md-kcal") if key == "kcal" else None
        return (small or node).text()

    return {
        "kcal": kcal(cell("kcal")),
        "fat": number(cell("fat")),
        "carbs": number(cell("carbs")),
        "protein": number(cell("protein")),
    }


def _entry(cells: list[Node], columns: dict, meal: str) -> dict:
    first = cells[0]
    shown_time = first.find("span", "mydayshowtime")
    link = first.find("a")
    if link is not None:
        text = link.text()
    else:  # own foods have no link
        text = " ".join(c if isinstance(c, str) else c.text() for c in first.children if c is not shown_time).strip()
    if not text:
        raise PageChanged("an entry without a name")
    match = _AMOUNT.match(text)
    amount, name = (match.group(1), match.group(2)) if match else ("", text)
    when = _TIME.match(shown_time.text()) if shown_time is not None else None
    return {
        "name": name.strip()[:200],
        "amount": amount[:40],
        "meal": meal,
        "time": f"{int(when.group(1)):02d}:{when.group(2)}" if when else "",
        **_values(cells, columns),
    }


def _labelled(root: Node) -> dict:
    found = {}
    for table in root.find_all("table", "fddb-myday-nutrients"):
        for row in table.find_all("tr"):
            cells = row.cells()
            if len(cells) < 2:
                continue
            label = cells[0].text().lower()
            for key, names in LABELS.items():
                if key not in found and label in names:
                    value = grams(cells[1].text())
                    if value is not None:
                        found[key] = value
    return found


def _has_entries(table: Node) -> bool:
    return any(r.find("a") is not None for r in table.find_all("tr") if r.cells())


def diary(html: str) -> dict:
    """The day as kindly stores it: {"entries": [...], "totals": {...}}.
    An empty diary gives no entries and zero totals."""
    root = tree(html)
    table = root.find("table", "myday-table-std")
    # The diary's own entries are shown only to the signed-in owner: then a stray "Login" link elsewhere on the
    # page (a shop, an app) does not make it signed out (a signed-in page still failed with "login-link").
    # Without entries the page must not look signed out, so an empty day is never read from a signed-out page.
    mark = "" if table is not None and _has_entries(table) else signed_out_mark(root)
    if mark:
        frame = "diary" if table is not None else "frame" if root.find("table", "md-chart") is not None else "no frame"
        raise LoggedOut(f"{mark}; {frame}")
    if table is None:
        # An empty day has no diary table, but the page around it (the
        # chart table) is there; without both the page is not recognised,
        # and a missing table must not pass for an empty day.
        if root.find("table", "md-chart") is None:
            raise PageChanged("the diary page was not recognised")
        return {"entries": [], "totals": {}}
    rows = [r for r in table.find_all("tr") if r.cells()]
    if not rows:
        return {"entries": [], "totals": {}}
    columns = _columns(table)
    *body, footer = rows
    footer_cells = footer.cells()
    if len(footer_cells) != columns["width"]:
        raise PageChanged("unexpected totals row")
    entries, meal = [], ""
    for row in body:
        cells = row.cells()
        if len(cells) != columns["width"]:
            raise PageChanged("unexpected row")
        group = _GROUP.match(cells[0].text())
        if "myday-mealtotal" in row.classes() or (group and cells[0].find("a") is None):
            meal = (group.group(1) if group else cells[0].text()).strip()[:40]
            continue
        entries.append(_entry(cells, columns, meal))
    totals = _values(footer_cells, columns)
    totals.update(_labelled(root))
    # the totals row must agree with the entries: otherwise columns moved
    if entries and abs(sum(e["kcal"] for e in entries) - totals["kcal"]) > max(2.0, 0.02 * totals["kcal"]):
        raise PageChanged("the entries do not add up to the total")
    return {"entries": entries, "totals": totals}

"""
Looking up the active ingredient of a product on the web (ADR-0065).

Runs in the worker, the only process that may reach the internet. Only the
product name and strength as the person confirmed them are sent, never the
photo or anything about the person; nothing of it is logged. The search
engine is Kagi (Search API v1); ``search`` is the only place that knows it,
so another engine is a small change.

Finding the ingredient: pharmacy and reference pages state it in a fixed
way ("Wirkstoff: Ibuprofen", "Wirkstoffe: …", "enthält …"). kindly looks for
these patterns in the results (snippets and, with "extract", the cleaned
text of the first pages) and takes what most results agree on. It suggests;
the person decides.
"""

from __future__ import annotations

import html
import logging
import re
from collections import Counter

logger = logging.getLogger("kindly.meds")

KAGI_URL = "https://kagi.com/api/v1/search"
TIMEOUT = 15
EXTRACT = 3  # pages whose text is read, not only their snippet
SOURCES = 3

# "Wirkstoff: Ibuprofen 400 mg", "Wirkstoffe: Colecalciferol (Vitamin D3)", "Active ingredient: …"
ACTIVE = re.compile(
    r"(?:Wirkstoff(?:e|\(e\))?|Arzneilich wirksame[rn]? Bestandteile?|Active ingredients?)\s*[:\-–]\s*"
    r"([A-Za-zÄÖÜäöüß][\wÄÖÜäöüß\-/ ,()]{2,80})",
    re.IGNORECASE,
)
CONTAINS = re.compile(r"\benthält\s+(?:den\s+Wirkstoff\s+)?([A-ZÄÖÜ][\wÄÖÜäöüß\-]{3,40})")
STRENGTH = re.compile(r"\b(\d+(?:[.,]\d+)?)\s?(mg|µg|mcg|g|IE|I\.E\.|ml)\b", re.IGNORECASE)
STOP = re.compile(
    r"\s+(?:\d|und\b|Hilfsstoff|Darreichung|Packung|Hersteller|PZN|Anwendung|Filmtablette|Tablette)", re.I
)


class Unavailable(Exception):
    """No key configured: the person is told it is not set up."""


TRANSPORT = None  # tests put an httpx.MockTransport here


def search(query: str) -> list[dict]:
    """[{title, url, text}] from Kagi."""
    from sources import keys

    key = keys.secret("kagi_api_key")  # the administration's, else the secrets file (ADR-0175)
    if not key:
        raise Unavailable
    body = {
        "query": query,
        "workflow": "search",
        "limit": 8,
        "filters": {"region": "de", "safe_search": True},
        "extract": {"count": EXTRACT, "timeout": 3},
    }
    from core import net

    with net.client(timeout=TIMEOUT, transport=TRANSPORT) as client:  # public addresses only (SEC-SSRF-01)
        response = client.post(KAGI_URL, json=body, headers={"Authorization": f"Bearer {key}"})
    response.raise_for_status()
    results = (response.json().get("data") or {}).get("search") or []
    return [
        {
            "title": html.unescape(r.get("title") or ""),
            "url": r.get("url") or "",
            "text": html.unescape(r.get("snippet") or ""),
        }
        for r in results
        if r.get("url")
    ]


def _clean(found: str) -> str:
    found = STOP.split(found.strip())[0].strip(" ,;:-–")
    if found.count("(") > found.count(")"):
        found = found.rsplit("(", 1)[0] if found.endswith("(") else found + ")"
    return found.strip(" ,;:-–")


def suggest(results: list[dict]) -> dict:
    """The active ingredient and strength most results agree on, and the
    pages it was found on."""
    actives, strengths, where = Counter(), Counter(), {}
    for r in results:
        text = f"{r['title']} {r['text']}"
        names = [_clean(m) for m in ACTIVE.findall(text)] or [_clean(m) for m in CONTAINS.findall(text)]
        for name in {n for n in names if len(n) >= 3}:
            key = name.lower()
            actives[key] += 1
            where.setdefault(key, (name, []))[1].append(r)
        for number, unit in set(STRENGTH.findall(r["title"])):
            strengths[f"{number.replace('.', ',')} {unit.replace('mcg', 'µg')}"] += 1
    result = {
        "active": "",
        "strength": "",
        "sources": [{"title": r["title"], "url": r["url"]} for r in results[:SOURCES]],
    }
    if actives:
        key, _n = actives.most_common(1)[0]
        name, pages = where[key]
        result["active"] = name
        result["sources"] = [{"title": r["title"], "url": r["url"]} for r in pages[:SOURCES]]
    if strengths:
        result["strength"] = strengths.most_common(1)[0][0]
    return result


def look_up(query: str) -> dict:
    results = search(f"{query} Wirkstoff")
    logger.info("product lookup: %s results", len(results))  # never the query itself
    return suggest(results)


# --- A product by its PZN (ADR-0174, request, 2026-12-13: "Barcode"; "über Kagi … mit einer einfachen Suche ohne KI") --
# The camera reads the package's barcode in the browser; only the PZN, a number on every German package, is sent.
# Pharmacy pages title a product the same way: "IBU-ratiopharm 400 mg Filmtabletten, 20 St. - Shop-Apotheke".

PZN = re.compile(r"^\d{7,8}$")
TITLE_END = re.compile(r"\s+(?:[-|–—]\s|\(PZN|PZN\b|kaufen\b|günstig\b|bei\s)", re.IGNORECASE)
PACK = re.compile(r",?\s*\d+\s*(?:St\.?|Stück|Stk\.?|x\s*\d+\s*ml|ml|g)\b.*$", re.IGNORECASE)
FORM_WORDS = (
    ("tablet", ("tablette", "kapsel", "dragee", "lutsch", "pastille")),
    ("drops", ("tropfen", "lösung", "saft", "sirup", "suspension", "trinkampulle")),
    ("powder", ("pulver", "granulat", "beutel")),
    ("spray", ("spray", "inhal", "dosier-aerosol", "aerosol")),
    ("injection", ("injektion", "fertigspritze", "pen ")),
    ("patch", ("pflaster", "salbe", "creme", "gel ", "gel,")),
)


def pzn_of(text: str) -> str:
    """The PZN in what a barcode said, or "": Code 39 "-12345678", the securPharm Data Matrix (PPN "9N11" + PZN,
    or NTIN "01" "04150" + PZN), or the bare number."""
    text = (text or "").strip()
    for pattern in (r"^-?(\d{7,8})$", r"9N11(\d{8})\d{2}", r"(?:^|\x1d|\(01\)|^01)04150(\d{8})"):
        found = re.search(pattern, text)
        if found:
            return found.group(1).zfill(8)
    return ""


def _product(title: str) -> str:
    name = TITLE_END.split(html.unescape(title or ""))[0]
    return PACK.sub("", name).strip(" ,;:-–")


def _form(text: str) -> str:
    low = f"{text.lower()} "
    return next((key for key, words in FORM_WORDS if any(w in low for w in words)), "")


def look_up_pzn(pzn: str) -> dict:
    """Name, strength, form and active ingredient most pages agree on; then, without an ingredient, the usual
    lookup by the name found."""
    if not PZN.match(pzn or ""):
        return {"name": "", "strength": "", "form": "", "active": "", "sources": []}
    results = search(f"PZN {pzn}")
    logger.info("pzn lookup: %s results", len(results))  # never the number itself
    return _product_of(results)


def look_up_photo(lines: list[str], searching: bool = True) -> dict:
    """From the lines read on the package's front (meds.reading; the largest print first): the product, as the
    web knows it when it can be searched (only the name and strength read are sent), else as read."""
    text = " ".join(lines)
    strength = STRENGTH.search(text)
    read = {
        "name": _before_strength(lines[0]) if lines else "",
        "strength": f"{strength.group(1).replace('.', ',')} {strength.group(2).replace('mcg', 'µg')}"
        if strength
        else "",
        "form": _form(text),
        "active": "",
        "sources": [],
    }
    if not read["name"] or not searching:
        return read
    try:
        results = search(f"{read['name']} {read['strength']}".strip())
    except Unavailable:
        return read
    logger.info("photo lookup: %s results", len(results))  # never what was read
    found = _product_of(results)
    first = read["name"].split()[0].lower()
    if not found["name"].lower().startswith(first):  # the pages are about something else: keep what was read
        found["name"] = read["name"]
    return {key: found[key] or read[key] for key in read}


def _before_strength(name: str) -> str:
    strength = STRENGTH.search(name)
    return name[: strength.start()].strip(" ,") if strength and strength.start() > 2 else name.strip(" ,")


def _product_of(results: list[dict]) -> dict:
    names, forms = Counter(), Counter()
    for r in results:
        name = _product(r["title"])
        if 3 <= len(name) <= 80 and not name.lower().startswith(("pzn", "suche")):
            names[name] += 1
        form = _form(f"{r['title']} {r['text']}")
        if form:
            forms[form] += 1
    found = suggest(results)
    name = names.most_common(1)[0][0] if names else ""
    if name and not found["active"]:
        again = look_up(STRENGTH.sub("", name).strip() or name)
        found["active"] = again["active"]
        found["sources"] = found["sources"] or again["sources"]
    return {
        "name": _before_strength(name),  # "Synthetamol", the strength in its own field
        "strength": found["strength"],
        "form": forms.most_common(1)[0][0] if forms else "",
        "active": found["active"],
        "sources": found["sources"],
    }

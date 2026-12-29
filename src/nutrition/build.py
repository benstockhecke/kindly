"""
Turns the published food tables into kindly's own compact files
(nutrition/data/*.json.gz, ADR-0089). Pure Python without Django, so it runs
on the downloaded files directly:

    python3 -I src/nutrition/build.py <BLS_4_0_Daten_2025_DE.xlsx> <BLS_4_0_Components_DE_EN.xlsx> <ciqual dir>

* BLS 4.0 (Max Rubner-Institut, 2025): 7,140 foods, German and English
  names, 138 components, keys as in BLS (INFOODS tags).
* Ciqual 2025 (ANSES, Etalab 2.0): 3,484 foods, French and English names;
  components mapped onto the BLS keys (INFOODS tags, units converted),
  three that BLS lacks get keys of their own (selenium, vitamin A as RAE,
  folate as DFE).

Values are per 100 g of the edible part. Below the limit of detection or
quantification and traces count as 0; a missing value ("-") stays missing.
"""

from __future__ import annotations

import gzip
import json
import re
import sys
import zipfile
from pathlib import Path

# S405/S314: the published food tables the operator downloaded and runs this tool on by hand, not input of users
from xml.etree import ElementTree as ET  # noqa: S405

HERE = Path(__file__).resolve().parent / "data"


ZERO = {"<LOD", "<LOQ", "TR", "<LOD or <LOQ"}

# Ciqual constituent code -> (kindly/BLS key, factor to the BLS unit); None: left out (duplicate energy/protein)
CIQUAL = {
    "327": ("ENERCJ", 1),
    "328": ("ENERCC", 1),
    "332": None,
    "333": None,
    "400": ("WATER", 1),
    "10000": ("ASH", 1),
    "10004": ("NACL", 1),
    "10110": ("NA", 1),
    "10120": ("MG", 1),
    "10150": ("P", 1),
    "10170": ("CLD", 1),
    "10190": ("K", 1),
    "10200": ("CA", 1),
    "10251": ("MN", 1000),
    "10260": ("FE", 1),
    "10290": ("CU", 1000),
    "10300": ("ZN", 1),
    "10340": ("SE", 1),
    "10530": ("ID", 1),
    "25000": ("PROT625", 1),
    "25003": None,
    "31000": ("CHO", 1),
    "32000": ("SUGAR", 1),
    "32210": ("FRUS", 1),
    "32220": ("GALS", 1),
    "32250": ("GLUS", 1),
    "32410": ("LACS", 1),
    "32430": ("MALS", 1),
    "32480": ("SUCS", 1),
    "33110": ("STARCH", 1),
    "34000": ("POLYL", 1),
    "34100": ("FIBT", 1),
    "40000": ("FAT", 1),
    "40302": ("FASAT", 1),
    "40303": ("FAMS", 1),
    "40304": ("FAPU", 1),
    "40400": ("F4:0", 1),
    "40600": ("F6:0", 1),
    "40800": ("F8:0", 1),
    "41000": ("F10:0", 1),
    "41200": ("F12:0", 1),
    "41400": ("F14:0", 1),
    "41600": ("F16:0", 1),
    "41800": ("F18:0", 1),
    "41819": ("F18:1CN9", 1),
    "41826": ("F18:2CN6", 1),
    "41833": ("F18:3CN3", 1),
    "42046": ("F20:4CN6", 1),
    "42053": ("F20:5CN3", 1),
    "42263": ("F22:6CN3", 1),
    "51104": ("RAE", 1),
    "51200": ("RETOL", 1),
    "51330": ("CARTB", 1),
    "52100": ("VITD", 1),
    "52200": ("ERGCAL", 1),
    "52300": ("CHOCAL", 1),
    "53100": ("VITE", 1),
    "54101": ("VITK1", 1),
    "54104": ("VITK2", 1),
    "55100": ("VITC", 1),
    "56100": ("THIA", 1),
    "56200": ("RIBF", 1),
    "56310": ("NIA", 1),
    "56400": ("PANTAC", 1),
    "56500": ("VITB6", 1000),
    "56600": ("VITB12", 1),
    "56700": ("FOL", 1),
    "56702": ("FOLDFE", 1),
    "56704": ("FOLFD", 1),
    "56708": ("FOLAC", 1),
    "60000": ("ALC", 1),
    "65000": ("OA", 1),
    "71010": ("TOCPHA", 1),
    "75100": ("CHORL", 1),
}
EXTRA = {  # components only Ciqual has
    "SE": {"de": "Selen", "en": "Selenium", "unit": "µg", "group_de": "Elemente", "group_en": "Elements"},
    "RAE": {
        "de": "Vitamin A, Retinol-Aktivitätsäquivalent (RAE)",
        "en": "Vitamin A, retinol activity equivalents",
        "unit": "µg",
        "group_de": "Fettlösliche Vitamine",
        "group_en": "Fat-soluble vitamins",
    },
    "FOLDFE": {
        "de": "Folat-Äquivalente (DFE)",
        "en": "Folate, dietary folate equivalents",
        "unit": "µg",
        "group_de": "Wasserlösliche Vitamine",
        "group_en": "Water-soluble vitamins",
    },
}

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def xlsx_rows(path):
    """Rows of the first sheet as lists of strings (stdlib only)."""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{NS}si"):  # noqa: S314
            shared.append("".join(t.text or "" for t in si.iter(f"{NS}t")))
    for _, el in ET.iterparse(z.open("xl/worksheets/sheet1.xml")):  # noqa: S314
        if el.tag == f"{NS}row":
            out = []
            for c in el.findall(f"{NS}c"):
                index = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group():
                    index = index * 26 + ord(ch) - 64
                v = c.find(f"{NS}v")
                if c.get("t") == "s" and v is not None:
                    value = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(f"{NS}t"))
                else:
                    value = v.text if v is not None else ""
                out += [""] * (index - 1 - len(out))
                out.append(value)
            yield out
            el.clear()


def _value(text: str):
    from core.numbers import parse_or_none

    text = (text or "").strip()
    if text in ZERO or text.startswith("<"):
        return 0.0
    found = parse_or_none(text, language="de")  # the tables write German numbers
    return round(found, 4) if found is not None else None


def components(path) -> dict:
    rows = list(xlsx_rows(path))[1:]
    found = {
        r[1].strip(): {
            "de": r[2].strip(),
            "en": r[3].strip(),
            "unit": r[4].strip(),
            "group_de": r[5].split(";")[0].strip(),
            "group_en": r[6].split(";")[0].strip(),
        }
        for r in rows
        if len(r) > 6 and r[1].strip()
    }
    return {**found, **EXTRA}


def bls(path) -> list[dict]:
    rows = xlsx_rows(path)
    head = next(rows)
    columns = [(i, h.split(" ", 1)[0]) for i, h in enumerate(head) if "[" in h and "/100" in h]
    foods = []
    for r in rows:
        if not r or not r[0].strip():
            continue
        values = {}
        for i, key in columns:
            v = _value(r[i]) if i < len(r) else None
            if v is not None:
                values[key] = v
        foods.append({"code": r[0].strip(), "de": r[1].strip(), "en": r[2].strip(), "v": values})
    return foods


def ciqual(folder) -> list[dict]:
    folder = Path(folder)
    names = {}
    for a in ET.parse(folder / "alim.xml").getroot():  # noqa: S314
        names[a.findtext("alim_code").strip()] = {
            "fr": (a.findtext("alim_nom_fr") or "").strip(),
            "en": (a.findtext("alim_nom_eng") or "").strip(),
        }
    values: dict[str, dict] = {}
    for _, el in ET.iterparse(folder / "compo.xml"):  # noqa: S314
        if el.tag == "COMPO":
            target = CIQUAL.get((el.findtext("const_code") or "").strip())
            if target:
                v = _value(el.findtext("teneur") or "")
                if v is not None:
                    values.setdefault(el.findtext("alim_code").strip(), {})[target[0]] = round(v * target[1], 4)
            el.clear()
    return [
        {"code": code, "de": "", "en": n["en"], "fr": n["fr"], "v": values.get(code, {})} for code, n in names.items()
    ]


def write(name: str, data) -> Path:
    path = HERE / name
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return path


if __name__ == "__main__":
    data_xlsx, components_xlsx, ciqual_dir = sys.argv[1:4]
    for name, data in (
        ("nutrients.json.gz", components(components_xlsx)),
        ("bls_4_0.json.gz", bls(data_xlsx)),
        ("ciqual_2025.json.gz", ciqual(ciqual_dir)),
    ):
        path = write(name, data)
        print(name, len(data), path.stat().st_size)

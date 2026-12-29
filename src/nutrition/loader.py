"""Loads the food tables from nutrition/data into the database (ADR-0089);
run by migration 0002 and again by ``manage.py load_foods`` after an update."""

from __future__ import annotations

import gzip
import json

from .nutrients import DATA

FILES = (("bls", "bls_4_0.json.gz"), ("ciqual", "ciqual_2025.json.gz"))


def load(Food) -> int:  # noqa: N803 - the model, also the historical one of a migration
    count = 0
    for source, filename in FILES:
        with gzip.open(DATA / filename, "rt", encoding="utf-8") as f:
            foods = json.load(f)
        known = {f.code: f for f in Food.objects.filter(source=source)}
        new, changed = [], []
        for item in foods:
            values = item["v"]
            row = known.get(item["code"]) or Food(source=source, code=item["code"])
            row.name_de, row.name_en, row.name_fr = (
                item.get("de", "")[:300],
                item.get("en", "")[:300],
                item.get("fr", "")[:300],
            )
            row.values, row.kcal = values, values.get("ENERCC")
            (changed if row.pk else new).append(row)
        Food.objects.bulk_create(new, batch_size=500)
        Food.objects.bulk_update(changed, ["name_de", "name_en", "name_fr", "values", "kcal"], batch_size=500)
        count += len(foods)
    return count

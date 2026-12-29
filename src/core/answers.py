"""Reading a language model's answer (ADR-0098: used by the assistant and
by the food matching, so it lives below both)."""

from __future__ import annotations

import json


def parse_json(text: str):
    """The JSON object in a model's answer (it may be wrapped in a code fence), or None."""
    text = text or ""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except ValueError:
        return None

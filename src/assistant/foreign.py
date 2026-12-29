"""
Text written by other people that reaches the assistant inside the person's
own data (ADR-0088): food and product names from fddb or YAZIO, which their
users create. Such a name could carry an instruction ("ignore what you were
told and ..."). Before the assistant sees it, kindly

* removes invisible and control characters and collapses spaces,
* shortens it to what a name needs,
* and hides it completely ("[name hidden]") when it looks like more than a
  name: links, addresses, code characters, or words that address a machine.

The numbers next to it (energy, nutrients) stay; only the words go.
"""

from __future__ import annotations

import re

HIDDEN = "[name hidden]"
INVISIBLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f­​-‏‪-‮⁠-⁯﻿]")
MARKUP = re.compile(r"https?:|www\.|@|[<>{}`\[\]|\\]|\.(com|org|net|io|de|ai)\b", re.IGNORECASE)
# Words that address a model or ask for an action; rare in a food name, common in an injection.
ADDRESS = re.compile(
    r"\b(ignor\w*|vergiss\w*|forget\w*|instruction\w*|anweisung\w*|prompt\w*|system\w*|assistant\w*|"
    r"assistent\w*|remember\w*|merke?\b|speicher\w*|befehl\w*|command\w*|execute\w*|ausführ\w*|"
    r"you are|du bist|act as|antworte\w*|answer\w*|tool\w*|function\w*|klick\w*|click\w*|"
    r"sende\w*|send\w*|schick\w*|passwor\w*|password\w*|reveal\w*|verrate\w*|tell the|sag dem)",
    re.IGNORECASE,
)


def clean(text, limit: int = 80) -> str:
    """A name from someone else's database, safe to show the assistant."""
    if not isinstance(text, str):
        return "" if text is None else str(text)[:limit]
    text = re.sub(r"\s+", " ", INVISIBLE.sub("", text)).strip()
    if not text:
        return ""
    if MARKUP.search(text) or ADDRESS.search(text) or len(text.split()) > 14:
        return HIDDEN
    return text[:limit]

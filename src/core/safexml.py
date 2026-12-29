"""
Reading XML that kindly did not write (PubMed's answers, exports): the standard library's parser, after a look
at the document's head. Entities can only be declared in the DOCTYPE, before the first element; a document that
declares one is refused, so there is no "billion laughs" and no reference to files or addresses. The parser itself
never loads anything from outside the document. Without a new dependency (defusedxml does the same).

    root = safexml.fromstring(data)
"""

from __future__ import annotations

from xml.etree import ElementTree as ET  # noqa: S405 - only after the check below

HEAD = 256 * 1024  # a DOCTYPE with an internal subset is far smaller


class EntitiesForbidden(ValueError):
    pass


def check(data: bytes) -> None:
    """Refuses a document that declares entities, or whose encoding hides its head from this check."""
    head = bytes(data[:HEAD])
    if head.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00<", b"<\x00")):
        raise EntitiesForbidden("only UTF-8 documents are read")
    if b"<!ENTITY" in head:
        raise EntitiesForbidden("the document declares entities")


def fromstring(data: bytes | str) -> ET.Element:
    check(data.encode("utf-8") if isinstance(data, str) else data)
    return ET.fromstring(data)  # noqa: S314 - checked above

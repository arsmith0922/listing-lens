from __future__ import annotations

from pydantic import BaseModel

from listinglens.domain.citation import TextLocator
from listinglens.domain.removal import ClassFound, ProvisionFound, RemovalReading, UnreadClass

# The Form 25 part of the field mapping (D45, D81, D83): every field of every reader model that
# classify_pathway's Form 25 lookups read, and the view field it becomes. It is merged into
# MAPPING in tests/tools_mapping.py, which stays the one table the test reads.


def _same(view: str, *fields: str) -> dict[str, str]:
    return {field: f"{view}.{field}" for field in fields}


REMOVAL_MAPPING: dict[type[BaseModel], dict[str, str]] = {
    TextLocator: _same(
        "QuoteView",
        "kind",
        "cik",
        "accession_no",
        "document_name",
        "section_label",
        "anchor_text",
        "char_start",
        "char_end",
    ),
    ClassFound: _same("ClassView", "kind", "quote"),
    UnreadClass: _same("UnreadClassView", "reason", "quote"),
    ProvisionFound: _same("ProvisionView", "provision", "quote"),
    RemovalReading: {
        "accession_no": "omitted: the lookup's filing citation carries it",
        "document_name": "Form25LookupView.document",
        **_same(
            "Form25LookupView", "text_rules", "effect", "classes", "unread", "not_read", "provision"
        ),
    },
}

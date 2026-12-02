from __future__ import annotations

from typing import Final

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.removal import (
    ClassFound,
    NotRead,
    ProvisionFound,
    RemovalReading,
    UnreadClass,
)
from listinglens.reader import classes, form25_fields
from listinglens.reader.normalize import TEXT_RULES, normalize
from listinglens.reader.quotes import Where, locate

# One Form 25's primary document read (D81): its format by its name (an exchange's XML form or an
# issuer's HTML or text cover; anything else, such as a scan, is not read), its bytes decoded as
# UTF-8 and nothing else, its text under the text rules, then its classes and its box. Pure and
# total: every shape it does not expect is not_read with a reason, never an error.
XML: Final = ".xml"
COVERS: Final = (".htm", ".html", ".txt")
_BOM: Final = chr(0xFEFF)


def _unread(accession: AccessionNumber, document_name: str, why: NotRead) -> RemovalReading:
    return RemovalReading(
        accession_no=accession,
        document_name=document_name,
        text_rules=TEXT_RULES,
        effect="not_read",
        classes=(),
        not_read=why,
        provision=None,
    )


def read_form25(
    body: bytes, document_name: str, cik: Cik, accession: AccessionNumber
) -> RemovalReading:
    """What the Form 25 removes and the box it marks, each cited to the company's record."""
    name = document_name.casefold()
    if not name.endswith((XML, *COVERS)):
        return _unread(accession, document_name, "not_text")
    try:
        markup = body.decode("utf-8").removeprefix(_BOM)
    except UnicodeDecodeError:
        return _unread(accession, document_name, "not_utf8")
    xml = name.endswith(XML)
    normalized = normalize(markup, xml=xml)
    where = Where(cik, accession, document_name)
    region = form25_fields.xml_class(normalized) if xml else form25_fields.html_class(normalized)
    read: list[ClassFound] = []
    unread: list[UnreadClass] = []  # with no class read either, it is no_class_field
    if region is not None:
        read, unread = classes.read_classes(normalized, region, where)
    box = form25_fields.xml_box(normalized) if xml else form25_fields.html_box(normalized)
    quote = None if box is None else locate(normalized.text, *box[1], where, form25_fields.SECTION)
    effect, why = classes.effect_of(read, unread)
    return RemovalReading(
        accession_no=accession,
        document_name=document_name,
        text_rules=TEXT_RULES,
        effect=effect,
        classes=tuple(read),
        unread=tuple(unread),
        not_read=why,
        provision=None
        if box is None or quote is None
        else ProvisionFound(provision=box[0], quote=quote),
    )

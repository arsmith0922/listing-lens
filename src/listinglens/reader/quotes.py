from __future__ import annotations

from typing import Final, NamedTuple

from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik

# A quote is a verbatim span of a document's text under the text rules (D53, D81): its anchor is
# the text at its span, at most 300 characters, with no whitespace at either end.
MAX_QUOTE: Final = 300


class Where(NamedTuple):
    """The document a quote is from, as the company's record lists the filing."""

    cik: Cik
    accession: AccessionNumber
    document: str


def locate(text: str, start: int, end: int, where: Where, section: str) -> TextLocator | None:
    """The quote of the text at the span, or None when the span is empty, longer than 300
    characters, outside the text, or has whitespace at an end."""
    anchor = text[start:end] if 0 <= start < end <= len(text) else ""
    if not anchor or len(anchor) > MAX_QUOTE or anchor.strip() != anchor:
        return None
    return TextLocator(
        cik=where.cik,
        accession_no=where.accession,
        document_name=where.document,
        section_label=section,
        anchor_text=anchor,
        char_start=start,
        char_end=end,
    )


def quote_span(text: str, start: int, end: int, at: int, to: int) -> tuple[int, int]:
    """The span to quote around a phrase at (at, to) in the sentence (start, end): whole words of
    the sentence and at most 300 characters (R10): the sentence itself; else from its start when
    the phrase ends within its first 300; else to its end when the phrase starts within its last
    300; else ending at the phrase's end."""
    if end - start <= MAX_QUOTE:
        return start, end
    if to - start <= MAX_QUOTE:
        stop = start + MAX_QUOTE
        while stop > to and not text[stop].isspace():
            stop -= 1
        return start, stop
    last = end if end - at <= MAX_QUOTE else to
    first = last - MAX_QUOTE
    while first < at and not text[first - 1].isspace():
        first += 1
    return first, last


def verify(text: str, quote: TextLocator) -> bool:
    """Whether the quote's anchor is exactly the text at its span."""
    return (
        quote.char_end <= len(text) and text[quote.char_start : quote.char_end] == quote.anchor_text
    )

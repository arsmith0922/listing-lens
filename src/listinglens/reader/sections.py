from __future__ import annotations

from collections.abc import Sequence

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.statement import AlternatePage, Section, StatementSections
from listinglens.reader import section_words as w
from listinglens.reader.contents import Contents, Entry, read_contents
from listinglens.reader.normalize import TEXT_RULES
from listinglens.reader.passage_words import ALTERNATE_PAGE
from listinglens.reader.quotes import passage_text
from listinglens.reader.window import is_html

# The sections of one whole prospectus (D97), cut at the places its own contents link to, by fixed
# rules and no model. The cover runs from the document's first byte to the first target, each
# section to the next target, and the last to the document's end, so every byte is in exactly one.
# Pure and total: a document whose contents cannot be read has its reason and no sections. Only
# bytes are cut here. A section's text is made when it is asked for, under the text rules, and a
# quote of it is a passage's quote, with the section's bytes as the passage and its label.


def _cut(entries: Sequence[Entry], size: int) -> tuple[Section, ...]:
    ends = [*(entry.place for entry in entries), size]
    cover = Section(label=w.COVER, kind="cover", byte_start=0, byte_end=ends[0])
    listed = [
        Section(
            label=w.label_of(entry.title),
            kind=w.kind_of(entry.title),
            byte_start=entry.place,
            byte_end=end,
        )
        for entry, end in zip(entries, ends[1:], strict=True)
    ]
    return (cover, *listed)


def _alternate_page(body: bytes, last: Section) -> AlternatePage | None:
    """The first mark of an alternate page in the last section, or None."""
    hit = ALTERNATE_PAGE.search(body, last.byte_start)
    if hit is None:
        return None
    words = " ".join((passage_text(body, *hit.span()) or "").split())
    return AlternatePage(byte_start=hit.start(), words=words)


def read_sections(
    body: bytes, document_name: str, *, cik: Cik, accession: AccessionNumber
) -> StatementSections:
    """The document's sections in order, the cover first, or the reason there are none."""
    found = read_contents(body) if is_html(document_name) else Contents((), "not_html")
    sections = _cut(found.entries, len(body)) if found.why is None else ()
    return StatementSections(
        cik=cik,
        accession_no=accession,
        document_name=document_name,
        document_size=len(body),
        text_rules=TEXT_RULES,
        reading_rules=w.READING_RULES,
        sections=sections,
        alternate_page=_alternate_page(body, sections[-1]) if sections else None,
        ends_at_financial_statements=bool(sections) and sections[-1].kind == "financial_statements",
        not_read=found.why,
    )


def section_text(body: bytes, section: Section) -> str | None:
    """The text of one section of the document its sections were read from, or None when the bytes
    are not UTF-8, which that document's never are."""
    return passage_text(body, section.byte_start, section.byte_end)

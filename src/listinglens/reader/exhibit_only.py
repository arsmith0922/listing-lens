from __future__ import annotations

import re
from typing import Final

from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.normalize import Span
from listinglens.reader.quotes import MAX_QUOTE, Where, locate, passage_text, quote_span
from listinglens.reader.sentences import sentence_spans
from listinglens.reader.settling import start_text
from listinglens.reader.window import is_html

# Whether an amendment holds no prospectus (D97), by two signs that must both hold, and the one
# file in reader/ that holds their words. Sign one: no line of the whole document's text is only
# "Risk Factors", as a line of every recorded prospectus is, in its contents and over the section.
# Sign two: one sentence near its start names both an amendment and an exhibit, as a filer's note
# explaining an exhibit-only amendment does. Either alone is not enough: a prospectus can name both
# in a sentence, and one whose heading is an image has no such line. Fixed rules, no model. Pure and
# total: what cannot be read has no sign, so it is never taken for one with no prospectus.
NOTE_SECTION: Final = "Amendment note"  # the section label of the sentence quoted
_EITHER: Final = re.compile(r"\b(?:(amendment)|exhibits?)\b", re.IGNORECASE)
# Punctuation, and at most one page number: 12, F-12 or S-12.
_BESIDE: Final = r"[\W_]*(?:(?:[A-Z]-)?[0-9]{1,4}[\W_]*)?"
_ALONE: Final = re.compile(rf"{_BESIDE}(?i:risk[ \t]factors){_BESIDE}")


def lone_lines(text: str) -> int:
    """How many lines of the text are only "Risk Factors", case ignored, with nothing beside it
    but punctuation or a page number."""
    return sum(1 for line in text.split("\n") if _ALONE.fullmatch(line))


def _both(text: str, sentence: Span) -> Span | None:
    """From the one word to the other, at the first place in the sentence where both stand within
    the length of one quote, or None."""
    latest: dict[bool, int] = {}  # where each word was last seen to start
    for hit in _EITHER.finditer(text, *sentence):
        amendment = hit[1] is not None
        latest[amendment] = hit.start()
        other = latest.get(not amendment)
        if other is not None and hit.end() - other <= MAX_QUOTE:
            return other, hit.end()
    return None


def _note(text: str, where: Where) -> TextLocator | None:
    """The first sentence that names both, or the part of it that holds both, as D84's quote_span
    chooses it."""
    for start, end in sentence_spans(text):
        both = _both(text, (start, end))
        if both is not None:
            return locate(text, *quote_span(text, start, end, *both), where, NOTE_SECTION)
    return None


def exhibit_note(
    body: bytes, document_name: str, *, cik: Cik, accession: AccessionNumber
) -> TextLocator | None:
    """The filer's note in a document that holds no prospectus, or None when it may hold one. The
    whole text is made only once the start has given a note. A text document is one line under the
    text rules, so its headings cannot be looked for and it is never taken for one."""
    if not is_html(document_name):
        return None
    note = _note(start_text(body, document_name).text, Where(cik, accession, document_name))
    if note is None:
        return None
    whole = passage_text(body, 0, len(body))
    return None if whole is None or lone_lines(whole) else note

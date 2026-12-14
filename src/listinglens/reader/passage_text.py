from __future__ import annotations

import re
from collections.abc import Sequence
from typing import NamedTuple

from listinglens.domain.citation import PassageLocator
from listinglens.domain.warning import PassageUnread
from listinglens.reader import passage_words as w
from listinglens.reader.normalize import Span
from listinglens.reader.passages import anchor_hits, passages
from listinglens.reader.quotes import Where, locate_passage, passage_text, quote_span
from listinglens.reader.sentences import sentence_spans

# The text of a large document's passages (D87), shared by the auditor-change and going-concern
# readers: each passage around the anchor hits at the record margins, its text under the text
# rules and its sentences. A sentence on the first line of a passage cut after the body's start,
# or on the last line of one cut before its end, is never read: the cut may have split it. A
# heading never counts, and a quote starts at its sentence's first letter, digit or bracket.
OPENS: frozenset[str] = frozenset("([")  # a bracket a quote may start at


class Passage(NamedTuple):
    byte_start: int  # the passage in the document's bytes
    byte_end: int
    text: str
    sentences: tuple[Span, ...]  # the sentences read, in order


def _read_span(text: str, cut_start: bool, cut_end: bool) -> Span:
    """The characters of the text whose lines are read: all but a cut first or last line."""
    first = text.find("\n") + 1 or len(text) if cut_start else 0
    last = max(text.rfind("\n"), 0) if cut_end else len(text)
    return first, last


def read_passages(
    body: bytes, anchors: Sequence[re.Pattern[bytes]]
) -> tuple[Passage, ...] | PassageUnread:
    """The passages around the anchors' hits, or why the document cannot be read."""
    spans = passages(body, anchor_hits(body, anchors), w.RECORD_BEFORE, w.RECORD_AFTER)
    if not spans:
        return "no_phrase"
    if len(spans) > w.MAX_PASSAGES:
        return "too_many_passages"
    found: list[Passage] = []
    for start, end in spans:
        text = passage_text(body, start, end)
        if text is None:
            return "not_utf8"
        first, last = _read_span(text, start > 0, end < len(body))
        kept = tuple((a, z) for a, z in sentence_spans(text) if a >= first and z <= last)
        found.append(Passage(start, end, text, kept))
    return tuple(found)


def is_heading(text: str, span: Span) -> bool:
    """Whether the sentence is a heading: no lower-case word of six letters or more."""
    return w.HEADING_WORD.search(text[span[0] : span[1]]) is None


def passage_quote(
    passage: Passage, sentence: Span, phrase: Span, where: Where, section: str
) -> PassageLocator | None:
    """The quote around a phrase of a sentence, as D84's quote_span chooses it, from the
    sentence's first letter, digit or bracket; else the phrase alone, so a reader stays total."""
    text, start = passage.text, sentence[0]
    while start < phrase[0] and not (text[start].isalnum() or text[start] in OPENS):
        start += 1
    span = quote_span(text, start, sentence[1], phrase[0], phrase[1])
    at = (passage.byte_start, passage.byte_end)
    return locate_passage(text, span, at, where, section) or locate_passage(
        text, phrase, at, where, section
    )

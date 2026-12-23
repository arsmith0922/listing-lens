from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final, NamedTuple

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.settling import PhraseMatch, SettlingReading, SettlingUnread
from listinglens.reader import settling_words as w
from listinglens.reader.normalize import TEXT_RULES, Span, normalize
from listinglens.reader.notice_words import BOM, SUFFIXES
from listinglens.reader.quotes import MAX_QUOTE, Where, locate, quote_span
from listinglens.reader.sentences import sentence_spans
from listinglens.reader.window import is_html, window

# The start of one filing's main document, read for fixed phrases (D86), by fixed rules and no
# model. Pure and total: a document that is not HTML or text, not UTF-8 in its window, or left with
# no text is unread with its reason, never an error. A phrase counts word for word, case ignored,
# inside one sentence, with no letter, digit or underscore touching either end, unless a negator is
# among the few words before it in that sentence. A phrase that holds a negator itself is not
# negated by it: only the words before the phrase are looked at, found by walking back from it.
_STEP: Final = 64  # how many characters the walk back takes first, doubled until it has enough


class Start(NamedTuple):
    """The text of a document's start under the text rules, or no text and the reason."""

    text: str
    why: SettlingUnread | None


def _pattern(phrase: str) -> re.Pattern[str]:
    """The phrase as whole words, case ignored. Its words stand one space apart, so a match is the
    phrase itself and never runs from one table cell into the next."""
    if not phrase or " ".join(phrase.split()) != phrase or len(phrase) > MAX_QUOTE:
        raise InputValidationError(field="phrase", value=phrase)
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)


def _words_before(text: str, start: int, at: int) -> list[str]:
    """The last words of the text from start to at, case folded, at most NEGATED_WITHIN. One more
    word than that shows that the walk back has not cut the first of them."""
    step = _STEP
    while True:
        first = max(start, at - step)
        words: list[str] = w.WORD.findall(text[first:at].casefold())
        if first == start or len(words) > w.NEGATED_WITHIN:
            return words[-w.NEGATED_WITHIN :]
        step *= 2


def _negated(text: str, start: int, at: int) -> bool:
    """Whether a negator is among the last words before a phrase, in the sentence from start."""
    near = f" {' '.join(_words_before(text, start, at))} "
    return any(f" {negator} " in near for negator in w.NEGATORS)


def _matches(text: str, spans: Sequence[Span], phrase: str, where: Where) -> list[PhraseMatch]:
    """Every use of the phrase that counts, each with the quote around it."""
    pattern = _pattern(phrase)
    found: list[PhraseMatch] = []
    for start, end in spans:
        for hit in pattern.finditer(text, start, end):
            if _negated(text, start, hit.start()):
                continue
            match = locate(text, hit.start(), hit.end(), where, w.SETTLING_SECTION)
            first, last = quote_span(text, start, end, hit.start(), hit.end())
            quote = locate(text, first, last, where, w.SETTLING_SECTION)
            if match is not None and quote is not None:
                found.append(PhraseMatch(phrase=phrase, match=match, quote=quote))
    return found


def start_text(body: bytes, document_name: str) -> Start:
    """The text of the document's first READ_BUDGET bytes. When the window cut the document its
    last line is dropped, because the cut may have left only part of it. A text document is one
    line under the text rules, so one longer than the budget is no_text."""
    if not document_name.casefold().endswith(SUFFIXES):
        return Start("", "not_text")
    start = window(body, w.READ_BUDGET, html=is_html(document_name))
    try:
        markup = start.decode("utf-8").removeprefix(BOM)
    except UnicodeDecodeError:
        return Start("", "not_utf8")
    text = normalize(markup, xml=False).text
    if len(start) < len(body):
        text = text.rpartition("\n")[0]
    return Start(text, None if text else "no_text")


def read_settling(
    body: bytes,
    document_name: str,
    *,
    cik: Cik,
    accession: AccessionNumber,
    phrases: Sequence[str],
) -> SettlingReading:
    """Every phrase that counts in the document's start, in the text's order."""

    def reading(matches: Sequence[PhraseMatch], why: SettlingUnread | None) -> SettlingReading:
        return SettlingReading(
            cik=cik,
            accession_no=accession,
            document_name=document_name,
            text_rules=TEXT_RULES,
            reading_rules=w.READING_RULES,
            matches=tuple(matches),
            not_read=why,
        )

    text, why = start_text(body, document_name)
    if why is not None:
        return reading((), why)
    where = Where(cik, accession, document_name)
    spans = sentence_spans(text)
    found = [match for phrase in phrases for match in _matches(text, spans, phrase, where)]
    return reading(sorted(found, key=lambda m: (m.match.char_start, m.match.char_end)), None)

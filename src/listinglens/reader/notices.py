from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from typing import Literal, NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.notice import NoticeOutcome, NoticeReading, NoticeUnread
from listinglens.reader import notice_words as w
from listinglens.reader.normalize import TEXT_RULES, normalize
from listinglens.reader.quotes import MAX_QUOTE, Where, locate
from listinglens.reader.sentences import sentence_spans

# One 6-K document the notice search matched, read (D84): what it announces, by fixed rules and
# no model, with the quote that decides it. Pure and total: a document that is not HTML or text,
# not UTF-8, or holds none of the search phrases is unread with its reason, never an error. Only
# a press release or the 6-K's cover can announce (announces, from the flags layer's choice): any
# other exhibit, such as a purchase agreement whose representations name the exchange, reads as
# not_a_notice. The phrases arrive as an argument, so reader/ holds none of them.
Kind = Literal["step", "panel", "deficiency", "regained", "phrase"]  # phrase: a search phrase
KINDS: tuple[tuple[Kind, re.Pattern[str]], ...] = (
    ("step", w.STEP),
    ("panel", w.PANEL),
    ("deficiency", w.DEFICIENCY),
    ("regained", w.REGAINED),
)


class Found(NamedTuple):
    kind: Kind
    start: int  # the sentence
    end: int
    at: int  # the decisive phrase
    to: int


def _event_date(sentence: str) -> date | None:
    """The first date written "on Month D, YYYY", or None; a date that cannot be is None."""
    for found in w.DATE.finditer(sentence):
        if w.ON_BEFORE.search(sentence[: found.start()]):
            month = w.MONTHS.index(found.group(1)) + 1
            try:
                return date(int(found.group(3)), month, int(found.group(2)))
            except ValueError:
                return None
    return None


def _retelling(sentence: str, filed: date) -> bool:
    if w.OPENER.match(sentence):
        return True
    told = _event_date(sentence)
    return told is not None and (filed - told).days > w.RETELLING_DAYS


def _conditional(before: str) -> bool:
    return w.MARKER.search(before) is not None or w.MAY.search(before) is not None


def counted(text: str, spans: Sequence[tuple[int, int]], filed: date) -> list[Found]:
    """Every decisive phrase that counts: in an event sentence that is no retelling, with no
    conditional marker before it."""
    found: list[Found] = []
    for start, end in spans:
        sentence = text[start:end]
        if not (w.PARTY.search(sentence) and w.EVENT.search(sentence)):
            continue
        if _retelling(sentence, filed):
            continue
        for kind, pattern in KINDS:
            for phrase in pattern.finditer(sentence):
                if not _conditional(sentence[: phrase.start()]):
                    at = start + phrase.start()
                    found.append(Found(kind, start, end, at, start + phrase.end()))
    return found


def decide(text: str, found: Sequence[Found]) -> tuple[NoticeOutcome, Found] | None:
    """The outcome by precedence and the sentence that decides it: a delisting step, then a
    deficiency, then regained. A Panel decision is a step unless the document finds compliance and
    no Panel sentence sets a condition. The first deciding sentence that ends a sentence is chosen,
    else the first deciding line."""
    kinds = {item.kind for item in found}
    deciding: tuple[Kind, ...]
    outcome: NoticeOutcome
    if "step" in kinds:
        outcome, deciding = "delisting_step", ("step", "panel")
    elif "panel" in kinds:
        panels = [item for item in found if item.kind == "panel"]
        conditioned = any(w.PANEL_CONDITION.search(text[p.start : p.end]) for p in panels)
        if "regained" in kinds and not conditioned:
            outcome, deciding = "regained", ("regained",)
        else:
            outcome, deciding = "delisting_step", ("panel",)
    elif "deficiency" in kinds:
        outcome, deciding = "deficiency", ("deficiency",)
    elif "regained" in kinds:
        outcome, deciding = "regained", ("regained",)
    else:
        return None
    chosen = [item for item in found if item.kind in deciding]
    ended = [item for item in chosen if w.ENDS_SENTENCE.search(text[item.start : item.end])]
    return outcome, (ended or chosen)[0]


def phrase_pattern(phrases: Sequence[str]) -> re.Pattern[str]:
    """The search phrases as one pattern, case ignored and any run of whitespace between words,
    shortest first so that at one place the shortest phrase is the one found."""
    words = sorted((p.split() for p in phrases if p.split()), key=lambda ws: len(" ".join(ws)))
    return re.compile("|".join(w.GAP.join(map(re.escape, ws)) for ws in words), re.IGNORECASE)


def first_phrase(
    text: str, spans: Sequence[tuple[int, int]], pattern: re.Pattern[str]
) -> Found | None:
    """The first sentence, in order, that holds a search phrase, at the first phrase in it."""
    for start, end in spans:
        hit = pattern.search(text, start, end)
        if hit is not None:
            return Found("phrase", start, end, hit.start(), hit.end())
    return None


def quote_span(text: str, found: Found) -> tuple[int, int]:
    """The quote, whole words of the deciding sentence and at most 300 characters (R10): the
    sentence itself; else from its start when the phrase ends within its first 300; else to its
    end when the phrase starts within its last 300; else ending at the phrase's end."""
    start, end, at, to = found.start, found.end, found.at, found.to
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


def _unread(cik: Cik, accession: AccessionNumber, name: str, why: NoticeUnread) -> NoticeReading:
    return NoticeReading(
        cik=cik,
        accession_no=accession,
        document_name=name,
        text_rules=TEXT_RULES,
        reading_rules=w.READING_RULES,
        outcome=None,
        not_read=why,
        quote=None,
    )


def read_notice(
    body: bytes,
    document_name: str,
    *,
    cik: Cik,
    accession: AccessionNumber,
    filed: date,
    phrases: Sequence[str],
    announces: bool,
) -> NoticeReading:
    """What the document announces, with its quote, cited to the company's record."""
    if not document_name.casefold().endswith(w.SUFFIXES):
        return _unread(cik, accession, document_name, "not_text")
    try:
        markup = body.decode("utf-8").removeprefix(w.BOM)
    except UnicodeDecodeError:
        return _unread(cik, accession, document_name, "not_utf8")
    text = normalize(markup, xml=False).text
    spans = sentence_spans(text)
    matched = first_phrase(text, spans, phrase_pattern(phrases))
    if matched is None:
        return _unread(cik, accession, document_name, "no_phrase")
    decided = decide(text, counted(text, spans, filed)) if announces else None
    outcome: NoticeOutcome
    outcome, found = ("not_a_notice", matched) if decided is None else decided
    section = w.MATCH_SECTION if decided is None else w.NOTICE_SECTION
    where = Where(cik, accession, document_name)
    start, end = quote_span(text, found)
    # A sentence with no space in its last 300 characters leaves no whole word to quote: then the
    # decisive phrase alone is the quote, so the reader stays total.
    quote = locate(text, start, end, where, section) or locate(
        text, found.at, found.to, where, section
    )
    return NoticeReading(
        cik=cik,
        accession_no=accession,
        document_name=document_name,
        text_rules=TEXT_RULES,
        reading_rules=w.READING_RULES,
        outcome=outcome,
        not_read=None,
        quote=quote,
    )

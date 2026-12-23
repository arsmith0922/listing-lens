from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from typing import Literal, NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.notice import NoticeOutcome, NoticeReading, NoticeUnread
from listinglens.reader import notice_words as w
from listinglens.reader.normalize import TEXT_RULES, normalize
from listinglens.reader.quotes import Where, locate, quote_span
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
    found = w.EVENT_DATE.search(sentence)
    if found is None:
        return None
    try:
        return date(int(found.group(3)), w.MONTHS.index(found.group(1)) + 1, int(found.group(2)))
    except ValueError:
        return None


def _retelling(sentence: str, filed: date) -> bool:
    if w.OPENER.match(sentence):
        return True
    told = _event_date(sentence)
    return told is not None and (filed - told).days > w.RETELLING_DAYS


def _marker_end(sentence: str) -> int:
    """Where the sentence's first conditional marker ends, or past the sentence for none."""
    hits = (pattern.search(sentence) for pattern in (w.MARKER, w.MAY))
    return min((hit.end() for hit in hits if hit is not None), default=len(sentence) + 1)


def _touched(sentence: str, at: int) -> bool:
    """Whether a marker touches the phrase that starts here, as in "ifnot in compliance". The
    sentence is cut at the phrase, so the marker is a whole word before it."""
    near = max(at - w.MARKER_LENGTH, 0)
    return any(pattern.search(sentence, near, at) for pattern in (w.MARKER, w.MAY))


def counted(text: str, spans: Sequence[tuple[int, int]], filed: date) -> list[Found]:
    """Every decisive phrase that counts: in an event sentence that is no retelling, with no
    conditional marker before it. A sentence's first marker is found once for all its phrases."""
    found: list[Found] = []
    for start, end in spans:
        sentence = text[start:end]
        if not (w.PARTY.search(sentence) and w.EVENT.search(sentence)):
            continue
        if _retelling(sentence, filed):
            continue
        marker_end = _marker_end(sentence)
        for kind, pattern in KINDS:
            for phrase in pattern.finditer(sentence):
                if marker_end > phrase.start() and not _touched(sentence, phrase.start()):
                    at = start + phrase.start()
                    found.append(Found(kind, start, end, at, start + phrase.end()))
    return found


def _holding(text: str, found: Sequence[Found], pattern: re.Pattern[str]) -> list[Found]:
    """Those whose sentence holds the pattern. Each sentence is read once, however many phrases
    it has."""
    held = {span for span in {(f.start, f.end) for f in found} if pattern.search(text, *span)}
    return [item for item in found if (item.start, item.end) in held]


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
        if "regained" in kinds and not _holding(text, panels, w.PANEL_CONDITION):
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
    return outcome, (_holding(text, chosen, w.ENDS_SENTENCE) or chosen)[0]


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
    start, end = quote_span(text, found.start, found.end, found.at, found.to)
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

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Literal, NamedTuple

from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import (
    GoingConcernOutcome,
    GoingConcernReading,
    PassageUnread,
    SaidBy,
)
from listinglens.reader import going_concern_words as w
from listinglens.reader import notice_words as nw
from listinglens.reader import passage_words as pw
from listinglens.reader.going_concern_reports import (
    Report,
    earlier,
    quoted_report,
    report_of,
    reports,
)
from listinglens.reader.normalize import TEXT_RULES, Span
from listinglens.reader.passage_text import Passage, is_heading, passage_quote, read_passages
from listinglens.reader.quotes import Where

# One document the going-concern search matched, read (D87): whether it states substantial doubt
# about the company's own ability to continue as a going concern, by fixed rules and no model,
# read in its passages around the doubt and opinion anchors. Pure and total. Existing doubt
# anywhere in the document wins (R6), quoted from an auditor's report before the company's own
# words, with an alleviation the document states kept beside it; then an alleviation, an earlier
# report, a hypothetical, a negated and a described doubt, and else no doubt.
Kind = Literal[
    "existing", "alleviated", "earlier_report", "hypothetical", "negated", "described",
    "heading", "other",
]  # fmt: skip
MENTIONS: tuple[GoingConcernOutcome, ...] = (
    "alleviated", "earlier_report", "hypothetical", "negated", "described"
)  # fmt: skip


class Read(NamedTuple):
    kind: Kind
    passage: Passage
    sentence: Span
    phrase: Span  # the doubt, or the alleviate word, in the passage's text
    said_by: SaidBy | None


def _clause(before: str) -> list[str]:
    """The words of the text before a phrase that come after its last clause stop."""
    return w.WORD.findall(w.CLAUSE_STOP.split(before)[-1])


def _marker(before: str, reach: int) -> bool:
    near = " ".join(_clause(before)[-reach:]) if reach else ""
    return nw.MARKER.search(near) is not None or nw.MAY.search(near) is not None


def _negator(before: str) -> bool:
    near = [word.casefold() for word in _clause(before)[-w.NEGATION_REACH :]]
    return any(word in w.NEGATORS for word in near)


def _stated(before: str) -> bool:
    """Whether an alleviation is stated: not negated, not hoped for and not after "to"."""
    words = w.WORD.findall(before)
    hoped = nw.MARKER.search(before) is not None or nw.MAY.search(before) is not None
    after_to = bool(words) and words[-1].casefold() == w.AFTER_TO
    return not (_negator(before) or hoped or after_to)


def read_sentence(
    passage: Passage, span: Span, found: tuple[Report, ...], own_period: date | None
) -> Read | None:
    """The sentence as read, when it holds the doubt; None for one that does not. A heading, or
    a sentence not about the company's own going concern, is neither a doubt nor a mention."""
    text, start = passage.text, span[0]
    sentence = text[start : span[1]]
    doubt = w.DOUBT.search(sentence)
    if doubt is None:
        return None
    phrase = (start + doubt.start(), start + doubt.end())
    if is_heading(text, span):
        return Read("heading", passage, span, phrase, None)
    if not w.OWN_ABILITY.search(sentence):
        return Read("other", passage, span, phrase, None)
    alleviate = w.ALLEVIATE.search(sentence)
    before = sentence[: doubt.start()]
    report = report_of(found, start)
    said: SaidBy = "company" if report is None else "auditor_report"
    if alleviate is not None:
        if _stated(sentence[: alleviate.start()]):
            at = (start + alleviate.start(), start + alleviate.end())
            return Read("alleviated", passage, span, at, None)
        return Read("existing", passage, span, phrase, said)
    kind: Kind = "existing"
    if _marker(before, w.HYPOTHETICAL_REACH):
        kind = "hypothetical"
    elif _negator(before):
        kind = "negated"
    elif w.DESCRIBED.search(sentence, doubt.end()):
        kind = "described"
    elif quoted_report(text, phrase[0]) or (report is not None and earlier(report, own_period)):
        kind = "earlier_report"
    return Read(kind, passage, span, phrase, said if kind == "existing" else None)


def read_sentences(passages: Sequence[Passage], own_period: date | None) -> list[Read]:
    """Every sentence of the passages that holds the doubt, as read, in order."""
    read: list[Read] = []
    for passage in passages:
        found = reports(passage)
        for span in passage.sentences:
            item = read_sentence(passage, span, found, own_period)
            if item is not None:
                read.append(item)
    return read


def _first(found: Sequence[Read]) -> Read:
    """The first that ends a sentence, else the first."""
    ended = [f for f in found if nw.ENDS_SENTENCE.search(f.passage.text, *f.sentence)]
    return (ended or list(found))[0]


def _decide(found: Sequence[Read]) -> tuple[GoingConcernOutcome, Read, Read | None]:
    existing = [f for f in found if f.kind == "existing"]
    alleviated = [f for f in found if f.kind == "alleviated"]
    if existing:
        auditor = [f for f in existing if f.said_by == "auditor_report"]
        return "existing", _first(auditor or existing), alleviated[0] if alleviated else None
    for outcome in MENTIONS:
        of_kind = [f for f in found if f.kind == outcome]
        if of_kind:
            return outcome, _first(of_kind), None
    return "no_doubt", found[0], None


def read_going_concern(
    body: bytes,
    document_name: str,
    *,
    cik: Cik,
    accession: AccessionNumber,
    own_period: date | None,
) -> GoingConcernReading:
    """What the document states about the company's going concern, with its quote."""

    def reading(
        outcome: GoingConcernOutcome | None,
        said_by: SaidBy | None,
        why: PassageUnread | None,
        quotes: tuple[PassageLocator | None, PassageLocator | None] = (None, None),
    ) -> GoingConcernReading:
        return GoingConcernReading(
            cik=cik,
            accession_no=accession,
            document_name=document_name,
            text_rules=TEXT_RULES,
            reading_rules=w.READING_RULES,
            outcome=outcome,
            said_by=said_by,
            not_read=why,
            quote=quotes[0],
            alleviation=quotes[1],
        )

    if not document_name.casefold().endswith(nw.SUFFIXES):
        return reading(None, None, "not_text")
    read = read_passages(body, pw.GOING_CONCERN_ANCHORS)
    if isinstance(read, str):
        return reading(None, None, read)
    found = read_sentences(read, own_period)
    if not found:
        return reading(None, None, "no_phrase")
    outcome, chosen, beside = _decide(found)
    where = Where(cik, accession, document_name)

    def quote(item: Read) -> PassageLocator | None:
        return passage_quote(
            item.passage, item.sentence, item.phrase, where, w.GOING_CONCERN_SECTION
        )

    first = quote(chosen)
    if first is None:
        return reading(None, None, "no_phrase")
    return reading(
        outcome, chosen.said_by, None, (first, None if beside is None else quote(beside))
    )

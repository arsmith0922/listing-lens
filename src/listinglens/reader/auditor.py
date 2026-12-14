from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Literal, NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import AuditorOutcome, AuditorReading, EndedBy, PassageUnread
from listinglens.reader import auditor_words as w
from listinglens.reader import notice_words as nw
from listinglens.reader import passage_words as pw
from listinglens.reader.normalize import TEXT_RULES, Span
from listinglens.reader.passage_text import Passage, is_heading, passage_quote, read_passages
from listinglens.reader.quotes import Where

# One document the auditor-change search matched, read (D87): whether it reports that the
# company's auditor was dismissed, resigned or declined to stand, or was replaced, by fixed rules
# and no model, read in its passages around the auditor anchor. Pure and total. Precedence: an
# exhibit other than the cover or a release never announces; an outgoing auditor's letter in any
# exhibit never decides (R3); then a change, a ratification (ruling 4), a retelling, a conditional
# change, and else no change. Who ended the engagement is read from the deciding sentence alone.
Role = Literal["cover", "release", "other"]
Kind = Literal["change", "ratification", "retelling", "conditional", "named"]


class Found(NamedTuple):
    kind: Kind
    passage: Passage
    sentence: Span
    phrase: Span  # the decisive word, in the passage's text
    ended_by: EndedBy
    ended: bool  # it says who ended the engagement


def _event_date(sentence: str) -> date | None:
    """The first date written "on Month D, YYYY", or None; a date that cannot be is None."""
    for found in nw.DATE.finditer(sentence):
        if nw.ON_BEFORE.search(sentence[: found.start()]):
            month = nw.MONTHS.index(found.group(1)) + 1
            try:
                return date(int(found.group(3)), month, int(found.group(2)))
            except ValueError:
                return None
    return None


def _retold(sentence: str, filed: date) -> bool:
    told = _event_date(sentence)
    days = None if told is None else (filed - told).days
    return nw.OPENER.match(sentence) is not None or (days or 0) > w.AUDITOR_RETELLING_DAYS


def _ended_by(sentence: str) -> EndedBy:
    """dismissed or resigned when only that group is in the sentence, else not_stated."""
    dismissed = w.DISMISSED.search(sentence) is not None
    resigned = w.RESIGNED.search(sentence) is not None
    if dismissed and not resigned:
        return "dismissed"
    if resigned and not dismissed:
        return "resigned"
    return "not_stated"


def _conditional(before: str) -> bool:
    return nw.MARKER.search(before) is not None or nw.MAY.search(before) is not None


def _found(passage: Passage, span: Span, filed: date) -> Found | None:
    """The sentence as read, when it names an auditor."""
    sentence = passage.text[span[0] : span[1]]
    named = w.AUDITOR.search(sentence)
    if named is None:
        return None
    ends = [m for p in (w.DISMISSED, w.RESIGNED) for m in p.finditer(sentence)]
    replaced, ratified = w.REPLACED.search(sentence), w.RATIFIED.search(sentence)
    decisive = min(ends, key=lambda m: m.start()) if ends else replaced
    kind: Kind
    if decisive is None or (not ends and ratified is not None):
        kind, decisive = ("named", named) if ratified is None else ("ratification", ratified)
    elif _retold(sentence, filed):
        kind = "retelling"
    elif _conditional(sentence[: decisive.start()]):
        kind = "conditional"
    else:
        kind = "change"
    phrase = (span[0] + decisive.start(), span[0] + decisive.end())
    return Found(kind, passage, span, phrase, _ended_by(sentence), bool(ends))


def _first(found: Sequence[Found]) -> Found:
    """The first that ends a sentence, else the first."""
    ended = [f for f in found if nw.ENDS_SENTENCE.search(f.passage.text, *f.sentence)]
    return (ended or list(found))[0]


def _letter(passages: Sequence[Passage]) -> Found | None:
    for passage in passages:
        for span in passage.sentences:
            hit = w.LETTER.search(passage.text, span[0], span[1])
            if hit is not None and not is_heading(passage.text, span):
                phrase = (hit.start(), hit.end())
                return Found("named", passage, span, phrase, "not_stated", False)
    return None


def _decide(found: Sequence[Found], letter: Found | None) -> tuple[AuditorOutcome, Found]:
    if letter is not None:
        return "letter", letter
    changes = [f for f in found if f.kind == "change"]
    if changes:
        return "change", _first([f for f in changes if f.ended] or changes)
    for kind in ("ratification", "retelling", "conditional"):
        of_kind = [f for f in found if f.kind == kind]
        if of_kind:
            return kind, _first(of_kind)
    return "no_change", found[0]


def read_auditor_change(
    body: bytes,
    document_name: str,
    *,
    cik: Cik,
    accession: AccessionNumber,
    filed: date,
    role: Role,
) -> AuditorReading:
    """What the document reports about the company's auditor, with its quote."""

    def unread(why: PassageUnread) -> AuditorReading:
        return AuditorReading(
            cik=cik,
            accession_no=accession,
            document_name=document_name,
            text_rules=TEXT_RULES,
            reading_rules=w.READING_RULES,
            outcome=None,
            ended_by=None,
            not_read=why,
            quote=None,
        )

    if not document_name.casefold().endswith(nw.SUFFIXES):
        return unread("not_text")
    read = read_passages(body, pw.AUDITOR_ANCHORS)
    if isinstance(read, str):
        return unread(read)
    found = [
        item
        for passage in read
        for span in passage.sentences
        if not is_heading(passage.text, span) and (item := _found(passage, span, filed))
    ]
    letter = _letter(read) if role != "cover" else None
    first = found[0] if found else letter
    if first is None:
        return unread("no_phrase")
    outcome: AuditorOutcome
    outcome, chosen = ("not_announcing", first) if role == "other" else _decide(found, letter)
    where = Where(cik, accession, document_name)
    quote = passage_quote(chosen.passage, chosen.sentence, chosen.phrase, where, w.AUDITOR_SECTION)
    if quote is None:
        return unread("no_phrase")
    return AuditorReading(
        cik=cik,
        accession_no=accession,
        document_name=document_name,
        text_rules=TEXT_RULES,
        reading_rules=w.READING_RULES,
        outcome=outcome,
        ended_by=chosen.ended_by if outcome == "change" else None,
        not_read=None,
        quote=quote,
    )

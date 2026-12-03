from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from typing import Final, NamedTuple

from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.search import FullTextHit
from listinglens.flags.forms import FOREIGN_CURRENT, NOTICE_PHRASES, PRESS_RELEASE
from listinglens.routes import events as ev

# Which of a foreign issuer's 6-Ks are read for exchange notices (D84), pure, as removal_to_check
# names the Form 25s to read (D81). One full-text search per call asks for the 16 phrases in the
# company's 6-Ks over its whole record, with no date: the cutoff is applied here, against the
# company's own record, so a hit counts only as one of its 6-K rows on or before the cutoff. One
# document is read per filing, newest filing first, up to the limit. The recorder and the service
# step call these same functions, so what is recorded is what the tool asks for.
NOTICE_WINDOW: Final = 300  # three of EFTS's pages of 100 hits
NOTICE_LIMIT: Final = 20  # documents read per call; the rest are limit_reached
_PRESS_RELEASE: Final = re.compile(rf"{re.escape(PRESS_RELEASE)}(?:\..+)?")
_DIGITS: Final = re.compile(r"\d+")


class NoticeQuery(NamedTuple):
    """What the search asks EFTS for: the phrases, the form, the company and the hit window."""

    query: str
    forms: frozenset[str]
    ciks: tuple[Cik, ...]
    window: int


class NoticeToRead(NamedTuple):
    filing: FilingRef  # the company's 6-K row
    document: FullTextHit  # the one of its matched documents that is read
    announces: bool  # a press release or the cover; any other exhibit is never read as a notice


class NoticePlan(NamedTuple):
    to_read: tuple[NoticeToRead, ...]  # newest first, at most the limit
    limit_reached: tuple[FilingRef, ...]  # newest first, matched but past the limit
    # Hits the record does not hold, dated on or before the cutoff, in the order found: never read.
    # A hit the record holds but cannot read, or one dated after the cutoff, is dropped unlisted.
    not_in_record: tuple[AccessionNumber, ...]


def notice_query(cik: Cik) -> NoticeQuery:
    phrases = " OR ".join(f'"{phrase}"' for phrase in NOTICE_PHRASES)
    return NoticeQuery(phrases, frozenset({FOREIGN_CURRENT}), (cik,), NOTICE_WINDOW)


def search_needed(record: IssuerRecord, cutoff: date) -> bool:
    """Whether the record holds a 6-K on or before the cutoff; a company that files none is never
    searched."""
    return any(ref.form_type == FOREIGN_CURRENT for ref in ev.counted(record, cutoff))


def _class(hit: FullTextHit) -> int:
    """0 for a press release (EX-99, EX-99.1, EX-99.1A), 1 for the 6-K's cover, 2 for any other
    exhibit, such as a contract."""
    if _PRESS_RELEASE.fullmatch(hit.file_type):
        return 0
    return 1 if hit.file_type == FOREIGN_CURRENT else 2


def announces(hit: FullTextHit) -> bool:
    """Whether the document can announce an exchange notice: only a press release or the cover
    can, so a contract's representation about the exchange is never read as one."""
    return _class(hit) < 2


def _rank(hit: FullTextHit) -> tuple[int, tuple[int, ...], str]:
    """By class, then the exhibit's number compared part by part as integers (EX-4.1 before
    EX-10.1, EX-99.2 before EX-99.10), then the document name, so EFTS's order, which is by
    relevance and changes from call to call, never decides."""
    numbers = tuple(int(part) for part in _DIGITS.findall(hit.file_type))
    return _class(hit), numbers, hit.document_name


def chosen_document(hits: Sequence[FullTextHit]) -> FullTextHit:
    """The one document of a filing that is read, of those the search matched."""
    return min(hits, key=_rank)


def notice_plan(
    record: IssuerRecord,
    hits: Sequence[FullTextHit],
    cutoff: date,
    limit: int = NOTICE_LIMIT,
) -> NoticePlan:
    """Each filing the search matched that is a 6-K row of the company's own record on or before
    the cutoff, newest first, with its chosen document, the first limit of them to read and the
    rest limit_reached; and each accession the record does not hold whose hit is dated on or
    before the cutoff, never read (another company's filing, or one the record does not show).
    Nothing after the cutoff is ever listed, so a result as of a past date never shows that a later
    filing exists: a hit the record holds as anything but a 6-K on or before the cutoff (a 6-K/A,
    which is never read, or a later filing) is dropped, and so is an unheld hit dated after it."""
    held = {ref.accession_no.dashed: ref for ref in record.filings}
    grouped: dict[str, list[FullTextHit]] = {}
    for hit in hits:
        grouped.setdefault(hit.accession.dashed, []).append(hit)
    readable = [
        held[key]
        for key in grouped
        if key in held and held[key].form_type == FOREIGN_CURRENT and held[key].filed_date <= cutoff
    ]
    matched = sorted(readable, key=ev.order, reverse=True)
    picked = [chosen_document(grouped[ref.accession_no.dashed]) for ref in matched]
    chosen = tuple(
        NoticeToRead(ref, hit, announces(hit)) for ref, hit in zip(matched, picked, strict=True)
    )
    outside = tuple(
        found[0].accession
        for key, found in grouped.items()
        if key not in held and found[0].file_date <= cutoff
    )
    return NoticePlan(chosen[:limit], tuple(read.filing for read in chosen[limit:]), outside)

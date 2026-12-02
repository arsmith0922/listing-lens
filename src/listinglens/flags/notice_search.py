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
_NUMBERED: Final = re.compile(rf"{re.escape(PRESS_RELEASE)}(?:\.(\d+))?")


class NoticeQuery(NamedTuple):
    """What the search asks EFTS for: the phrases, the form, the company and the hit window."""

    query: str
    forms: frozenset[str]
    ciks: tuple[Cik, ...]
    window: int


class NoticeToRead(NamedTuple):
    filing: FilingRef  # the company's 6-K row
    document: FullTextHit  # the one of its matched documents that is read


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


def _rank(hit: FullTextHit) -> tuple[int, int]:
    """A press release exhibit first, by its number; then the 6-K's cover; then any other
    exhibit, such as a contract."""
    numbered = _NUMBERED.fullmatch(hit.file_type)
    if numbered is not None:
        return 0, int(numbered.group(1) or 0)
    return (1, 0) if hit.file_type == FOREIGN_CURRENT else (2, 0)


def chosen_document(hits: Sequence[FullTextHit]) -> FullTextHit:
    """The one document of a filing that is read, of those the search matched: ties keep the
    order the search gave."""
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
    chosen = tuple(
        NoticeToRead(ref, chosen_document(grouped[ref.accession_no.dashed])) for ref in matched
    )
    outside = tuple(
        found[0].accession
        for key, found in grouped.items()
        if key not in held and found[0].file_date <= cutoff
    )
    return NoticePlan(chosen[:limit], tuple(read.filing for read in chosen[limit:]), outside)

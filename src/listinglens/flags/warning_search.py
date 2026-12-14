from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from datetime import date
from typing import Final, Literal, NamedTuple

from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.search import FullTextHit
from listinglens.flags.forms import (
    ANNUAL,
    AUDITOR_LETTER,
    AUDITOR_PHRASES,
    FOREIGN_CURRENT,
    GOING_CONCERN_PHRASES,
    PRESS_RELEASE,
)
from listinglens.flags.notice_search import NoticeQuery
from listinglens.routes import events as ev

# Which documents are read for auditor changes and going-concern doubt (D87), pure, as
# notice_search.py names the 6-Ks read for exchange notices (D84), whose search and limit these
# never touch. Each search asks EFTS once per call over the company's whole record, with no date:
# the cutoff is applied here against the company's own record. One document per filing is read,
# newest filing first, up to each limit; the rest are limit_reached. The recorder and the tool
# call these same functions, so what is recorded is what the tool asks for.
WARNING_WINDOW: Final = 300  # three of EFTS's pages of 100 hits, as D84's
AUDITOR_LIMIT: Final = 10  # 6-Ks read per call for an auditor change
SIX_K_LIMIT: Final = 6  # 6-Ks read per call for going-concern doubt
ANNUAL_LIMIT: Final = 3  # annual reports read per call for going-concern doubt
GOING_CONCERN_FORMS: Final = ANNUAL | {FOREIGN_CURRENT}
_PRESS_RELEASE: Final = re.compile(rf"{re.escape(PRESS_RELEASE)}(?:\..+)?")
_LETTER: Final = re.compile(rf"{re.escape(AUDITOR_LETTER)}(?:\..+)?")
_DIGITS: Final = re.compile(r"\d+")
_ANNUAL: Final = "annual"  # the group every annual form shares one limit in
# Each group's limit, in documents fetched (D87 commit 3, ruling 1): a document that fails to
# fetch counts too.
AUDITOR_LIMITS: Final = {FOREIGN_CURRENT: AUDITOR_LIMIT}
GOING_CONCERN_LIMITS: Final = {FOREIGN_CURRENT: SIX_K_LIMIT, _ANNUAL: ANNUAL_LIMIT}
_AUDITOR_GROUPS: Final = {FOREIGN_CURRENT: FOREIGN_CURRENT}
_CONCERN_GROUPS: Final = {FOREIGN_CURRENT: FOREIGN_CURRENT} | dict.fromkeys(ANNUAL, _ANNUAL)
Role = Literal["cover", "release", "other"]


class WarningToRead(NamedTuple):
    filing: FilingRef  # the company's record row
    document: str | None  # the document read, or None when only a letter matched and no cover
    file_type: str  # the document's type, as the search gave it, or the row's form for its cover
    decides: bool  # whether this document may decide; an auditor change needs the cover or EX-99
    letter: str | None  # an auditor-change filing's matched EX-16 letter, shown and never read


class WarningPlan(NamedTuple):
    to_read: tuple[WarningToRead, ...]  # newest first, at most the limits
    limit_reached: tuple[FilingRef, ...]  # newest first, matched but past a limit
    # Hits the record does not hold, dated on or before the cutoff, in the order found: never read.
    not_in_record: tuple[AccessionNumber, ...]


class WarningDocument(NamedTuple):
    name: str
    role: Role  # the filing's own document, a press release (EX-99, EX-99.n), or another exhibit


class WarningFiling(NamedTuple):
    """One matched filing as the tool reads it (D87 commit 3, ruling 1): the limit it counts
    against, its documents in the order read, each fetched only once every one before it read
    without deciding, and its matched EX-16 letter, shown and never read."""

    filing: FilingRef
    group: str  # FOREIGN_CURRENT, or one group for every annual form
    documents: tuple[WarningDocument, ...]
    letter: str | None


def _quoted(phrases: Sequence[str], joiner: str) -> str:
    return joiner.join(f'"{phrase}"' for phrase in phrases)


def auditor_query(cik: Cik) -> NoticeQuery:
    query = _quoted(AUDITOR_PHRASES, " OR ")
    return NoticeQuery(query, frozenset({FOREIGN_CURRENT}), (cik,), WARNING_WINDOW)


def going_concern_query(cik: Cik) -> NoticeQuery:
    query = _quoted(GOING_CONCERN_PHRASES, " ")
    return NoticeQuery(query, GOING_CONCERN_FORMS, (cik,), WARNING_WINDOW)


def auditor_search_needed(record: IssuerRecord, cutoff: date) -> bool:
    """Whether the record holds a 6-K on or before the cutoff."""
    return any(ref.form_type == FOREIGN_CURRENT for ref in ev.counted(record, cutoff))


def going_concern_search_needed(record: IssuerRecord, cutoff: date) -> bool:
    """Whether the record holds a 6-K or an annual report on or before the cutoff."""
    return any(ref.form_type in GOING_CONCERN_FORMS for ref in ev.counted(record, cutoff))


def _numbers(hit: FullTextHit) -> tuple[int, ...]:
    return tuple(int(part) for part in _DIGITS.findall(hit.file_type))


def is_letter(hit: FullTextHit) -> bool:
    return _LETTER.fullmatch(hit.file_type) is not None


def _kind(row: FilingRef, hit: FullTextHit, release_first: bool) -> int:
    """0 and 1 for the row's own document and a press release (EX-99, EX-99.n), in the order
    asked, and 2 for any other exhibit."""
    own = hit.file_type == row.form_type
    release = _PRESS_RELEASE.fullmatch(hit.file_type) is not None
    if own or release:
        return int(own == release_first)
    return 2


def _auditor_rank(row: FilingRef, hit: FullTextHit) -> tuple[int, tuple[int, ...], str]:
    """The cover, then a press release, then any other exhibit, each by its exhibit number part by
    part as integers, then by name, so EFTS's order never decides (D84)."""
    return _kind(row, hit, release_first=False), _numbers(hit), hit.document_name


def _concern_rank(row: FilingRef, hit: FullTextHit) -> tuple[int, tuple[int, ...], str]:
    """A 6-K's press release or financial statements before its cover, and an annual report's main
    document first; then any other exhibit."""
    release_first = row.form_type == FOREIGN_CURRENT
    return _kind(row, hit, release_first), _numbers(hit), hit.document_name


def _auditor_read(row: FilingRef, hits: Sequence[FullTextHit]) -> WarningToRead:
    """The one document read: never the letter, which is shown beside it. A filing only its letter
    matched reads its cover, the row's own document."""
    letters = sorted(hit.document_name for hit in hits if is_letter(hit))
    others = [hit for hit in hits if not is_letter(hit)]
    letter = letters[0] if letters else None
    if not others:
        return WarningToRead(row, row.primary_document, row.form_type, True, letter)
    hit = min(others, key=lambda found: _auditor_rank(row, found))
    decides = _auditor_rank(row, hit)[0] < 2
    return WarningToRead(row, hit.document_name, hit.file_type, decides, letter)


def _concern_read(row: FilingRef, hits: Sequence[FullTextHit]) -> WarningToRead:
    hit = min(hits, key=lambda found: _concern_rank(row, found))
    return WarningToRead(row, hit.document_name, hit.file_type, True, None)


def _matched(
    record: IssuerRecord, hits: Sequence[FullTextHit], cutoff: date, groups: dict[str, str]
) -> tuple[list[tuple[FilingRef, list[FullTextHit]]], tuple[AccessionNumber, ...]]:
    """Each matched filing that is a row of the record on or before the cutoff in one of the forms
    groups names, newest first, with its hits; and each hit the record does not hold, dated on or
    before the cutoff. A hit the record holds as another form, or one after the cutoff, is dropped
    unlisted (D84)."""
    held = {ref.accession_no.dashed: ref for ref in record.filings}
    grouped: dict[str, list[FullTextHit]] = {}
    for hit in hits:
        grouped.setdefault(hit.accession.dashed, []).append(hit)
    rows = [
        held[key]
        for key in grouped
        if key in held and held[key].form_type in groups and held[key].filed_date <= cutoff
    ]
    outside = tuple(
        found[0].accession
        for key, found in grouped.items()
        if key not in held and found[0].file_date <= cutoff
    )
    newest = sorted(rows, key=ev.order, reverse=True)
    return [(row, grouped[row.accession_no.dashed]) for row in newest], outside


def _plan(
    record: IssuerRecord,
    hits: Sequence[FullTextHit],
    cutoff: date,
    groups: dict[str, str],
    limits: dict[str, int],
    read: Callable[[FilingRef, Sequence[FullTextHit]], WarningToRead],
) -> WarningPlan:
    """The matched filings, newest first, with the first of each group's limit read, one document
    each, and the rest limit_reached: what the recorder records (D87 commit 1)."""
    rows, outside = _matched(record, hits, cutoff, groups)
    chosen: list[WarningToRead] = []
    past: list[FilingRef] = []
    taken = dict.fromkeys(limits, 0)
    for row, found in rows:
        group = groups[row.form_type]
        if taken[group] < limits[group]:
            taken[group] += 1
            chosen.append(read(row, found))
        else:
            past.append(row)
    return WarningPlan(tuple(chosen), tuple(past), outside)


def auditor_plan(
    record: IssuerRecord, hits: Sequence[FullTextHit], cutoff: date, limit: int = AUDITOR_LIMIT
) -> WarningPlan:
    groups = {FOREIGN_CURRENT: FOREIGN_CURRENT}
    return _plan(record, hits, cutoff, groups, {FOREIGN_CURRENT: limit}, _auditor_read)


def going_concern_plan(
    record: IssuerRecord,
    hits: Sequence[FullTextHit],
    cutoff: date,
    six_k_limit: int = SIX_K_LIMIT,
    annual_limit: int = ANNUAL_LIMIT,
) -> WarningPlan:
    """The 6-Ks and the annual reports, of every annual form together, are limited apart, and read
    newest first together."""
    groups = {FOREIGN_CURRENT: FOREIGN_CURRENT} | dict.fromkeys(ANNUAL, _ANNUAL)
    limits = {FOREIGN_CURRENT: six_k_limit, _ANNUAL: annual_limit}
    return _plan(record, hits, cutoff, groups, limits, _concern_read)


def _role(row: FilingRef, hit: FullTextHit) -> Role:
    if hit.file_type == row.form_type:
        return "cover"
    return "release" if _PRESS_RELEASE.fullmatch(hit.file_type) is not None else "other"


def _once(row: FilingRef, ranked: Sequence[FullTextHit]) -> tuple[WarningDocument, ...]:
    """Each document once, at its first rank: two hits on one document fetch it once."""
    names = {hit.document_name: _role(row, hit) for hit in reversed(ranked)}
    return tuple(
        WarningDocument(name, names[name])
        for name in dict.fromkeys(hit.document_name for hit in ranked)
    )


def _auditor_documents(
    row: FilingRef, hits: Sequence[FullTextHit]
) -> tuple[tuple[WarningDocument, ...], str | None]:
    """The cover and the press releases, in rank order; an exhibit that is neither can never
    decide, so it is read only when it ranks first, alone. Never the letter: a filing only its
    letter matched reads its cover, the row's own document, when the record names one."""
    letters = sorted(hit.document_name for hit in hits if is_letter(hit))
    letter = letters[0] if letters else None
    others = sorted(
        (hit for hit in hits if not is_letter(hit)), key=lambda h: _auditor_rank(row, h)
    )
    if not others:
        named = row.primary_document
        return (() if named is None else (WarningDocument(named, "cover"),)), letter
    deciding = [hit for hit in others if _role(row, hit) != "other"]
    return _once(row, deciding or others[:1]), letter


def _concern_documents(
    row: FilingRef, hits: Sequence[FullTextHit]
) -> tuple[tuple[WarningDocument, ...], str | None]:
    """Every matched document in rank order: any of them may decide."""
    return _once(row, sorted(hits, key=lambda h: _concern_rank(row, h))), None


def _filings(
    record: IssuerRecord,
    hits: Sequence[FullTextHit],
    cutoff: date,
    groups: dict[str, str],
    documents: Callable[
        [FilingRef, Sequence[FullTextHit]], tuple[tuple[WarningDocument, ...], str | None]
    ],
) -> tuple[tuple[WarningFiling, ...], tuple[AccessionNumber, ...]]:
    rows, outside = _matched(record, hits, cutoff, groups)
    filings = []
    for row, found in rows:
        ordered, letter = documents(row, found)
        filings.append(WarningFiling(row, groups[row.form_type], ordered, letter))
    return tuple(filings), outside


def auditor_filings(
    record: IssuerRecord, hits: Sequence[FullTextHit], cutoff: date
) -> tuple[tuple[WarningFiling, ...], tuple[AccessionNumber, ...]]:
    """Every matched 6-K on or before the cutoff, newest first, with its documents in the order
    the tool reads them, and the hits the record does not hold. The limits apply as each is read."""
    return _filings(record, hits, cutoff, _AUDITOR_GROUPS, _auditor_documents)


def going_concern_filings(
    record: IssuerRecord, hits: Sequence[FullTextHit], cutoff: date
) -> tuple[tuple[WarningFiling, ...], tuple[AccessionNumber, ...]]:
    """Every matched 6-K and annual report on or before the cutoff, newest first together."""
    return _filings(record, hits, cutoff, _CONCERN_GROUPS, _concern_documents)

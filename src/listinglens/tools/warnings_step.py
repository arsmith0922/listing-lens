from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import NamedTuple

from listinglens.core.errors import IngestionError
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.search import FullTextHit
from listinglens.domain.warning import (
    AuditorReading,
    GoingConcernReading,
    filing_auditor,
    filing_going_concern,
)
from listinglens.flags import warning_search as ws
from listinglens.flags.forms import ANNUAL
from listinglens.flags.notice_search import NoticeQuery
from listinglens.ingestion.service import IngestionService
from listinglens.reader.auditor import read_auditor_change
from listinglens.reader.going_concern import read_going_concern
from listinglens.tools.models_route import LookupStatus
from listinglens.tools.project_route import LOOKUP_FAILURES

# list_red_flags' auditor-change and going-concern steps (D87), for the company only: when the
# record needs the search, one full-text search, then each matched filing, newest first, its
# documents in a fixed order, each fetched by its name and read by fixed rules, the next only when
# every one before it read without deciding (ruling 1). Every document fetched counts against its
# group's limit, whether it reads or fails; a filing a limit stops before it decides keeps its
# first read document's reading, and its unfetched documents and every later filing's in that
# group are limit_reached. A failed document is listed, and the filing reads on. The recorder and
# the tool call the same search functions (flags/warning_search.py), so what was recorded is what
# the tool asks for. A search that fails with one of the seven kinds gives no readings; any other
# error is not caught (D80).


class Fetched[R](NamedTuple):
    """One document fetched: its filing, its name, and its reading or its failure."""

    row: FilingRef
    document: str
    reading: R | None = None
    error: IngestionError | None = None


class FilingRead[R](NamedTuple):
    """One filing read to its one reading, with its matched EX-16 letter, never read."""

    row: FilingRef
    reading: R
    letter: str | None


class WarningStep[R](NamedTuple):
    """What a step did: whether it searched, the failure when the search failed, whether the search
    filled its window, every document fetched in order, each filing read, newest first, how many
    documents the search matched and may read, how many were left after their filing decided,
    the documents past the limit, newest first, and the hits the record does not hold."""

    status: LookupStatus
    error: IngestionError | None = None
    truncated: bool = False
    fetched: tuple[Fetched[R], ...] = ()
    filings: tuple[FilingRead[R], ...] = ()
    matched: int = 0
    after_decision: int = 0
    limit_reached: tuple[tuple[FilingRef, str], ...] = ()
    not_in_record: tuple[AccessionNumber, ...] = ()

    def readings(self) -> list[R]:
        """Each filing's one reading, newest first, for the flags layer."""
        return [found.reading for found in self.filings]


AuditorStep = WarningStep[AuditorReading]
ConcernStep = WarningStep[GoingConcernReading]
Found = tuple[tuple[ws.WarningFiling, ...], tuple[AccessionNumber, ...]]


class Search[R](NamedTuple):
    needed: Callable[[IssuerRecord, date], bool]
    query: Callable[[Cik], NoticeQuery]
    filings: Callable[[IssuerRecord, Sequence[FullTextHit], date], Found]
    limits: Mapping[str, int]
    read: Callable[[bytes, str, Cik, FilingRef, ws.Role], R]
    decides: Callable[[R], bool]
    decide: Callable[[Sequence[R]], R]


def _read_auditor(
    body: bytes, name: str, cik: Cik, row: FilingRef, role: ws.Role
) -> AuditorReading:
    return read_auditor_change(
        body, name, cik=cik, accession=row.accession_no, filed=row.filed_date, role=role
    )


def _read_concern(
    body: bytes, name: str, cik: Cik, row: FilingRef, role: ws.Role
) -> GoingConcernReading:
    """An annual report's own period is its record's report date; a 6-K has none (D87)."""
    own = row.report_date if row.form_type in ANNUAL else None
    return read_going_concern(body, name, cik=cik, accession=row.accession_no, own_period=own)


def _changed(reading: AuditorReading) -> bool:
    return reading.outcome == "change"


def _doubted(reading: GoingConcernReading) -> bool:
    return reading.outcome == "existing"


AUDITOR: Search[AuditorReading] = Search(
    ws.auditor_search_needed,
    ws.auditor_query,
    ws.auditor_filings,
    ws.AUDITOR_LIMITS,
    _read_auditor,
    _changed,
    filing_auditor,
)
GOING_CONCERN: Search[GoingConcernReading] = Search(
    ws.going_concern_search_needed,
    ws.going_concern_query,
    ws.going_concern_filings,
    ws.GOING_CONCERN_LIMITS,
    _read_concern,
    _doubted,
    filing_going_concern,
)


def _fetch[R](
    ingestion: IngestionService,
    company: ResolvedCompany,
    row: FilingRef,
    document: ws.WarningDocument,
    search: Search[R],
) -> Fetched[R]:
    """One document, fetched by the name the search gave and read; a name that is not an HTML or
    text document is fetched too, and the reader says not_text."""
    try:
        raw = ingestion.primary_document(company, row.accession_no, document.name)
    except LOOKUP_FAILURES as error:
        return Fetched(row, document.name, error=error)
    found = search.read(raw.content, raw.document_name, company.cik, row, document.role)
    return Fetched(row, raw.document_name, found)


def warning_step[R](
    ingestion: IngestionService,
    company: ResolvedCompany,
    record: IssuerRecord,
    today: date,
    search: Search[R],
) -> WarningStep[R]:
    if not search.needed(record, today):
        return WarningStep("not_needed")
    query = search.query(record.cik)
    try:
        found = ingestion.search_documents(
            query.query, forms=query.forms, ciks=query.ciks, window=query.window
        )
    except LOOKUP_FAILURES as error:
        return WarningStep("unavailable", error=error)
    filings, outside = search.filings(record, found.hits, today)
    taken = dict.fromkeys(search.limits, 0)
    fetched: list[Fetched[R]] = []
    reads: list[FilingRead[R]] = []
    past: list[tuple[FilingRef, str]] = []
    after = 0
    for item in filings:
        readings: list[R] = []
        for index, document in enumerate(item.documents):
            if taken[item.group] >= search.limits[item.group]:
                past += [(item.filing, rest.name) for rest in item.documents[index:]]
                break
            taken[item.group] += 1
            got = _fetch(ingestion, company, item.filing, document, search)
            fetched.append(got)
            if got.reading is None:
                continue
            readings.append(got.reading)
            if search.decides(got.reading):
                after += len(item.documents) - index - 1
                break
        if readings:
            reads.append(FilingRead(item.filing, search.decide(readings), item.letter))
    return WarningStep(
        "read",
        truncated=found.truncated,
        fetched=tuple(fetched),
        filings=tuple(reads),
        matched=sum(len(item.documents) for item in filings),
        after_decision=after,
        limit_reached=tuple(past),
        not_in_record=outside,
    )


def auditor_step(
    ingestion: IngestionService, company: ResolvedCompany, record: IssuerRecord, today: date
) -> AuditorStep:
    return warning_step(ingestion, company, record, today, AUDITOR)


def going_concern_step(
    ingestion: IngestionService, company: ResolvedCompany, record: IssuerRecord, today: date
) -> ConcernStep:
    return warning_step(ingestion, company, record, today, GOING_CONCERN)

"""The flags layer with the 6-K notice readings (D84), for tests: each recorded company's readings
are what read_notice gives for the documents notice_plan chooses over its recorded search and
record, as the tool will read them, beside its recorded Form 25 reading when that is on or before
the cutoff, as D82's recorded() passes it. CNFinance's and DDC's records are read from their own
recordings. Hand-built notice readings serve the matches, the edges and the refusals."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date

from listinglens.domain.citation import TextLocator
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.notice import NoticeOutcome, NoticeReading, NoticeUnread
from listinglens.domain.removal import RemovalReading
from listinglens.flags.build import red_flags
from listinglens.flags.forms import NOTICE_PHRASES
from listinglens.flags.models import RedFlags
from listinglens.flags.notice_search import NoticeToRead, notice_plan, search_needed
from listinglens.ingestion.endpoints import submissions_url
from listinglens.ingestion.payloads.search import SearchResponse
from listinglens.ingestion.search_hits import project_hits
from listinglens.issuer.build import build_issuer_structure
from listinglens.reader.notices import read_notice
from tests.conftest import EDGAR_FIXTURES_DIR, RepositoryFactory
from tests.issuer_support import record_of
from tests.routes_records import FORM25, hand, reading_of
from tests.routes_support import HAND

D = date.fromisoformat
NEW = {"cnfinance": 1733868, "ddc": 1808110}  # recorded with the notices (D84), not in RECORDED
_READ: dict[tuple[str, str], tuple[NoticeReading, ...]] = {}


def record_for(factory: RepositoryFactory, stem: str) -> IssuerRecord:
    """A recorded company's record, read by the real repository over its recorded routes."""
    if stem not in NEW:
        return record_of(factory, stem)
    cik = Cik.parse(NEW[stem])
    body = (EDGAR_FIXTURES_DIR / f"submissions_{stem}.json").read_bytes()
    repository, _ = factory({submissions_url(cik): body})
    return repository.issuer_record(
        ResolvedCompany(cik=cik, issuer_name=stem, ref=CompanyRef(cik=cik))
    )


def _read(stem: str, record: IssuerRecord, item: NoticeToRead) -> NoticeReading:
    filing, name = item.filing, item.document.document_name
    body = (EDGAR_FIXTURES_DIR / f"notice_{stem}_{filing.accession_no.dashed}_{name}").read_bytes()
    return read_notice(
        body,
        name,
        cik=record.cik,
        accession=filing.accession_no,
        filed=filing.filed_date,
        phrases=NOTICE_PHRASES,
        announces=item.announces,
    )


def notice_readings(record: IssuerRecord, stem: str, cutoff: str) -> tuple[NoticeReading, ...]:
    """What read_notice gives for each document notice_plan chooses, newest first; none for a
    company with no 6-K by the cutoff, which is never searched."""
    key = (stem, cutoff)
    if key not in _READ:
        day = D(cutoff)
        readings: tuple[NoticeReading, ...] = ()
        if search_needed(record, day):
            raw = json.loads((EDGAR_FIXTURES_DIR / f"efts_notices_{stem}.json").read_bytes())
            hits = project_hits(SearchResponse.parse(raw, "efts").hits.hits, "efts")
            plan = notice_plan(record, hits, day)
            readings = tuple(_read(stem, record, item) for item in plan.to_read)
        _READ[key] = readings
    return _READ[key]


def flags_with(
    record: IssuerRecord,
    cutoff: str,
    readings: Sequence[RemovalReading] = (),
    notices: Sequence[NoticeReading] = (),
) -> RedFlags:
    day = D(cutoff)
    return red_flags(record, build_issuer_structure(record, day), day, readings, notices)


def noticed(factory: RepositoryFactory, stem: str, cutoff: str) -> RedFlags:
    """A recorded company's flags with its notice readings and, as recorded() gives it, its
    recorded Form 25 reading when that Form 25 is on or before the cutoff."""
    record = record_for(factory, stem)
    readings = []
    if stem in FORM25:
        reading = reading_of(stem)
        filed = next(r.filed_date for r in record.filings if r.accession_no == reading.accession_no)
        readings = [reading] if filed <= D(cutoff) else []
    return flags_with(record, cutoff, readings, notice_readings(record, stem, cutoff))


def hand_notice(
    filing: FilingRef | AccessionNumber,
    outcome: NoticeOutcome | None,
    unread: NoticeUnread | None = None,
    cik: Cik = HAND,
) -> NoticeReading:
    """A hand-built reading of a 6-K: the outcome given with a quote, or the reason it was not
    read with none."""
    accession = filing if isinstance(filing, AccessionNumber) else filing.accession_no
    quote = TextLocator(
        cik=cik,
        accession_no=accession,
        document_name="ex99.htm",
        section_label="Exchange notice",
        anchor_text="the Company is not in compliance",
        char_start=10,
        char_end=42,
    )
    return NoticeReading(
        cik=cik,
        accession_no=accession,
        document_name="ex99.htm",
        text_rules="1",
        reading_rules="1",
        outcome=outcome,
        not_read=unread if outcome is None else None,
        quote=None if outcome is None else quote,
    )


def hand_noticed(
    *filings: FilingRef,
    cutoff: str,
    readings: Sequence[RemovalReading] = (),
    notices: Sequence[NoticeReading] = (),
) -> RedFlags:
    return flags_with(hand(*filings), cutoff, readings, notices)

"""The step classify_pathway and list_red_flags share (D82), and classify_pathway's counterparty
lookup (D80), moved out of the tool service so it stays under the line cap (D96). Each takes the
ingestion service the tool service holds, which calls them in the order its docstrings give."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final, NamedTuple

from listinglens.domain.abandonment import Abandonment
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import FilingHeader
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.removal import RemovalReading
from listinglens.ingestion.service import IngestionService
from listinglens.issuer.build import build_issuer_structure
from listinglens.issuer.models import IssuerStructure
from listinglens.reader.form25 import read_form25
from listinglens.routes.classify import CounterpartyRecord, classify_route, named_counterparty
from listinglens.routes.models import CitedFiling, RouteResult
from listinglens.routes.removals import removal_to_check
from listinglens.routes.spac import ipo_header_to_check
from listinglens.tools.project_route import LOOKUP_FAILURES, NOT_NEEDED, Form25Lookup, Lookup

FORM25_LIMIT: Final = 3  # Form 25 documents read in one call (D81)


class Removals(NamedTuple):
    """What the shared step found (D82): the IPO header and its lookup, the route as classified
    with the header and every reading, the readings and the Form 25 lookups."""

    header: FilingHeader | None
    ipo: Lookup
    result: RouteResult
    readings: list[RemovalReading]
    form25: list[Form25Lookup]


def removal_step(
    ingestion: IngestionService,
    company: ResolvedCompany,
    record: IssuerRecord,
    facts: IssuerStructure,
    today: date,
    abandonments: Sequence[Abandonment] | None,
) -> Removals:
    """The step classify_pathway and list_red_flags share (D82), so both read the same Form
    25s: the IPO header ipo_header_to_check names, which can change the delisted stage
    through the absorbed-SPAC rule, then the Form 25s the delisted stage rests on. The abandonment
    findings are the caller's (D96) and choose the entry. classify_pathway gives its searches',
    and list_red_flags, which makes no search, gives None."""
    named = ipo_header_to_check(record, facts, today, abandonments)
    header, ipo = _ipo_header_lookup(ingestion, company, named)
    result, readings, lookups = _form25_lookups(
        ingestion, company, record, facts, today, header, abandonments
    )
    return Removals(header, ipo, result, readings, lookups)


def _form25_lookups(
    ingestion: IngestionService,
    company: ResolvedCompany,
    record: IssuerRecord,
    facts: IssuerStructure,
    today: date,
    header: FilingHeader | None,
    abandonments: Sequence[Abandonment] | None,
) -> tuple[RouteResult, list[RemovalReading], list[Form25Lookup]]:
    """Each Form 25 removal_to_check names, read in filing order: a later one becomes the
    delisted stage only once the one before it reads as a class removal. At most three are
    fetched. A fourth is limit_reached and stays an end, as an unread Form 25 does."""
    readings: list[RemovalReading] = []
    lookups: list[Form25Lookup] = []
    result = classify_route(record, facts, today, ipo_header=header, abandonments=abandonments)
    while (
        named := removal_to_check(result, {done.filing.accession_no for done in lookups})
    ) is not None:
        if len(lookups) == FORM25_LIMIT:
            lookups.append(Form25Lookup(named, "limit_reached"))
            break
        lookup = _form25_lookup(ingestion, company, record, named)
        lookups.append(lookup)
        if lookup.reading is not None:
            readings.append(lookup.reading)
            result = classify_route(record, facts, today, None, header, readings, abandonments)
    return result, readings, lookups


def _form25_lookup(
    ingestion: IngestionService, company: ResolvedCompany, record: IssuerRecord, named: CitedFiling
) -> Form25Lookup:
    """One Form 25's primary document, by the name the record gives: no_document when it names
    none, unavailable on one of the seven caught failures (D80), and read otherwise."""
    listed = next(
        r.primary_document for r in record.filings if r.accession_no == named.accession_no
    )
    if listed is None:
        return Form25Lookup(named, "no_document")
    try:
        raw = ingestion.primary_document(company, named.accession_no, listed)
    except LOOKUP_FAILURES as error:
        return Form25Lookup(named, "unavailable", error=error)
    reading = read_form25(raw.content, raw.document_name, company.cik, named.accession_no)
    return Form25Lookup(named, "read", reading)


def _ipo_header_lookup(
    ingestion: IngestionService, company: ResolvedCompany, named: CitedFiling | None
) -> tuple[FilingHeader | None, Lookup]:
    if named is None:
        return None, NOT_NEEDED
    try:
        return ingestion.filing_header(company, named.accession_no), Lookup(named)
    except LOOKUP_FAILURES as error:
        return None, Lookup(named, error=error)


def counterparty_lookup(
    ingestion: IngestionService, company: ResolvedCompany, link: CitedFiling | None, today: date
) -> tuple[CounterpartyRecord | None, Lookup]:
    """The 425's SEC header, and the record and facts at today of the company it names. A
    header that names no other company is read and gives no counterparty."""
    if link is None:
        return None, NOT_NEEDED
    try:
        header = ingestion.filing_header(company, link.accession_no)
    except LOOKUP_FAILURES as error:
        return None, Lookup(link, error=error)
    named = named_counterparty(header, company.cik)
    if named is None:
        return None, Lookup(link)
    try:
        theirs = ingestion.resolve_company(CompanyRef(cik=named))
        record = ingestion.issuer_record(theirs)
    except LOOKUP_FAILURES as error:
        return None, Lookup(link, named, error)
    facts = build_issuer_structure(record, today)
    return CounterpartyRecord(header, record, facts), Lookup(link, named)

from __future__ import annotations

from datetime import date

from listinglens.domain.company import ResolvedCompany
from listinglens.domain.issuer import IssuerRecord
from listinglens.flags.forms import NOTICE_PHRASES
from listinglens.flags.notice_search import NoticeToRead, notice_plan, notice_query, search_needed
from listinglens.ingestion.service import IngestionService
from listinglens.reader.notices import read_notice
from listinglens.tools.project_notices import NOT_SEARCHED, NoticeDocument, NoticeStep
from listinglens.tools.project_route import LOOKUP_FAILURES

# list_red_flags' 6-K notice step (D84), for the company only, never a counterparty: when its
# record holds a 6-K on or before today, one full-text search of its 6-Ks, the plan of which to
# read, and each chosen document fetched by its name and read by fixed rules. It calls the same
# functions the recorder calls (flags/notice_search.py's query and plan, the ingestion service's
# search and document fetch), so what was recorded is what the tool asks for. A search that fails
# with one of the seven kinds gives no readings; a document that fails is listed with its kind
# and the rest are read; any other error is not caught (D80).


def notice_step(
    ingestion: IngestionService, company: ResolvedCompany, record: IssuerRecord, today: date
) -> NoticeStep:
    if not search_needed(record, today):
        return NOT_SEARCHED
    query = notice_query(record.cik)
    try:
        found = ingestion.search_documents(
            query.query, forms=query.forms, ciks=query.ciks, window=query.window
        )
    except LOOKUP_FAILURES as error:
        return NoticeStep("unavailable", error=error)
    plan = notice_plan(record, found.hits, today)
    return NoticeStep(
        "read",
        truncated=found.truncated,
        documents=tuple(_document(ingestion, company, item) for item in plan.to_read),
        limit_reached=plan.limit_reached,
        not_in_record=plan.not_in_record,
    )


def _document(
    ingestion: IngestionService, company: ResolvedCompany, item: NoticeToRead
) -> NoticeDocument:
    """One chosen document, fetched by the name the search gave and read; a name that is not an
    HTML or text document is fetched too, and the reader says not_text."""
    filing, name = item.filing, item.document.document_name
    try:
        raw = ingestion.primary_document(company, filing.accession_no, name)
    except LOOKUP_FAILURES as error:
        return NoticeDocument(filing, name, error=error)
    reading = read_notice(
        raw.content,
        raw.document_name,
        cik=company.cik,
        accession=filing.accession_no,
        filed=filing.filed_date,
        phrases=NOTICE_PHRASES,
        announces=item.announces,
    )
    return NoticeDocument(filing, raw.document_name, reading)

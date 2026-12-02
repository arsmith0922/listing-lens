"""The 6-K notice examples (D84), which scripts/record_fixtures.py records with its notices
selector. For each of the eight companies it asks EFTS what the tool asks, through the same
functions (flags/notice_search.py's query and plan over the ingestion service's search), and
fetches every document the tool could read at any cutoff: the chosen document of each matched 6-K
of the company's record, and where the filing's cover matched too, the cover, so the choice can be
shown. It also records CNFinance's and DDC's submissions records, with every overflow page, the
two companies new to the recordings. Each CIK is confirmed from the SEC's own records before
anything is written, as D77's recorder did. Nothing at all is written unless every company is
confirmed and holds a 6-K, every search fits its window, every document is an HTML or text
document in UTF-8, no file it would write exists already, and the files come to no more than 3 MB.
It lives here, like record_form25.py, so the recorder stays under the line cap; record_fixtures.py
imports it by bare name and hands it its writer."""

from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import date
from typing import NamedTuple

import httpx
from record_routes import _TICKERS, RouteExample, _confirmed, _problem, _Record

from listinglens.core.errors import IngestionError
from listinglens.domain.company import CompanyRef
from listinglens.domain.identifiers import Cik
from listinglens.flags.forms import FOREIGN_CURRENT
from listinglens.flags.notice_search import NoticeQuery, notice_plan, notice_query, search_needed
from listinglens.ingestion.endpoints import (
    company_tickers_url,
    full_text_search_url,
    submissions_overflow_url,
    submissions_url,
)
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.transport import EdgarTransport


class NoticeCompany(NamedTuple):
    stem: str
    cik: str
    words: str  # held, case ignored, by the SEC's name for the company or one of its former names
    ticker: str | None  # a ticker the SEC's ticker file must map to the same CIK, or None
    new: bool  # its submissions record is recorded here; the other six are committed already


NOTICE_COMPANIES = (
    NoticeCompany("aacg", "0001420529", "ATA", None, False),
    NoticeCompany("agmh", "0001705402", "AGM GROUP", None, False),
    NoticeCompany("aixi", "0001935172", "XIAO-I", None, False),
    NoticeCompany("credit_suisse", "0001053092", "CREDIT SUISSE", None, False),
    NoticeCompany("lotus", "0001962746", "LOTUS TECH", None, False),
    NoticeCompany("luckin", "0001767582", "LUCKIN COFFEE", None, False),
    NoticeCompany("cnfinance", "0001733868", "CNFINANCE", "CNF", True),  # NYSE
    NoticeCompany("ddc", "0001808110", "DDC ENTERPRISE", "DDC", True),  # NYSE American
)
CAP = 3_000_000  # bytes, as for the other recorders (D77)
_SUFFIXES = (".htm", ".html", ".txt")
WriteRaw = Callable[[str, bytes, str], None]  # filename, exact bytes, url
Committed = Callable[[str], bytes | None]  # a committed fixture's bytes, or None
File = tuple[str, str, bytes]  # filename, url, exact bytes


class _Kept:
    """The transport, keeping each answered request's exact bytes by its URL."""

    def __init__(self, transport: EdgarTransport) -> None:
        self._transport = transport
        self.bodies: dict[str, bytes] = {}

    def get(self, url: str) -> httpx.Response:
        response = self._transport.get(url)
        if response.status_code == 200:
            self.bodies[url] = response.content
        return response


def _pages(company: NoticeCompany, query: NoticeQuery, kept: _Kept) -> list[File]:
    """The search's pages, as the repository asked for them: the builder's own URLs."""
    files: list[File] = []
    for offset in range(0, query.window, 100):
        url = full_text_search_url(
            query.query, forms=query.forms, ciks=query.ciks, from_offset=offset
        )
        if url in kept.bodies:
            tail = "" if offset == 0 else f"_from{offset}"
            files.append((f"efts_notices_{company.stem}{tail}.json", url, kept.bodies[url]))
    return files


def _record_files(company: NoticeCompany, cik: Cik, kept: _Kept, record: _Record) -> list[File]:
    url = submissions_url(cik)
    files: list[File] = [(f"submissions_{company.stem}.json", url, kept.bodies[url])]
    for page in record.filings.files:
        page_url = submissions_overflow_url(cik, page.name)
        files.append((page.name, page_url, kept.bodies[page_url]))
    return files


def _company(
    company: NoticeCompany, kept: _Kept, tickers: dict[str, int]
) -> tuple[list[File], list[str], str]:
    """One company's files, the problems that keep anything from being written, and its line."""
    service = IngestionService(kept)
    cik = Cik.parse(company.cik)
    resolved = service.resolve_company(CompanyRef(cik=cik))
    record = service.issuer_record(resolved)
    named = _Record.model_validate_json(kept.bodies[submissions_url(cik)])
    example = RouteExample(company.stem, company.cik, company.words, company.ticker)
    problem = _problem(example, named, tickers)
    if problem is not None:
        return [], [f"not confirmed: {company.stem}: {problem}"], ""
    if not search_needed(record, date.max):
        return [], [f"not recorded: {company.stem}: its record holds no 6-K"], ""
    query = notice_query(cik)
    found = service.search_documents(
        query.query, forms=query.forms, ciks=query.ciks, window=query.window
    )
    if found.truncated:
        return [], [f"not recorded: {company.stem}: the search fills its window"], ""
    files = _pages(company, query, kept)
    files += _record_files(company, cik, kept, named) if company.new else []
    problems: list[str] = []
    plan = notice_plan(record, found.hits, date.max, limit=len(found.hits))
    for read in plan.to_read:
        filing = read.filing.accession_no
        matched = [hit for hit in found.hits if hit.accession == filing]
        covers = [h for h in matched if h.file_type == FOREIGN_CURRENT and h != read.document]
        for hit in (read.document, *covers):
            raw = service.primary_document(resolved, filing, hit.document_name)
            name = f"notice_{company.stem}_{filing.dashed}_{raw.document_name}"
            if not raw.document_name.casefold().endswith(_SUFFIXES):
                problems.append(f"{company.stem}: {raw.document_name} is not HTML or text")
            elif not raw.content or not _utf8(raw.content):
                problems.append(f"{company.stem}: {raw.document_name} is empty or not UTF-8")
            files.append((name, raw.url, raw.content))
    line = (
        f"{_confirmed(example, named)}; {len(plan.to_read)} 6-Ks matched, "
        f"{len(plan.not_in_record)} hits outside its record"
    )
    return files, problems, line


def _utf8(body: bytes) -> bool:
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def record_notices(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Search for each company's notices, then fetch its records and documents; and only when
    every check has passed for all eight, write each file as the exact bytes the SEC sent.
    Returns how many files were written and their bytes in all (the manifest aside)."""
    listed = _TICKERS.validate_json(transport.get(company_tickers_url()).raise_for_status().content)
    tickers = {entry.ticker: entry.cik_str for entry in listed.values()}
    kept = _Kept(transport)
    files: list[File] = []
    problems: list[str] = []
    lines: list[str] = []
    for company in NOTICE_COMPANIES:
        try:
            found, refused, line = _company(company, kept, tickers)
        except IngestionError as error:
            problems.append(f"not recorded: {company.stem}: {type(error).__name__}: {error}")
            continue
        files += found
        problems += refused
        lines += [line] if line else []
    problems += [f"{name} exists already" for name, _, _ in files if committed(name) is not None]
    total = sum(len(body) for _, _, body in files)
    if total > CAP:
        largest = sorted(files, key=lambda file: -len(file[2]))[:10]
        problems.append(f"{total:,} bytes in {len(files)} files, over {CAP:,}; the largest:")
        problems += [f"  {len(body):,} {name}" for name, _, body in largest]
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        raise SystemExit(1)
    for line in lines:
        print(line)
    for name, url, body in files:
        write_raw(name, body, url)
    return len(files), total

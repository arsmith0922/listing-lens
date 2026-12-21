"""The abandonment recordings (D96), recorded by scripts/record_fixtures.py's abandonment selector.
For each case at DAY: every full-text search for an SEC order declaring a registration abandoned,
asked by the product's own functions, so each page sits at the URL the tools request. For Lafayette
Energy also its record, its entry's latest statement as a window, whole in .scratch/abandonment/,
and that filing's index page. Then the tools themselves run at DAY over the same answers, and any
other answer they ask for is recorded too, so what they read later is all here. Every failure
writes nothing, and one a record decides comes before any search. One line is printed for each
file."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, time
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import urlsplit

import httpx
from abandonment_cases import (
    CASES,
    AbandonmentCase,
    check_of,
    confirm,
    confirm_typed,
    extra_name,
    statement_name,
)
from reading_cases import DAY, Refused
from record_reading import (
    CAP,
    EDGAR,
    WINDOW,
    Committed,
    Fields,
    Out,
    WriteRaw,
    _get,
    _Held,
    _record,
    _stop,
    line,
)

from listinglens.core.errors import IngestionError
from listinglens.domain.identifiers import Cik
from listinglens.extraction.service import ExtractionService
from listinglens.ingestion.endpoints import filing_document_url, submissions_url
from listinglens.ingestion.facts_repository import CompanyFactsRepository
from listinglens.ingestion.nasdaq_directory import NasdaqDirectoryRepository
from listinglens.ingestion.payloads.index_page import index_page_name, parse_index_page
from listinglens.ingestion.payloads.search import SearchResponse
from listinglens.ingestion.responses import decode_json
from listinglens.ingestion.search_hits import project_hits
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.transport import EdgarTransport
from listinglens.reader.window import is_html, window
from listinglens.routes.abandonment import AbandonmentCheck, abandonment_query
from listinglens.standards.loader import load_ruleset
from listinglens.tools.args import ClassifyPathwayArgs, ListRedFlagsArgs
from listinglens.tools.service import ToolService

SCRATCH = Path(__file__).resolve().parent.parent / ".scratch" / "abandonment"  # ignored by git
WHOLES: Final = ".scratch/abandonment"
_SEARCH: Final = "search-index"  # the last part of every full-text search URL


class _Day:
    """The tools' clock, stopped at noon UTC on DAY."""

    def monotonic(self) -> float:
        return 0.0

    def sleep(self, seconds: float) -> None:
        return None

    def time(self) -> float:
        return datetime.combine(DAY, time(12), UTC).timestamp()


class _Client:
    """The EDGAR client the product's functions read through: each URL asked for once over the
    whole run, and noted. A tool answers without a lookup that fails, so here an answer that is
    not a 200, a request that fails or a search page the product cannot read refuses the run."""

    def __init__(self, held: _Held, stem: str) -> None:
        self._held = held
        self._stem = stem
        self.asked: list[str] = []

    def get(self, url: str) -> httpx.Response:
        what = urlsplit(url).path.rsplit("/", 1)[-1]
        try:
            body, _ = _get(self._held, url, self._stem, what)
            response = httpx.Response(200, content=body)
            if what == _SEARCH:
                project_hits(SearchResponse.parse(decode_json(response, url), url).hits.hits, url)
        except IngestionError as error:
            told = f"{type(error).__name__}: {error}"
            raise Refused(f"not recorded: {self._stem}: {told}") from None
        self.asked.append(url)
        return response


class _Files(NamedTuple):
    """One case's files in order, each with its line."""

    held: _Held
    outs: list[Out]
    lines: list[str]

    def keep(self, name: str, url: str) -> None:
        """The answer the run holds for the URL, committed as the exact bytes EDGAR returned."""
        _, body, kind = self.held.answers[url]
        self.outs.append(Out(name, url, body, None, False))
        self.lines.append(line(f"{EDGAR}/{name}", body, kind))


def _statement(case: AbandonmentCase, check: AbandonmentCheck, files: _Files) -> None:
    """The entry's latest statement: its index page, then the main document the record names, once
    the page types that same file as the filing's form, as a window and whole."""
    stem, cik, latest = case.company.stem, Cik.parse(case.company.cik), check.latest
    accession, raw = latest.accession_no, statement_name(case, check)
    page = filing_document_url(cik, accession, index_page_name(accession))
    listed, _ = _get(files.held, page, stem, f"the index page of {accession.dashed}")
    confirm_typed(case, check, raw, parse_index_page(listed, page, accession))
    files.lines.append(
        f"{stem}: the latest statement of {check.file_number} is the {latest.form_type} "
        f"{accession.dashed} of {latest.filed_date}, {raw}"
    )
    files.keep(f"abandonment_indexpage_{stem}_{accession.dashed}.htm", page)
    url, at = filing_document_url(cik, accession, raw), f"{stem}_{accession.dashed}_{raw}"
    body, kind = _get(files.held, url, stem, raw)
    cut = window(body, WINDOW, html=is_html(raw))
    if not cut:
        raise Refused(f"not recorded: {stem}: {raw} is empty or has no cut point in its window")
    full: Fields = {"full_size": len(body), "full_sha256": hashlib.sha256(body).hexdigest()}
    fields = None if cut == body else full
    files.outs.append(Out(f"abandonment_{at}", url, cut, fields, False))
    files.outs.append(Out(at, url, body, None, True))
    files.lines.append(line(f"{EDGAR}/abandonment_{at}", cut, kind))
    files.lines.append(line(f"{WHOLES}/{at}", body, kind))


def fetch(case: AbandonmentCase, check: AbandonmentCheck, held: _Held) -> _Files:
    """The case's searches, its statement when it has one, then whatever else the tools ask for."""
    stem, cik = case.company.stem, Cik.parse(case.company.cik)
    files, client, read = _Files(held, [], []), _Client(held, stem), set(held.answers)
    service = IngestionService(client)
    for number in (case.searched, *case.unmatched):
        query = abandonment_query(cik, number)
        found = service.search_documents(
            query.query, forms=query.forms, ciks=query.ciks, window=query.window
        )
        confirm(case, check, number, found)
        files.keep(f"abandonment_search_{stem}_{number}.json", client.asked[-1])
    if case.statement:
        _statement(case, check, files)
    tools = ToolService(
        ingestion=service,
        extraction=ExtractionService(CompanyFactsRepository(client)),
        directory=NasdaqDirectoryRepository(client),
        ruleset=load_ruleset(),
        clock=_Day(),
    )
    if case.statement:
        tools.classify_pathway(ClassifyPathwayArgs(cik=cik.padded))
    tools.list_red_flags(ListRedFlagsArgs(cik=cik.padded))
    known = read | {out.url for out in files.outs}
    more = [url for url in dict.fromkeys(client.asked) if url not in known]
    names = "classify_pathway and list_red_flags" if case.statement else "list_red_flags"
    files.lines.append(f"{stem}: {names} at {DAY} asked for {len(more)} more")
    for url in more:
        files.keep(extra_name(case, url), url)
    return files


def record_abandonment(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Both records first, then each case's files, then the writing, only once every check has
    passed. Returns how many files were committed and their bytes in all."""
    held = _Held(transport)
    outs: list[Out] = []
    lines: list[str] = []
    problems: list[str] = []
    plans: list[tuple[AbandonmentCase, AbandonmentCheck]] = []
    for case in CASES:  # the records first, so a refusal they decide costs no search
        company = case.company
        try:
            record, found, said = _record(company, held, committed)
            plans.append((case, check_of(case, record)))
            outs += found
            lines += said
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {company.stem}: {type(error).__name__}: {error}")
        if company.words is None:  # committed, so the tools read it here and never ask for it
            body = committed(f"submissions_{company.stem}.json") or b""
            held.answers[submissions_url(Cik.parse(company.cik))] = (200, body, None)
    _stop(problems)
    for case, check in plans:
        try:
            files = fetch(case, check, held)
            outs += files.outs
            lines += files.lines
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {case.company.stem}: {type(error).__name__}: {error}")
    kept, whole = [o for o in outs if not o.scratch], [o for o in outs if o.scratch]
    problems += [f"{out.name} exists already" for out in kept if committed(out.name) is not None]
    problems += [f"{WHOLES}/{o.name} exists already" for o in whole if (SCRATCH / o.name).exists()]
    total = sum(len(out.body) for out in kept)
    if total > CAP:
        problems.append(f"{total:,} bytes in {len(kept)} files, over {CAP:,}")
    _stop(problems)
    apart = sum(len(out.body) for out in whole)
    lines.append(
        f"{len(kept)} files, {total:,} bytes in {EDGAR}, "
        f"{len(whole)} document, {apart:,} bytes in {WHOLES}"
    )
    print(*lines, sep="\n")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for out in whole:
        (SCRATCH / out.name).write_bytes(out.body)
    for out in kept:
        write_raw(out.name, out.body, out.url, fields=out.fields)
    return len(kept), total

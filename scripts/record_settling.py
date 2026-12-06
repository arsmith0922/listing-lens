"""The settling documents (D86), recorded by scripts/record_fixtures.py's settling selector. Each
case's record is classified at its cutoff by the route layer's own calls, and the run records what
classify_pathway reads: each document the candidate set names (D78), its index and its main
document's start, cut by the reader's window at RECORD_BUDGET, with a cut one's full size and sha256
in the manifest, each offering entry's statements' indexes and SEC headers (the exhibit 1.1 test),
and L Catterton's statement before its role statement, kept apart. Spotify's and Amplitude's
records are fetched, confirmed and written with every page, the other eight read as committed.
Every refusal a record decides comes before any document is fetched, and nothing is written unless
every check passes and the files come to no more than CAP."""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Callable
from datetime import date
from typing import NamedTuple, Protocol

import httpx
from pydantic import JsonValue
from record_notices import _Kept, _utf8
from record_routes import _TICKERS, RouteExample, _confirmed, _problem, _Record

from listinglens.core.errors import IngestionError, InputValidationError
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import (
    company_tickers_url,
    filing_document_url,
    filing_index_url,
    raw_document_name,
    submissions_overflow_url,
    submissions_url,
)
from listinglens.ingestion.payloads.archives import ArchivesIndex
from listinglens.ingestion.payloads.header import header_document_name
from listinglens.ingestion.responses import decode_json
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.transport import EdgarTransport
from listinglens.issuer.build import build_issuer_structure
from listinglens.reader.window import is_html, window
from listinglens.routes.classify import classify_route
from listinglens.routes.events import counted
from listinglens.routes.registrations import entry_of, registrations


class SettlingCase(NamedTuple):
    stem: str
    cik: str
    cutoff: date
    why: str  # the reason its candidate set must give (D78)
    words: str | None  # None when its record is committed, else held by the SEC's name for it
    ticker: str | None  # a ticker the SEC's ticker file must map to the same CIK, or None


DAY = date(2026, 10, 31)  # the recorded stack's day
OFFERING = "offering_forms_alike"
CASES = (
    SettlingCase("aacg", "0001420529", DAY, OFFERING, None, None),
    SettlingCase("agmh", "0001705402", DAY, OFFERING, None, None),
    SettlingCase("aixi", "0001935172", DAY, OFFERING, None, None),
    SettlingCase("luckin", "0001767582", DAY, OFFERING, None, None),
    SettlingCase("trans_american", "0001990446", DAY, OFFERING, None, None),
    SettlingCase("coinbase", "0001679788", DAY, OFFERING, None, None),
    SettlingCase("lcaa", "0001841024", date(2021, 3, 9), "blank_check_before_listing", None, None),
    SettlingCase("lotus", "0001962746", date(2026, 11, 25), "merger_partner_unknown", None, None),
    # Two more direct listings (R5): the CIKs are a starting point, which the run confirms.
    SettlingCase("spotify", "0001639920", DAY, OFFERING, "SPOTIFY TECHNOLOGY", "SPOT"),
    SettlingCase("amplitude", "0001866692", DAY, OFFERING, "AMPLITUDE", "AMPL"),
)
PRIOR = "lcaa"  # its statement before its role statement is recorded too, kept apart (A4)
PRIOR_NOTE = "recorded for D86's L Catterton role check only, and read by no tool"
RECORD_BUDGET = 1_000_000  # bytes of each main document's start (R6)
CAP = 30_000_000  # bytes in all (A5), against 3 MB for the other recorders (D77)
SUFFIXES = (".htm", ".html", ".txt")
Fields = dict[str, JsonValue]  # a recording's manifest fields beyond its own hash
File = tuple[str, str, bytes, Fields | None]  # filename, url, bytes written, manifest fields
Committed = Callable[[str], bytes | None]  # a committed fixture's bytes, or None


class WriteRaw(Protocol):
    def __call__(
        self, filename: str, body: bytes, url: str, *, fields: Fields | None = None
    ) -> None: ...


class Refused(Exception):
    """Why a case is not recorded, in the words the run prints."""


class Document(NamedTuple):
    name: str  # the fixture of its main document's start
    listing: str  # the fixture of its filing's index
    accession: AccessionNumber
    raw: str  # the main document, as its filing's index lists it
    note: str | None  # PRIOR_NOTE for L Catterton's earlier statement, else None


class Plan(NamedTuple):
    case: SettlingCase
    documents: tuple[Document, ...]  # the candidate set's, then L Catterton's earlier statement
    statements: tuple[AccessionNumber, ...]  # an offering entry's, for their indexes and headers


class _Served(NamedTuple):
    """An EDGAR client over bodies held by URL, so a record is read without a request."""

    bodies: dict[str, bytes]

    def get(self, url: str) -> httpx.Response:
        body = self.bodies.get(url)
        return httpx.Response(404 if body is None else 200, content=body or b"not found")


def _committed_record(case: SettlingCase, committed: Committed) -> dict[str, bytes]:
    """The committed record and every overflow page it lists, by URL."""
    cik = Cik.parse(case.cik)
    name = f"submissions_{case.stem}.json"
    body = committed(name)
    if body is None:
        raise Refused(f"not recorded: {case.stem}: {name} is not committed")
    bodies = {submissions_url(cik): body}
    for page in _Record.model_validate_json(body).filings.files:
        held = committed(page.name)
        if held is None:
            raise Refused(f"not recorded: {case.stem}: {page.name} is not committed")
        bodies[submissions_overflow_url(cik, page.name)] = held
    return bodies


def _fetched_record(
    case: SettlingCase, kept: _Kept, tickers: dict[str, int]
) -> tuple[dict[str, bytes], list[File], str]:
    """An added company's record and every overflow page, once its CIK is confirmed."""
    cik = Cik.parse(case.cik)
    url = submissions_url(cik)
    body = _get(kept, url, case.stem, "its record")
    record = _Record.model_validate_json(body)
    example = RouteExample(case.stem, case.cik, case.words or "", case.ticker)
    problem = _problem(example, record, tickers)
    if problem is not None:
        raise Refused(f"not confirmed: {case.stem}: {problem}")
    bodies = {url: body}
    files: list[File] = [(f"submissions_{case.stem}.json", url, body, None)]
    for page in record.filings.files:
        page_url = submissions_overflow_url(cik, page.name)
        bodies[page_url] = _get(kept, page_url, case.stem, page.name)
        files.append((page.name, page_url, bodies[page_url], None))
    return bodies, files, _confirmed(example, record)


def _document(
    case: SettlingCase, accession: AccessionNumber, listed: str | None, note: str | None = None
) -> Document:
    if listed is None:
        raise Refused(f"not recorded: {case.stem}: {accession.dashed} names no main document")
    try:
        raw = raw_document_name(listed)
    except InputValidationError:
        raise Refused(f"not recorded: {case.stem}: {listed!a} is no document name") from None
    if not raw.casefold().endswith(SUFFIXES):
        raise Refused(f"not recorded: {case.stem}: {raw} is not HTML or text")
    tag = "settling" if note is None else "settling_prior"
    held = f"{case.stem}_{accession.dashed}"
    return Document(f"{tag}_{held}_{raw}", f"{tag}_index_{held}.json", accession, raw, note)


def plan_of(case: SettlingCase, bodies: dict[str, bytes]) -> Plan:
    """What the case's candidates name, read from its record by the route layer's own calls."""
    cik = Cik.parse(case.cik)
    record = IngestionService(_Served(bodies)).issuer_record(
        ResolvedCompany(cik=cik, issuer_name=case.stem, ref=CompanyRef(cik=cik))
    )
    result = classify_route(record, build_issuer_structure(record, case.cutoff), case.cutoff)
    found = result.candidates
    entry = entry_of(registrations(counted(record, case.cutoff)))
    if found is None or found.why != case.why or entry is None:
        reads = result.outcome if found is None else f"candidates {found.why}"
        reads += "" if result.route is None else f" {result.route}"
        raise Refused(f"not recorded: {case.stem}: at {case.cutoff} it reads as {reads}")
    docs = [_document(case, d.filing.accession_no, d.primary_document) for d in found.documents]
    if case.stem == PRIOR:
        if len(entry.statements) < 2:
            raise Refused(f"not recorded: {case.stem}: no statement before its role statement")
        before = entry.statements[-2]
        docs.append(_document(case, before.accession_no, before.primary_document, PRIOR_NOTE))
    statements = tuple(r.accession_no for r in entry.statements) if case.why == OFFERING else ()
    return Plan(case, tuple(docs), statements)


def _get(kept: _Kept, url: str, stem: str, what: str) -> bytes:
    """The body at url, asked for once in a run: any status but 200 refuses the case."""
    if url not in kept.bodies:
        status = kept.get(url).status_code
        if status != 200:
            raise Refused(f"not recorded: {stem}: {what} is {status}")
    return kept.bodies[url]


def _index(
    kept: _Kept, cik: Cik, accession: AccessionNumber, name: str, stem: str
) -> tuple[str, bytes]:
    """A filing's index, its URL and bytes, which must list the named document exactly once."""
    url = filing_index_url(cik, accession)
    what = f"the index of {accession.dashed}"
    body = _get(kept, url, stem, what)
    items = ArchivesIndex.parse(decode_json(httpx.Response(200, content=body), url), url)
    listed = sum(1 for item in items.directory.item if item.name == name)
    if listed != 1:
        raise Refused(f"not recorded: {stem}: {what} lists {name} {listed} times")
    return url, body


def fetch(plan: Plan, kept: _Kept) -> tuple[list[File], list[str]]:
    """The case's files, in order, and a line for each main document."""
    stem, cik = plan.case.stem, Cik.parse(plan.case.cik)
    files: list[File] = []
    lines: list[str] = []
    for doc in plan.documents:
        index_url, index = _index(kept, cik, doc.accession, doc.raw, stem)
        files.append((doc.listing, index_url, index, None))
        url = filing_document_url(cik, doc.accession, doc.raw)
        body = _get(kept, url, stem, doc.raw)
        cut = window(body, RECORD_BUDGET, html=is_html(doc.raw))
        if not body or not _utf8(cut):  # only the window is recorded, and only it is read
            raise Refused(f"not recorded: {stem}: {doc.raw} is empty or not UTF-8")
        if not cut:
            raise Refused(f"not recorded: {stem}: {doc.raw} has no cut point in its window")
        fields: Fields = {} if doc.note is None else {"recorded_for": doc.note}
        if cut != body:
            fields |= {"full_size": len(body), "full_sha256": hashlib.sha256(body).hexdigest()}
        files.append((doc.name, url, cut, fields or None))
        lines.append(f"{stem}: {doc.raw}: {len(body):,} bytes, {len(cut):,} recorded")
    for accession in plan.statements:
        header = header_document_name(accession)
        index_url, index = _index(kept, cik, accession, header, stem)
        files.append((f"settling_index_{stem}_{accession.dashed}.json", index_url, index, None))
        url = filing_document_url(cik, accession, header)
        body = _get(kept, url, stem, header)
        files.append((f"settling_header_{stem}_{accession.dashed}.html", url, body, None))
    return files, lines


def _stop(problems: list[str]) -> None:
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        raise SystemExit(1)


def record_settling(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Plan every case from its record, then fetch its documents, and write only when every check
    has passed for all ten. Returns how many files were written and their bytes (manifest aside)."""
    listed = _TICKERS.validate_json(transport.get(company_tickers_url()).raise_for_status().content)
    tickers = {entry.ticker: entry.cik_str for entry in listed.values()}
    kept = _Kept(transport)
    files: list[File] = []
    problems: list[str] = []
    lines: list[str] = []
    plans: list[Plan] = []
    for case in CASES:  # the records first, so a refusal they decide costs no document
        try:
            if case.words is None:
                bodies = _committed_record(case, committed)
            else:
                bodies, written, line = _fetched_record(case, kept, tickers)
                files += written
                lines.append(line)
            plans.append(plan_of(case, bodies))
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {case.stem}: {type(error).__name__}: {error}")
    _stop(problems)
    for plan in plans:
        try:
            found, said = fetch(plan, kept)
            files += found
            lines += said
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {plan.case.stem}: {type(error).__name__}: {error}")
    names = [file[0] for file in files]  # a role statement's index is also its statement's
    files = [file for at, file in enumerate(files) if names.index(file[0]) == at]
    problems += [f"{name} exists already" for name, *_ in files if committed(name) is not None]
    total = sum(len(body) for _, _, body, _ in files)
    if total > CAP:
        largest = sorted(files, key=lambda file: -len(file[2]))[:10]
        problems.append(f"{total:,} bytes in {len(files)} files, over {CAP:,}. The largest:")
        problems += [f"  {len(body):,} {name}" for name, _, body, _ in largest]
    _stop(problems)
    print(*lines, sep="\n")
    for name, url, body, fields in files:
        write_raw(name, body, url, fields=fields)
    return len(files), total

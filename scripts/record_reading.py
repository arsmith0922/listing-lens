"""The reading recordings (D94), recorded by scripts/record_fixtures.py's reading selector. For each
case at DAY: the filings reading_cases names, each with its index.json, its index header page and
its index page, and the main document each fetched filing's row names, kept whole in
.scratch/reading/ and committed as a window. A file D86 committed is compared, never copied again.
A header page that cannot be fetched is skipped, with a line saying so. Every other failure writes
nothing, and one a record decides comes before any filing is fetched. One line is printed for each
file."""

from __future__ import annotations

import hashlib
import re
import sys
from collections.abc import Callable
from email.message import Message
from pathlib import Path
from typing import Final, NamedTuple, Protocol

import httpx
from pydantic import JsonValue
from reading_cases import CASES, SUFFIXES, Filing, ReadingCase, Refused, filings_of
from record_routes import RouteExample, _Named, _problem, _Record
from record_settling import _Served

from listinglens.core.errors import IngestionError
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.ingestion.endpoints import (
    filing_document_url,
    filing_index_url,
    submissions_overflow_url,
    submissions_url,
)
from listinglens.ingestion.payloads.archives import ArchivesIndex
from listinglens.ingestion.payloads.header import header_document_name
from listinglens.ingestion.responses import decode_json
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.transport import EdgarTransport
from listinglens.reader.window import is_html, window

WINDOW: Final = 165_536  # bytes of a main document's start committed, as D86's windows (D94)
CAP: Final = 3_000_000  # bytes committed in all, as for the other recorders (D77)
SCRATCH = Path(__file__).resolve().parent.parent / ".scratch" / "reading"  # ignored by git
EDGAR: Final = "tests/fixtures/edgar"
_META: Final = re.compile(rb"charset\s*=\s*[\"']?([A-Za-z0-9_.:-]+)", re.IGNORECASE)
Fields = dict[str, JsonValue]  # a recording's manifest fields beyond its own hash
Committed = Callable[[str], bytes | None]  # a committed fixture's bytes, or None


class WriteRaw(Protocol):
    def __call__(
        self, filename: str, body: bytes, url: str, *, fields: Fields | None = None
    ) -> None: ...


class Out(NamedTuple):
    name: str
    url: str
    body: bytes
    fields: Fields | None
    scratch: bool  # kept whole in .scratch/reading/, never committed


class _Held:
    """The transport, asked once for each URL, keeping every answer with its content type."""

    def __init__(self, transport: EdgarTransport) -> None:
        self._transport = transport
        self.answers: dict[str, tuple[int, bytes, str | None]] = {}

    def get(self, url: str) -> tuple[int, bytes, str | None]:
        if url not in self.answers:
            response: httpx.Response = self._transport.get(url)
            kind = response.headers.get("content-type")
            self.answers[url] = (response.status_code, response.content, kind)
        return self.answers[url]


def _get(held: _Held, url: str, stem: str, what: str) -> tuple[bytes, str | None]:
    status, body, kind = held.get(url)
    if status != 200:
        raise Refused(f"not recorded: {stem}: {what} is {status}")
    return body, kind


def _charset(kind: str | None) -> str:
    """The charset parameter of a response's Content-Type, as the standard library parses it."""
    header = Message()
    header["content-type"] = kind or ""
    value = header.get_param("charset")
    return value if isinstance(value, str) and value else "none"


def line(path: str, body: bytes, kind: str | None) -> str:
    """The line printed for a file: its path, bytes, sha256, whether it decodes as UTF-8, and the
    charset its response and its first 4,096 bytes declare."""
    try:
        body.decode("utf-8")
        utf8 = "yes"
    except UnicodeDecodeError:
        utf8 = "no"
    meta = _META.search(body[:4096])
    declared = "none" if meta is None else meta.group(1).decode("ascii")
    digest = hashlib.sha256(body).hexdigest()
    return (
        f"{path}: {len(body):,} bytes, sha256 {digest}, utf8 {utf8}, "
        f"charset http {_charset(kind)} meta {declared}"
    )


def _record(
    case: ReadingCase, held: _Held, committed: Committed
) -> tuple[IssuerRecord, list[Out], list[str]]:
    """The case's record, committed or fetched with every overflow page and its CIK confirmed."""
    cik = Cik.parse(case.cik)
    url, name = submissions_url(cik), f"submissions_{case.stem}.json"
    outs: list[Out] = []
    lines: list[str] = []
    if case.words is None:
        body = committed(name)
        if body is None:
            raise Refused(f"not recorded: {case.stem}: {name} is not committed")
        pages = {submissions_overflow_url(cik, p.name): committed(p.name) for p in _pages(body)}
        if None in pages.values():
            raise Refused(f"not recorded: {case.stem}: an overflow page is not committed")
        bodies = {url: body, **{at: page for at, page in pages.items() if page is not None}}
    else:
        body, kind = _get(held, url, case.stem, "its record")
        problem = _problem(
            RouteExample(case.stem, case.cik, case.words, None),
            _Record.model_validate_json(body),
            {},
        )
        if problem is not None:
            raise Refused(f"not confirmed: {case.stem}: {problem}")
        bodies = {url: body}
        outs.append(Out(name, url, body, None, False))
        lines.append(line(f"{EDGAR}/{name}", body, kind))
        for page in _pages(body):
            at = submissions_overflow_url(cik, page.name)
            bodies[at], kind = _get(held, at, case.stem, page.name)
            outs.append(Out(page.name, at, bodies[at], None, False))
            lines.append(line(f"{EDGAR}/{page.name}", bodies[at], kind))
    company = ResolvedCompany(cik=cik, issuer_name=case.stem, ref=CompanyRef(cik=cik))
    return IngestionService(_Served(bodies)).issuer_record(company), outs, lines


def _pages(body: bytes) -> list[_Named]:
    return list(_Record.model_validate_json(body).filings.files)


def _index(held: _Held, cik: Cik, filing: Filing, stem: str) -> tuple[str, bytes, str | None]:
    """A filing's index.json, which must list its fetched main document exactly once."""
    url = filing_index_url(cik, filing.accession)
    what = f"the index of {filing.accession.dashed}"
    body, kind = _get(held, url, stem, what)
    items = ArchivesIndex.parse(decode_json(httpx.Response(200, content=body), url), url)
    listed = sum(1 for item in items.directory.item if item.name == filing.raw)
    if filing.raw is not None and listed != 1:
        raise Refused(f"not recorded: {stem}: {what} lists {filing.raw} {listed} times")
    return url, body, kind


def _kept_or_compared(
    out: Out, kind: str | None, stem: str, d86: str, committed: Committed
) -> tuple[list[Out], str]:
    """A file to commit and its line, or, when D86 committed it, only the line comparing them."""
    held = committed(d86)
    if held is None:
        return [out], line(f"{EDGAR}/{out.name}", out.body, kind)
    same = "yes" if held == out.body else "no"
    return [], f"{stem}: {out.name}: equals the committed {d86}: {same}"


def fetch(
    case: ReadingCase, filings: tuple[Filing, ...], held: _Held, committed: Committed
) -> tuple[list[Out], list[str]]:
    """Each filing's three pages, then its main document when one is fetched, in order."""
    stem, cik = case.stem, Cik.parse(case.cik)
    outs: list[Out] = []
    lines: list[str] = []
    for filing in filings:
        at = f"{stem}_{filing.accession.dashed}"
        url, body, kind = _index(held, cik, filing, stem)
        index = Out(f"reading_index_{at}.json", url, body, None, False)
        kept, said = _kept_or_compared(index, kind, stem, f"settling_index_{at}.json", committed)
        outs += kept
        lines.append(said)
        url = filing_document_url(cik, filing.accession, header_document_name(filing.accession))
        try:  # D95 decides whether the header page is needed, so its failure refuses nothing
            status, body, kind = held.get(url)
            answer = str(status)
        except IngestionError as error:
            status, answer = 0, type(error).__name__
        if status == 200:
            outs.append(Out(f"reading_header_{at}.html", url, body, None, False))
            lines.append(line(f"{EDGAR}/reading_header_{at}.html", body, kind))
        else:
            lines.append(f"header not recorded: {stem}: {filing.accession.dashed}: {answer}")
        page = f"{filing.accession.dashed}-index.htm"
        url = filing_document_url(cik, filing.accession, page)
        body, kind = _get(held, url, stem, f"the index page of {filing.accession.dashed}")
        outs.append(Out(f"reading_indexpage_{at}.htm", url, body, None, False))
        lines.append(line(f"{EDGAR}/reading_indexpage_{at}.htm", body, kind))
        if filing.raw is not None:
            documents, told = _document(stem, cik, filing.accession, filing.raw, held, committed)
            outs += documents
            lines += told
    return outs, lines


def _document(
    stem: str, cik: Cik, accession: AccessionNumber, raw: str, held: _Held, committed: Committed
) -> tuple[list[Out], list[str]]:
    """A main document's window to commit (or compared with D86's), and the whole kept apart."""
    url = filing_document_url(cik, accession, raw)
    body, kind = _get(held, url, stem, raw)
    if not body:
        raise Refused(f"not recorded: {stem}: {raw} is empty")
    at = f"{stem}_{accession.dashed}_{raw}"
    whole = Out(at, url, body, None, True)
    if not raw.casefold().endswith(SUFFIXES):  # the staff action's PDF: never committed
        said = f"{stem}: {at}: kept in .scratch/reading only, {kind or 'no content type'}"
        return [whole], [said, line(f".scratch/reading/{at}", body, kind)]
    cut = window(body, WINDOW, html=is_html(raw))
    if not cut:
        raise Refused(f"not recorded: {stem}: {raw} has no cut point in its window")
    full: Fields = {"full_size": len(body), "full_sha256": hashlib.sha256(body).hexdigest()}
    part = Out(f"reading_{at}", url, cut, None if cut == body else full, False)
    kept, said = _kept_or_compared(part, kind, stem, f"settling_{at}", committed)
    return [*kept, whole], [said, line(f".scratch/reading/{at}", body, kind)]


def _stop(problems: list[str]) -> None:
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        raise SystemExit(1)


def record_reading(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Every case's record and filings, then their files, then the writing, only once every check
    has passed. Returns how many files were committed and their bytes in all."""
    held = _Held(transport)
    outs: list[Out] = []
    lines: list[str] = []
    problems: list[str] = []
    plans: list[tuple[ReadingCase, tuple[Filing, ...]]] = []
    for case in CASES:  # the records first, so a refusal they decide costs no filing
        try:
            record, found, said = _record(case, held, committed)
            plans.append((case, filings_of(case, record)))
            outs += found
            lines += said
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {case.stem}: {type(error).__name__}: {error}")
    _stop(problems)
    for case, filings in plans:
        try:
            found, said = fetch(case, filings, held, committed)
            outs += found
            lines += said
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {case.stem}: {type(error).__name__}: {error}")
    files = [out for out in outs if not out.scratch]
    kept = [out for out in outs if out.scratch]
    problems += [f"{out.name} exists already" for out in files if committed(out.name) is not None]
    problems += [
        f".scratch/reading/{o.name} exists already" for o in kept if (SCRATCH / o.name).exists()
    ]
    total = sum(len(out.body) for out in files)
    if total > CAP:
        problems.append(f"{total:,} bytes in {len(files)} files, over {CAP:,}")
    _stop(problems)
    whole = sum(len(out.body) for out in kept)
    lines.append(
        f"{len(files)} files, {total:,} bytes in {EDGAR}, "
        f"{len(kept)} documents, {whole:,} bytes in .scratch/reading"
    )
    print(*lines, sep="\n")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for out in kept:
        (SCRATCH / out.name).write_bytes(out.body)
    for out in files:
        write_raw(out.name, out.body, out.url, fields=out.fields)
    return len(files), total

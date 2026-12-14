"""The auditor-change and going-concern documents (D87), recorded by record_fixtures.py's warnings
selector. For each of the fourteen companies list_red_flags is tested on, it confirms the CIK from
the SEC's own record, plans on the committed record with the tool's own functions, asks EFTS what
the tool asks, and fetches every document the search matched in each filing the tool could read on
any day (an auditor's letter never), each whole and kept sparse: the passages around its anchors at
the record margins (reader/passages.py), their offsets, its size and hash in the manifest. Nothing
is written unless every gate passes. A document over the transport's 50 MiB cap is skipped."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

import httpx
from record_routes import RouteExample, _confirmed, _problem, _Record
from record_settling import SUFFIXES, Committed, Fields, File, Refused, WriteRaw, _Served, _stop

from listinglens.core.errors import IngestionError, ResponseTooLarge
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.search import FullTextHit
from listinglens.flags.notice_search import NoticeQuery
from listinglens.flags.warning_search import (
    WarningPlan,
    auditor_plan,
    auditor_query,
    auditor_search_needed,
    going_concern_plan,
    going_concern_query,
    going_concern_search_needed,
    is_letter,
)
from listinglens.ingestion.endpoints import (
    full_text_search_url,
    submissions_overflow_url,
    submissions_url,
)
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.transport import EdgarTransport
from listinglens.reader import passage_words as pw
from listinglens.reader.passages import anchor_hits, passages, pieces, rebuild, sparse

CAP = 10_000_000  # bytes written in all (ruling 10 of D87); past it, Austin decides
EFTS = "https://efts.sec.gov/"
AUDITOR, CONCERN = "auditor", "going_concern"  # each search's tag, in its file names
ANCHORS = {AUDITOR: pw.AUDITOR_ANCHORS, CONCERN: pw.GOING_CONCERN_ANCHORS}


class WarningCompany(NamedTuple):
    stem: str
    cik: str
    words: str  # held, case ignored, by the SEC's name for the company or one of its former names


COMPANIES = (
    WarningCompany("aacg", "0001420529", "ATA"),
    WarningCompany("agmh", "0001705402", "AGM GROUP"),
    WarningCompany("aixi", "0001935172", "XIAO-I"),
    WarningCompany("credit_suisse", "0001053092", "CREDIT SUISSE"),
    WarningCompany("lotus", "0001962746", "LOTUS TECH"),
    WarningCompany("luckin", "0001767582", "LUCKIN COFFEE"),
    WarningCompany("cnfinance", "0001733868", "CNFINANCE"),
    WarningCompany("ddc", "0001808110", "DDC ENTERPRISE"),
    WarningCompany("trans_american", "0001990446", "TRANS AMERICAN AQUACULTURE"),
    WarningCompany("ge", "0000040545", "GENERAL ELECTRIC"),
    WarningCompany("lcaa", "0001841024", "L CATTERTON ASIA ACQUISITION"),
    WarningCompany("puda", "0001162747", "PUDA COAL"),
    WarningCompany("coinbase", "0001679788", "COINBASE GLOBAL"),
    WarningCompany("lucid", "0001811210", "LUCID"),
)


class _Kept:
    """The transport, keeping only the search pages' exact bytes, so no document stays in memory
    past its own reading, and counting every byte it was sent."""

    def __init__(self, transport: EdgarTransport) -> None:
        self._transport = transport
        self.pages: dict[str, bytes] = {}
        self.downloaded = 0

    def get(self, url: str) -> httpx.Response:
        response = self._transport.get(url)
        self.downloaded += len(response.content)
        if response.status_code == 200 and url.startswith(EFTS):
            self.pages[url] = response.content
        return response


class Wanted(NamedTuple):
    accession: AccessionNumber
    document: str
    tags: frozenset[str]  # the searches that read it, whose anchors its passages are kept for


def committed_record(company: WarningCompany, committed: Committed) -> IssuerRecord:
    """The committed record, every overflow page it lists included, as the tests serve it."""
    cik = Cik.parse(company.cik)
    name = f"submissions_{company.stem}.json"
    body = committed(name)
    if body is None:
        raise Refused(f"not recorded: {company.stem}: {name} is not committed")
    bodies = {submissions_url(cik): body}
    for page in _Record.model_validate_json(body).filings.files:
        held = committed(page.name)
        if held is None:
            raise Refused(f"not recorded: {company.stem}: {page.name} is not committed")
        bodies[submissions_overflow_url(cik, page.name)] = held
    return IngestionService(_Served(bodies)).issuer_record(_resolved(company))


def _resolved(company: WarningCompany) -> ResolvedCompany:
    cik = Cik.parse(company.cik)
    return ResolvedCompany(cik=cik, issuer_name=company.stem, ref=CompanyRef(cik=cik))


def confirm(company: WarningCompany, kept: _Kept) -> str:
    """The confirmation line, once the SEC's own record names the company at its CIK."""
    response = kept.get(submissions_url(Cik.parse(company.cik)))
    if response.status_code != 200:
        raise Refused(f"not confirmed: {company.stem}: its record is {response.status_code}")
    record = _Record.model_validate_json(response.content)
    example = RouteExample(company.stem, company.cik, company.words, None)
    problem = _problem(example, record, {})
    if problem is not None:
        raise Refused(f"not confirmed: {company.stem}: {problem}")
    return _confirmed(example, record)


def _pages(stem: str, tag: str, query: NoticeQuery, kept: _Kept) -> list[File]:
    """The search's pages, as the repository asked for them: the builder's own URLs."""
    files: list[File] = []
    for offset in range(0, query.window, 100):
        url = full_text_search_url(
            query.query, forms=query.forms, ciks=query.ciks, from_offset=offset
        )
        if url in kept.pages:
            tail = "" if offset == 0 else f"_from{offset}"
            files.append((f"efts_{tag}_{stem}{tail}.json", url, kept.pages[url], None))
    return files


def search(
    company: WarningCompany, record: IssuerRecord, kept: _Kept
) -> tuple[list[File], dict[str, Wanted], list[str]]:
    """Each search the record needs, planned at any cutoff with no limit: its pages, the documents
    it would read, by accession and name, and a line for each search."""
    service = IngestionService(kept)
    cik = Cik.parse(company.cik)
    files: list[File] = []
    wanted: dict[str, Wanted] = {}
    lines: list[str] = []
    searches = (
        (AUDITOR, auditor_search_needed, auditor_query, _auditor_all),
        (CONCERN, going_concern_search_needed, going_concern_query, _concern_all),
    )
    for tag, needed, query_of, plan_of in searches:
        if not needed(record, date.max):
            lines.append(f"{company.stem}: {tag} search not needed")
            continue
        query = query_of(cik)
        found = service.search_documents(
            query.query, forms=query.forms, ciks=query.ciks, window=query.window
        )
        if found.truncated:
            raise Refused(f"not recorded: {company.stem}: the {tag} search fills its window")
        files += _pages(company.stem, tag, query, kept)
        plan = plan_of(record, found.hits)
        for name, accession in _documents(plan, found.hits):
            key = f"{accession.dashed} {name}"
            held = wanted.get(key)
            tags = frozenset({tag}) | (frozenset() if held is None else held.tags)
            wanted[key] = Wanted(accession, name, tags)
        lines.append(
            f"{company.stem}: {tag} search: {len(found.hits)} hits, {len(plan.to_read)} filings "
            f"to read, {len(plan.not_in_record)} outside its record"
        )
    return files, wanted, lines


def _auditor_all(record: IssuerRecord, hits: Sequence[FullTextHit]) -> WarningPlan:
    return auditor_plan(record, hits, date.max, limit=len(hits))


def _concern_all(record: IssuerRecord, hits: Sequence[FullTextHit]) -> WarningPlan:
    return going_concern_plan(record, hits, date.max, len(hits), len(hits))


def _documents(plan: WarningPlan, hits: Sequence[FullTextHit]) -> list[tuple[str, AccessionNumber]]:
    """Each document the plan reads, then every other document of its filing the search matched, by
    name, a 6-K's cover among them, so a later rule may read any of them (F1). The auditor's letter
    is never fetched."""
    found: list[tuple[str, AccessionNumber]] = []
    for read in plan.to_read:
        accession = read.filing.accession_no
        if read.document is not None:
            found.append((read.document, accession))
        matched = {
            hit.document_name
            for hit in hits
            if hit.accession == accession
            and not is_letter(hit)
            and hit.document_name != read.document
        }
        found += [(name, accession) for name in sorted(matched)]
    return found


def keep(stem: str, body: bytes, tags: frozenset[str]) -> tuple[bytes, Fields, str]:
    """What is kept of a body, its fields and hits by anchor, once its rebuild reads the same."""
    anchors = tuple(anchor for tag in sorted(tags) for anchor in ANCHORS[tag])
    spans = pieces(body, anchors)
    kept = sparse(body, spans)
    rebuilt = rebuild(len(body), spans, kept)
    hits = anchor_hits(body, anchors)
    at = (hits, pw.RECORD_BEFORE, pw.RECORD_AFTER)
    if anchor_hits(rebuilt, anchors) != hits or passages(rebuilt, *at) != passages(body, *at):
        raise Refused(f"not recorded: {stem}: a rebuilt body reads differently")
    fields: Fields = {
        "full_size": len(body),
        "full_sha256": hashlib.sha256(body).hexdigest(),
        "pieces": [[start, end - start] for start, end in spans],
        "anchors": [tag for tag in sorted(tags)],
    }
    named = (f"{pw.ANCHOR_NAMES[anchor]} {len(anchor_hits(body, (anchor,)))}" for anchor in anchors)
    return kept, fields, ", ".join(named)


def fetch(
    company: WarningCompany, wanted: dict[str, Wanted], kept: _Kept
) -> tuple[list[File], list[str]]:
    """Each wanted document fetched whole and kept sparse, with a line for each, one at a time."""
    service = IngestionService(kept)
    files: list[File] = []
    lines: list[str] = []
    for doc in wanted.values():
        what = f"{company.stem}: {doc.accession.dashed} {doc.document}"
        try:
            raw = service.primary_document(_resolved(company), doc.accession, doc.document)
        except ResponseTooLarge:
            lines.append(f"skipped: {what}: over the transport's cap, response_too_large")
            continue
        if not raw.document_name.casefold().endswith(SUFFIXES):
            raise Refused(f"not recorded: {what} is not HTML or text")
        if not raw.content:
            raise Refused(f"not recorded: {what} is empty")
        body, fields, hits = keep(company.stem, raw.content, doc.tags)
        name = f"warning_{company.stem}_{doc.accession.dashed}_{raw.document_name}"
        files.append((name, raw.url, body, fields))
        lines.append(f"{what}: {len(raw.content):,} bytes, {hits}, {len(body):,} kept")
    return files, lines


def record_warnings(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Every company confirmed and searched, then its documents, then the writing. Returns how many
    files were written and their bytes in all (the manifest aside)."""
    kept = _Kept(transport)
    files: list[File] = []
    problems: list[str] = []
    lines: list[str] = []
    found: list[tuple[WarningCompany, dict[str, Wanted]]] = []
    for company in COMPANIES:  # the searches first, so a refusal they decide costs no document
        try:
            lines.append(confirm(company, kept))
            pages, wanted, said = search(company, committed_record(company, committed), kept)
            files += pages
            lines += said
            found.append((company, wanted))
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {company.stem}: {type(error).__name__}: {error}")
    _stop(problems)
    for company, wanted in found:
        try:
            documents, said = fetch(company, wanted, kept)
            files += documents
            lines += said
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {company.stem}: {type(error).__name__}: {error}")
    problems += [f"{name} exists already" for name, *_ in files if committed(name) is not None]
    total = sum(len(body) for _, _, body, _ in files)
    if total > CAP:
        largest = sorted(files, key=lambda file: -len(file[2]))[:10]
        problems.append(f"{total:,} bytes in {len(files)} files, over {CAP:,}. The largest:")
        problems += [f"  {len(body):,} {name}" for name, _, body, _ in largest]
    _stop(problems)
    print(*lines, sep="\n")
    print(f"downloaded: {kept.downloaded:,} bytes")
    for name, url, body, fields in files:
        write_raw(name, body, url, fields=fields)
    return len(files), total

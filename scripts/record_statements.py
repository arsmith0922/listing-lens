"""The statement recordings (D97), recorded by scripts/record_fixtures.py's statements selector: the
index page of each filing the settle step reads that has none, and the filings statement_cases names
beside them, each main document the one its filing's page types as its form. A main document of at
most 400,000 bytes is committed whole, so an exhibit-only one is complete, and a longer one as the
usual window. Each is kept whole in .scratch/statements/, with its counts printed. Then
classify_pathway and list_red_flags run for Fitness Fanatics at DAY over the same answers, and any
other answer they ask for is recorded too. Every failure writes nothing, and one a record decides
comes before any filing is fetched. One line is printed for each file."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple

from reading_cases import DAY, Refused
from record_abandonment import _Client, _Day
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
from statement_cases import (
    CNFINANCE,
    FITNESS,
    OTHERS,
    SETTLED,
    STEPPED,
    Statement,
    confirm_cik,
    confirm_stepped,
    fitness_statements,
    tool_file,
    typed_file,
)
from statement_counts import counts, counts_line

from listinglens.core.errors import IngestionError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.extraction.service import ExtractionService
from listinglens.ingestion.endpoints import filing_document_url
from listinglens.ingestion.facts_repository import CompanyFactsRepository
from listinglens.ingestion.nasdaq_directory import NasdaqDirectoryRepository
from listinglens.ingestion.payloads.index_page import index_page_name, parse_index_page
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.transport import EdgarTransport
from listinglens.reader.window import is_html, window
from listinglens.standards.loader import load_ruleset
from listinglens.tools.args import ClassifyPathwayArgs, ListRedFlagsArgs
from listinglens.tools.service import ToolService

SCRATCH = Path(__file__).resolve().parent.parent / ".scratch" / "statements"  # ignored by git
WHOLES: Final = ".scratch/statements"
LIMIT: Final = 400_000  # bytes: a main document this long or shorter is committed whole
Step = tuple[str, Callable[[], None]]  # a company, and one thing done for it


class _Run(NamedTuple):
    """What the run holds so far: the answers, the files in order and the lines printed."""

    held: _Held
    committed: Committed
    outs: list[Out]
    lines: list[str]

    def commit(self, name: str, url: str, body: bytes, whole: bytes | None = None) -> None:
        """A file to commit, and its line: the exact bytes EDGAR returned, or a cut of whole."""
        full: Fields | None = None
        if whole is not None and body != whole:
            full = {"full_size": len(whole), "full_sha256": hashlib.sha256(whole).hexdigest()}
        self.outs.append(Out(name, url, body, full, False))
        self.lines.append(line(f"{EDGAR}/{name}", body, self.held.answers[url][2]))

    def keep(self, name: str, url: str, body: bytes) -> None:
        """A file kept in .scratch/statements/ only, and its line."""
        self.outs.append(Out(name, url, body, None, True))
        self.lines.append(line(f"{WHOLES}/{name}", body, self.held.answers[url][2]))


def _each(steps: Iterable[Step]) -> None:
    """Every step in order, then a stop with every reason when any was refused."""
    problems: list[str] = []
    for stem, step in steps:
        try:
            step()
        except Refused as refused:
            problems.append(str(refused))
        except IngestionError as error:
            problems.append(f"not recorded: {stem}: {type(error).__name__}: {error}")
    _stop(problems)


def _page(case: Statement, run: _Run) -> str:
    """The filing's index page, read from the fixtures when it is committed and fetched when not,
    and the file it types as the filing's form."""
    cik, accession = Cik.parse(case.cik), AccessionNumber.parse(case.accession)
    url = filing_document_url(cik, accession, index_page_name(accession))
    if case.page is not None:
        body = run.committed(case.page)
        if body is None:
            raise Refused(f"not recorded: {case.stem}: {case.page} is not committed")
    else:
        body, _ = _get(run.held, url, case.stem, f"the index page of {case.accession}")
        if case.keep == "apart":
            run.keep(f"indexpage_{case.at}.htm", url, body)
        else:
            run.commit(f"statement_indexpage_{case.at}.htm", url, body)
    confirm_cik(case, body)
    return typed_file(case, parse_index_page(body, url, accession))


def filing(case: Statement, run: _Run) -> None:
    """The filing's index page, then its main document unless only the page is wanted."""
    raw = _page(case, run)
    at, stem = f"{case.at}_{raw}", case.stem
    start = run.committed(f"settling_{at}")
    if case.keep in ("page", "whole") and start is None:
        raise Refused(f"not recorded: {stem}: settling_{at} is not committed")
    if case.keep == "page":
        return
    url = filing_document_url(Cik.parse(case.cik), AccessionNumber.parse(case.accession), raw)
    body, _ = _get(run.held, url, stem, raw)
    if not body:
        raise Refused(f"not recorded: {stem}: {raw} is empty")
    if case.keep == "whole" and start is not None and not body.startswith(start):
        raise Refused(f"not recorded: {stem}: {raw} does not begin with settling_{at}")
    if case.keep == "record":
        cut = body if len(body) <= LIMIT else window(body, WINDOW, html=is_html(raw))
        if not cut:
            raise Refused(f"not recorded: {stem}: {raw} has no cut point in its window")
        run.commit(f"statement_{at}", url, cut, body)
    run.keep(at, url, body)
    run.lines.append(counts_line(f"{WHOLES}/{at}", counts(body)))


def _tools(run: _Run) -> None:
    """Both tools for Fitness Fanatics at DAY. What classify_pathway answers is printed and refuses
    nothing, and each answer they ask for that the run does not commit yet is committed whole."""
    stem, client = FITNESS.stem, _Client(run.held, FITNESS.stem)
    tools = ToolService(
        ingestion=IngestionService(client),
        extraction=ExtractionService(CompanyFactsRepository(client)),
        directory=NasdaqDirectoryRepository(client),
        ruleset=load_ruleset(),
        clock=_Day(),
    )
    answer = tools.classify_pathway(ClassifyPathwayArgs(cik=FITNESS.cik))
    tools.list_red_flags(ListRedFlagsArgs(cik=FITNESS.cik))
    known = {out.url for out in run.outs if not out.scratch}
    more = [url for url in dict.fromkeys(client.asked) if url not in known]
    reads: list[str | None] = [answer.outcome, answer.route]
    reads.append(None if answer.candidates is None else answer.candidates.why)
    run.lines.append(
        f"{stem}: at {DAY} classify_pathway answers {' '.join(filter(None, reads))}, "
        f"stage {answer.stage or 'none'}"
    )
    run.lines.append(f"{stem}: it and list_red_flags asked for {len(more)} more")
    for url in more:
        run.commit(tool_file(FITNESS, url), url, run.held.answers[url][1])


def refusals(outs: Iterable[Out], committed: Committed) -> list[str]:
    """Why nothing is written though every filing passed: a file is there already, or the files to
    commit are over the cap."""
    kept = [out for out in outs if not out.scratch]
    apart = [out for out in outs if out.scratch]
    problems = [f"{out.name} exists already" for out in kept if committed(out.name) is not None]
    problems += [f"{WHOLES}/{o.name} exists already" for o in apart if (SCRATCH / o.name).exists()]
    total = sum(len(out.body) for out in kept)
    if total > CAP:
        problems.append(f"{total:,} bytes in {len(kept)} files, over {CAP:,}")
    return problems


def record_statements(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Both records first, then each filing, then the tools, then the writing, only once every
    check has passed. Returns how many files were committed and their bytes in all."""
    run = _Run(_Held(transport), committed, [], [])
    statements: list[Statement] = []

    def fitness() -> None:
        record, found, said = _record(FITNESS, run.held, committed)
        statements.extend(fitness_statements(record))
        run.outs.extend(found)
        run.lines.extend(said)

    def stepped() -> None:
        confirm_stepped(_record(CNFINANCE, run.held, committed)[0])

    _each([(FITNESS.stem, fitness), (CNFINANCE.stem, stepped)])
    cases = (*SETTLED, *STEPPED, *statements, *OTHERS)
    _each((case.stem, partial(filing, case, run)) for case in cases)
    _each([(FITNESS.stem, partial(_tools, run))])
    _stop(refusals(run.outs, committed))
    kept, apart = [o for o in run.outs if not o.scratch], [o for o in run.outs if o.scratch]
    total, whole = sum(len(o.body) for o in kept), sum(len(o.body) for o in apart)
    run.lines.append(
        f"{len(kept)} files, {total:,} bytes in {EDGAR}, "
        f"{len(apart)} files, {whole:,} bytes in {WHOLES}"
    )
    print(*run.lines, sep="\n")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for out in apart:
        (SCRATCH / out.name).write_bytes(out.body)
    for out in kept:
        write_raw(out.name, out.body, out.url, fields=out.fields)
    return len(kept), total

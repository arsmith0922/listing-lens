"""Five new prospectuses (D98), recorded by scripts/record_fixtures.py's fresh selector for the live
run of the reading step. They were chosen after the word lists, the checks, the search rule and the
prompt were frozen, for what their covers and contents lists say, and none of our code had read
them. The five index pages are asked for first. Each must hold its company's CIK, type the one file
named here as 424B4 and give the filing date named here, and no document is asked for until all five
have passed. A page is committed as the exact bytes. A document is committed whole, compressed as
record_wholes compresses, and compared with what was fetched once decompressed again. A failure
writes nothing. One line is printed for each file, and nothing of what our section reader would make
of a document, because the live run measures that."""

from __future__ import annotations

import hashlib
import lzma
import re
from collections.abc import Iterator
from functools import partial
from typing import Final, NamedTuple

from reading_cases import Refused
from record_reading import EDGAR, Committed, Fields, Out, WriteRaw, _get, _Held, _stop, line
from record_statements import Step, _each, refusals
from record_wholes import _xz
from statement_cases import Statement, confirm_cik, typed_file

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url
from listinglens.ingestion.payloads.index_page import index_page_name, parse_index_page
from listinglens.ingestion.transport import EdgarTransport

FORM: Final = "424B4"
_FILED: Final = re.compile(  # as each of the 40 index pages recorded before gives it, once
    rb'<div class="infoHead">Filing Date</div>\s*'
    rb'<div class="info">([0-9]{4}-[0-9]{2}-[0-9]{2})</div>'
)


class Fresh(NamedTuple):
    stem: str
    cik: str
    accession: str
    raw: str  # the one file its index page must type as 424B4
    filed: str  # the filing date its index page must give

    @property
    def at(self) -> str:
        return f"{self.stem}_{self.accession}"

    @property
    def number(self) -> AccessionNumber:
        return AccessionNumber.parse(self.accession)

    def url(self, name: str) -> str:
        return filing_document_url(Cik.parse(self.cik), self.number, name)

    @property
    def page(self) -> str:
        return self.url(index_page_name(self.number))

    @property
    def statement(self) -> Statement:
        """The case as the statement recorder's checks take it: no record of ours names the filing,
        so its page must hold the CIK."""
        return Statement(self.stem, self.cik, self.accession, FORM, typed=self.raw, in_record=False)


FRESH: Final = (
    Fresh("xiangtai", "0001735556", "0001144204-19-008850", "tv513951_424b4.htm", "2019-02-19"),
    Fresh("nip_group", "0001966233", "0001104659-24-082834", "tm233357-31_424b4.htm", "2024-07-26"),
    Fresh("pony_ai", "0001969302", "0001104659-24-123680", "tm2310344-35_424b4.htm", "2024-11-27"),
    Fresh("darkiris", "0002058584", "0001641172-25-022921", "form424b4.htm", "2025-08-11"),
    Fresh(
        "spacex",
        "0001181412",
        "0001628280-26-042639",
        "spaceexplorationtechnologi.htm",
        "2026-06-12",
    ),
)


def filing_dates(page: bytes) -> list[str]:
    """Every filing date the index page gives. The page parser reads the document tables only."""
    return [found.decode("ascii") for found in _FILED.findall(page)]


def _fetched(case: Fresh, held: _Held) -> None:
    _get(held, case.page, case.stem, f"the index page of {case.accession}")


def _typed(case: Fresh, page: bytes) -> None:
    typed_file(case.statement, parse_index_page(page, case.page, case.number))


def _dated(case: Fresh, page: bytes) -> None:
    found = filing_dates(page)
    if found != [case.filed]:
        said = f"gives {', '.join(found) or 'no date'} as its filing date, not {case.filed}"
        raise Refused(f"not recorded: {case.stem}: the index page of {case.accession} {said}")


def _pages(held: _Held) -> Iterator[Step]:
    """Each index page asked for, then its three checks when it came back as a 200. _each takes one
    step and runs it before it takes the next, so the answer is there to be checked."""
    for case in FRESH:
        yield case.stem, partial(_fetched, case, held)
        status, page, _ = held.answers.get(case.page, (0, b"", None))
        if status == 200:
            yield case.stem, partial(confirm_cik, case.statement, page)
            yield case.stem, partial(_typed, case, page)
            yield case.stem, partial(_dated, case, page)


def _document(case: Fresh, held: _Held, outs: list[Out], lines: list[str]) -> None:
    """The company's two files to commit and their lines, once its document has passed."""
    url = case.url(case.raw)
    body, _ = _get(held, url, case.stem, case.raw)
    if not body:
        raise Refused(f"not recorded: {case.stem}: {case.raw} is empty")
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(f"not recorded: {case.stem}: {case.raw} is not UTF-8") from None
    packed = _xz(body)
    if lzma.decompress(packed) != body:
        raise Refused(f"not recorded: {case.stem}: {case.raw} is not the same once decompressed")
    _, page, kind = held.answers[case.page]
    listing, name = f"fresh_indexpage_{case.at}.htm", f"fresh_{case.at}_{case.raw}.xz"
    digest = hashlib.sha256(body).hexdigest()
    fields: Fields = {"compression": "xz", "whole_size": len(body), "whole_sha256": digest}
    outs += [Out(listing, case.page, page, None, False), Out(name, url, packed, fields, False)]
    lines += [
        f"{line(f'{EDGAR}/{listing}', page, kind)}, filed {', '.join(filing_dates(page))}",
        f"{EDGAR}/{name}: {len(packed):,} bytes, sha256 {hashlib.sha256(packed).hexdigest()}, "
        f"from {len(body):,} bytes, sha256 {digest}",
    ]


def record_fresh(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """The five pages and their checks, then the five documents, then the writing, only once every
    check has passed. Returns how many files were committed and their bytes in all."""
    held = _Held(transport)
    outs: list[Out] = []
    lines: list[str] = []
    _each(_pages(held))
    _each((case.stem, partial(_document, case, held, outs, lines)) for case in FRESH)
    _stop(refusals(outs, committed))
    print(*lines, sep="\n")
    for out in outs:
        write_raw(out.name, out.body, out.url, fields=out.fields)
    return len(outs), sum(len(out.body) for out in outs)

"""The read step (D97) on every recorded company. classify_pathway runs whole through the real
service, what its settle step gave is caught, and the read step goes on from there, with the whole
prospectuses served in place of their first parts. Each oracle is written by hand: the filing, its
form and its day from the company's record, the file from the filing's own index page, the number
of sections from tests/statement_oracles.py, and the reason from D94, D96 and the documents.

Three days read a document that is committed as its first part only, which ends before the places
its contents link to: CNFinance's No. 3, Hacker Interstellar's F-1 and ATA's F-1/A. Their
contents_not_linked is the part's reason and not the document's. AGM Group's F-1/A is a part too,
but its whole table of contents is in it, printed with no link, so there it is the document's."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

import pytest

from listinglens.domain.company import ResolvedCompany
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url
from listinglens.ingestion.payloads.index_page import index_page_name
from listinglens.ingestion.service import IngestionService
from listinglens.reader.quotes import Where, locate_passage, verify_passage
from listinglens.reader.sections import section_text
from listinglens.routes.document import NotRead
from listinglens.routes.models import RouteResult, SettlingDocument
from listinglens.tools import service as tool_service
from listinglens.tools.args import ClassifyPathwayArgs
from listinglens.tools.project_route import Form25Lookup, Lookup
from listinglens.tools.settle_step import SettleStep, settle_step
from listinglens.tools.statement_step import StatementRead, statement_step
from tests.abandonment_stack import BUSY, LAFAYETTE, lafayette_routes, recorded_search
from tests.conftest import Route, RoutedTransport
from tests.reading_stack import CIKS as READING
from tests.settle_stack import SETTLE_CIKS
from tests.statement_stack import Answer, whole_routes
from tests.test_tools_step_back_recorded import routes
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

FITNESS = 2065232
NUMBERS = {
    **CIKS, **ROUTE_CIKS, **SETTLE_CIKS, **READING,
    "lafayette": LAFAYETTE, "fitness_fanatics": FITNESS,
}  # fmt: skip


class Settled(NamedTuple):
    """What classify_pathway's own settle step was given, and what it gave."""

    ingestion: IngestionService
    company: ResolvedCompany
    result: RouteResult
    step: SettleStep
    earlier: tuple[SettlingDocument, ...]


@contextmanager
def classified(
    tmp_path: Path, cik: int, on: str, over: dict[str, Route] | None = None
) -> Iterator[tuple[Settled, RoutedTransport]]:
    caught: list[Settled] = []

    def catching(
        ingestion: IngestionService,
        company: ResolvedCompany,
        result: RouteResult,
        ipo: Lookup,
        form25: Sequence[Form25Lookup],
        earlier: tuple[SettlingDocument, ...],
    ) -> tuple[RouteResult, SettleStep]:
        done, step = settle_step(ingestion, company, result, ipo, form25, earlier)
        caught.append(Settled(ingestion, company, done, step, earlier))
        return done, step

    served = {**routes(), **lafayette_routes(), **whole_routes(cik), **(over or {})}
    start = datetime.fromisoformat(f"{on}T12:00:00").replace(tzinfo=UTC)
    with (
        pytest.MonkeyPatch.context() as patch,
        recorded_service(tmp_path, overrides=served, start=start) as (service, routed, _),
    ):
        patch.setattr(tool_service, "settle_step", catching)
        service.classify_pathway(ClassifyPathwayArgs(cik=str(cik)))
        (settled,) = caught
        yield settled, routed


class Doc(NamedTuple):
    """A company that is read: its filing, the file read and the number of its sections, or the
    reason its document gave. Then each statement stepped over, whether the record names the file,
    and what is known of an SEC order."""

    form: str
    filing: str
    filed: str
    document: str
    sections: int | str
    past: tuple[str, ...] = ()
    named: bool = True
    abandonment: str = "not_needed"


def seen(answer: Answer) -> Doc | str:
    if isinstance(answer, NotRead):
        return answer.reason
    main = answer.main
    assert main is not None and main.sequence == 1
    choice = main.choice
    assert (choice.role == "final_prospectus") == (choice.filing.form_type == "424B4")
    return Doc(
        choice.filing.form_type,
        choice.filing.accession_no.dashed,
        choice.filing.filed_date.isoformat(),
        main.document,
        len(answer.sections.sections) if isinstance(answer, StatementRead) else answer.reason,
        tuple(each.accession_no.dashed for each in choice.passed_over),
        main.named_by_record,
        choice.abandonment,
    )


LATE = "2026-12-19"
OCTOBER = "2026-10-31"
WHOLE = {
    "luckin": Doc("424B4", "0001047469-19-003174", "2019-05-17", "a2238747z424b4.htm", 29),
    "aixi": Doc("424B4", "0001213900-23-019350", "2023-03-13", "f424b40323_xiaoicorp.htm", 31),
    "aacg": Doc("424B4", "0001145549-08-000165", "2008-01-29", "h00839b4e424b4.htm", 30),
    "agmh": Doc("424B4", "0001213900-18-002113", "2018-02-20", "f424b4022018_agmgroup.htm", 29),
    "cnfinance": Doc("424B4", "0001193125-18-320893", "2018-11-07", "d544187d424b4.htm", 34),
    "ddc": Doc("424B4", "0001213900-23-088829", "2023-11-20", "f424b41123_ddc.htm", 28),
    "hacker_interstellar": Doc(
        "F-1/A", "0001213900-26-128116", "2026-12-10", "ea0243202-22.htm", 27
    ),
    "jingrui_wang_pu": Doc(
        "F-1/A", "0001104659-26-125497", "2026-11-12", "tm2611036d2_f1a.htm", 26
    ),
    "guitar_group": Doc(
        "F-1/A", "0001185185-26-005604", "2026-11-25", "guitarf1a1111726.htm", 27
    ),
    "fitness_fanatics": Doc(
        "F-1/A", "0001493152-26-049736", "2026-11-03", "formf-1a.htm", 29,
        ("0001493152-26-053883",),
    ),
}  # fmt: skip
IN_DECEMBER = ("hacker_interstellar", "jingrui_wang_pu", "guitar_group", "lafayette",
               "fitness_fanatics")  # fmt: skip
COMPANIES: dict[str, Doc | str] = {
    **WHOLE,
    "trans_american": "not_settled",
    "ge": "no_entry",
    "credit_suisse": "no_entry",
    "lafayette": "entry_abandoned",
    **dict.fromkeys(
        ("lcaa", "lotus", "puda", "coinbase", "lucid", "spotify", "amplitude"), "route_not_read"
    ),
}


@pytest.mark.parametrize("stem", list(COMPANIES))
def test_each_recorded_company_is_read_or_not_as_its_oracle(tmp_path: Path, stem: str) -> None:
    assert set(COMPANIES) == set(NUMBERS) and len(COMPANIES) == 21  # none is left out
    on = LATE if stem in IN_DECEMBER else OCTOBER
    with classified(tmp_path, NUMBERS[stem], on) as (settled, _):
        assert seen(statement_step(*settled)) == COMPANIES[stem]


UNLINKED = "contents_not_linked"
S1A = Doc("S-1/A", "0001654954-25-003034", "2025-03-19", "lafa_s1a.htm", 26)
DAYS: dict[str, tuple[str, str, Doc | str]] = {
    "withdrawn": ("fitness_fanatics", "2026-08-13", "entry_withdrawn"),
    "abandoned, before the next registration": (
        "jingrui_wang_pu", "2026-07-10", "entry_abandoned",
    ),
    "drafts only": ("aixi", "2022-12-19", "no_entry"),
    "the day before the order": ("lafayette", "2026-08-06", S1A),
    "the search for the order failing": (
        "lafayette", LATE, S1A._replace(abandonment="unavailable"),
    ),
    "in registration": (
        "ddc", "2023-11-16",
        Doc("F-1/A", "0001213900-23-087762", "2023-11-16", "ff12023a7_ddc.htm", 28),
    ),
    "the part ends before ATA's places": (
        "aacg", "2008-01-28",
        Doc("F-1/A", "0001145549-08-000147", "2008-01-28", "h00839a2fv1za.htm", UNLINKED),
    ),
    "contents printed without links": (
        "agmh", "2017-11-25",
        Doc("F-1/A", "0001213900-17-012457", "2017-11-21", "ff12017a7_agmgroup.htm", UNLINKED),
    ),
    "one step back, and the part ends before its places": (
        "cnfinance", "2018-11-02",
        Doc("F-1/A", "0001193125-18-314099", "2018-10-31", "d544187df1a.htm", UNLINKED,
            ("0001193125-18-317180",)),
    ),
    # The record names ea024320208ex-fee_hacker.htm, the fee exhibit.
    "the record names an exhibit, and the part ends before its places": (
        "hacker_interstellar", "2026-02-13",
        Doc("F-1", "0001213900-26-015852", "2026-02-13", "ea0243202-08.htm", UNLINKED,
            named=False),
    ),
}  # fmt: skip


@pytest.mark.parametrize("why", list(DAYS))
def test_each_other_day_is_read_or_not_as_its_oracle(tmp_path: Path, why: str) -> None:
    stem, on, expected = DAYS[why]
    failing = "failing" in why
    over: dict[str, Route] = {recorded_search("lafayette_energy"): BUSY} if failing else {}
    with classified(tmp_path, NUMBERS[stem], on, over) as (settled, _):
        assert seen(statement_step(*settled)) == expected


def test_fitness_fanatics_from_its_record_to_a_quote_of_its_risk_factors(tmp_path: Path) -> None:
    said = "We rely on our largest supplier in the supply of sports nutrition products."
    with classified(tmp_path, FITNESS, LATE) as (settled, _):
        read = statement_step(*settled)
    assert isinstance(read, StatementRead)
    (section,) = [each for each in read.sections.sections if each.kind == "risk_factors"]
    passage = (section.byte_start, section.byte_end)
    assert (section.label, passage) == ("RISK FACTORS", (350_420, 578_112))
    text = section_text(read.body, section)
    assert text is not None and (len(text), text.count(said)) == (123_590, 1)
    span = (text.index(said), text.index(said) + len(said))
    assert span == (829, 904)
    filing = read.main.choice.filing
    where = Where(filing.cik, filing.accession_no, read.main.document)
    quote = locate_passage(text, span, passage, where, section.label)
    assert quote is not None and quote.anchor_text == said and verify_passage(read.body, quote)
    assert quote.accession_no.dashed == "0001493152-26-049736"  # the one read, never the latest


def test_nothing_is_asked_for_while_the_cache_holds_the_document(tmp_path: Path) -> None:
    """In the same process, and in a second service on the same cache folder."""
    with classified(tmp_path, FITNESS, LATE) as (settled, routed):
        before = list(routed.requested)
        first = statement_step(*settled)
        assert isinstance(first, StatementRead) and routed.requested == before
    with classified(tmp_path, FITNESS, LATE) as (again, routed):
        assert statement_step(*again) == first
        assert routed.requested == []


def test_the_page_and_the_document_are_asked_for_once_each_with_an_empty_cache(
    tmp_path: Path,
) -> None:
    with classified(tmp_path / "one", FITNESS, LATE) as (settled, _):
        first = statement_step(*settled)
    served = {**routes(), **whole_routes(FITNESS)}
    with recorded_service(tmp_path / "two", overrides=served) as (service, routed, _):
        other = settled._replace(ingestion=service._ingestion)
        assert statement_step(*other) == first
    accession = AccessionNumber.parse("0001493152-26-049736")
    assert routed.requested == [
        filing_document_url(Cik.parse(FITNESS), accession, name)
        for name in (index_page_name(accession), "formf-1a.htm")
    ]

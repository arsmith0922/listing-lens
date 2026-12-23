"""classify_pathway stepping back on real statements (D97): Fitness Fanatics and CNFinance around
the day each filed an amendment with no prospectus, and Hacker Interstellar's first statement, whose
record names a fee exhibit. The notes and the places are copied by hand from the documents. Then
the memo of a company read one statement back, and the busiest call: Luckin's recorded answer with
three such amendments and every other lookup a call can make, counted and measured."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import (
    company_tickers_url,
    filing_document_url,
    filing_index_url,
    submissions_url,
)
from listinglens.ingestion.payloads.header import header_document_name
from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.facts import FactSet
from listinglens.memo.values_v2 import LookupValue, RouteValue
from listinglens.tools.args import ClassifyPathwayArgs
from listinglens.tools.models_route import ClassifyPathwayResult
from tests.abandonment_stack import (
    LAFAYETTE,
    Added,
    edited_record,
    lafayette_routes,
    order_page,
    page_url,
    search_url,
)
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.index_page_oracles import PAGES
from tests.memo_results_v2 import assemble_v2, texts_with
from tests.reading_stack import reading_routes
from tests.settle_stack import filed
from tests.statement_stack import statement_routes
from tests.test_server_text_limits import BUSIEST_CHARS
from tests.test_tools_form25_lookups import WARRANTS, form_row, raw_url, with_rows
from tests.tools_stack import recorded_service


def _bytes(name: str) -> bytes:
    return (EDGAR_FIXTURES_DIR / name).read_bytes()


def routes() -> dict[str, Route]:
    """Every recorded statement, record and index page of the companies below."""
    manifest = json.loads(_bytes("manifest.json"))
    pages = {e["url"]: _bytes(e["file"]) for e in manifest if e["file"] in PAGES.values()}
    return {**reading_routes(), **statement_routes(), **pages}


def classified(
    tmp_path: Path, on: str, overrides: dict[str, Route], **who: str
) -> tuple[ClassifyPathwayResult, list[str]]:
    start = datetime.fromisoformat(f"{on}T12:00:00").replace(tzinfo=UTC)
    with recorded_service(tmp_path, overrides=overrides, start=start) as (service, routed, _):
        result = service.classify_pathway(ClassifyPathwayArgs(**who))
    return result, list(routed.requested)


FITNESS, CNFINANCE, HACKER = "2065232", "1733868", "2070237"
FITNESS_NOTE = (
    "0001493152-26-053883",
    3624,
    "This Amendment No. 3 to the Registration Statement on Form F-1 (File No. 333-298340) is being "
    "filed solely for the purpose of filing certain updated exhibit to this registration statement "
    "on Form F-1, or the Registration Statement, and to amend and restate the exhibit index set "
    "forth in the",
)
CNFINANCE_NOTE = (
    "0001193125-18-317180",
    5245,
    "The Amendment No. 4 is being filed solely for the purpose of filing the Exhibit 1.1 to this "
    "registration statement on Form F-1 (file No. 333-226126), or the Registration Statement, and "
    "to amend and restate the exhibit index set forth in Part II of the registration Statement.",
)


class Day(NamedTuple):
    cik: str
    on: str
    filing: str  # the statement read
    name: str
    uses: int
    quoted: int  # where the sentence with "this is an initial public offering" starts
    past: tuple[tuple[str, int, str], ...]


DAYS = (
    Day(FITNESS, "2026-08-14", "0001493152-26-038172", "formf-1.htm", 3, 4136, ()),
    Day(FITNESS, "2026-11-23", "0001493152-26-049736", "formf-1a.htm", 3, 4168, ()),
    Day(FITNESS, "2026-11-24", "0001493152-26-049736", "formf-1a.htm", 3, 4168, (FITNESS_NOTE,)),
    Day(FITNESS, "2026-12-19", "0001493152-26-049736", "formf-1a.htm", 3, 4168, (FITNESS_NOTE,)),
    Day(CNFINANCE, "2018-11-01", "0001193125-18-314099", "d544187df1a.htm", 2, 5808, ()),
    Day(CNFINANCE, "2018-11-02", "0001193125-18-314099", "d544187df1a.htm", 2, 5808,
        (CNFINANCE_NOTE,)),
    Day(CNFINANCE, "2018-11-05", "0001193125-18-318460", "d544187df1a.htm", 2, 5808, ()),
    # Its record names the fee exhibit ea024320208ex-fee_hacker.htm on both days.
    Day(HACKER, "2026-02-13", "0001213900-26-015852", "ea0243202-08.htm", 2, 4394, ()),
    Day(HACKER, "2026-05-11", "0001213900-26-015852", "ea0243202-08.htm", 2, 4394, ()),
)  # fmt: skip


@pytest.mark.parametrize("day", DAYS, ids=lambda d: f"{d.cik}-{d.on}")
def test_each_day_reads_the_statement_that_holds_a_prospectus(tmp_path: Path, day: Day) -> None:
    result, asked = classified(tmp_path, day.on, routes(), cik=day.cik)
    assert result.route is not None and result.route.value == "traditional_ipo"
    assert result.stage == "in_registration"
    (document,) = result.settlement.documents
    assert (document.status, document.filing.accession_no, document.document) == (
        "read",
        day.filing,
        day.name,
    )
    (found,) = document.found
    assert (found.phrase, found.uses, found.quote.char_start) == (
        "this is an initial public offering",
        day.uses,
        day.quoted,
    )
    past = tuple(
        (each.filing.accession_no, each.note.char_start, each.note.anchor_text)
        for each in document.passed_over
    )
    assert past == day.past
    # The latest statement's page and typed document, then the one before it when it was read.
    cik = Cik.parse(day.cik)
    wanted = [*(accession for accession, *_ in past), day.filing]
    assert asked[1:] == [
        url
        for accession in map(AccessionNumber.parse, wanted)
        for url in (
            filing_document_url(cik, accession, f"{accession.dashed}-index.htm"),
            filing_document_url(cik, accession, day.name),
        )
    ]


NOTE = b"<p>This Amendment is an exhibit-only filing, to file Exhibit 5.1.</p>"
IPO = b"<p>This is an initial public offering of shares.</p><h1>RISK FACTORS</h1>"
FIRST, SECOND = "0001234567-25-000001", "0001234567-25-000002"


def two_statements(first: bytes, second: bytes) -> dict[str, Route]:
    """Lafayette's record with one registration of two statements, each served with its page."""
    cik = Cik.parse(LAFAYETTE)
    added = [
        Added(FIRST, "2025-01-06", "S-1", "333-1"),
        Added(SECOND, "2025-02-06", "S-1/A", "333-1"),
    ]
    record = edited_record("lafayette_energy", lambda _: False, added)
    return {
        submissions_url(cik): record,
        **filed(cik, AccessionNumber.parse(FIRST), "S-1", "s1.htm", first),
        **filed(cik, AccessionNumber.parse(SECOND), "S-1/A", "s1a.htm", second),
    }


def memo_of(overrides: dict[str, Route]) -> tuple[RouteValue, list[str], dict[str, list[str]]]:
    """The memo's route fact, the filings it cites, and each lookup fact's kind and filings."""
    facts: FactSet = build_fact_set_v2(assemble_v2(texts_with(LAFAYETTE, overrides))).facts

    def filings(keys: tuple[str, ...]) -> list[str]:
        cites = [facts.citations[key] for key in keys]
        return [str(c.accession_no) for c in cites if isinstance(c, SecRecordCite)]

    ((value, cited),) = [
        (f.value, filings(tuple(f.citations)))
        for f in facts.facts
        if isinstance(f.value, RouteValue)
    ]
    failed = {
        f"{f.value.lookup}.{f.value.error}": filings(tuple(f.citations))
        for f in facts.facts
        if isinstance(f.value, LookupValue)
    }
    return value, cited, failed


def test_the_memo_cites_the_earlier_statement_read_and_not_the_one_stepped_over() -> None:
    value, cited, failed = memo_of(two_statements(IPO, NOTE))
    assert (value.outcome, value.route, value.phrase) == (
        "route",
        "traditional_ipo",
        "this is an initial public offering",
    )
    assert FIRST in cited and SECOND not in cited and failed == {}


def test_the_memo_of_a_company_with_no_prospectus_shows_the_candidates_and_no_lookup() -> None:
    value, _, failed = memo_of(two_statements(NOTE, NOTE))
    assert (value.outcome, value.route, value.phrase) == ("candidates", None, None)
    assert value.reason == "offering_forms_alike" and failed == {}


def test_a_page_that_failed_is_the_memo_s_settlement_lookup_with_that_filing() -> None:
    latest = "0001654954-25-003034"  # Lafayette's own latest statement
    value, _, failed = memo_of({**lafayette_routes(), page_url(): (404, b"not found")})
    assert (value.outcome, failed) == (
        "candidates",
        {"settlement_document.filing_not_found": [latest]},
    )


LUCKIN = Cik.parse(1767582)
F1 = AccessionNumber.parse("0001047469-19-002450")  # its first statement
STAFF_ACTION = "9999999997-26-000099"


def busiest(back: int) -> dict[str, Route]:
    """Luckin's recorded filings with rows added that make every lookup of one call needed: as many
    exhibit-only amendments before it took effect, each CGL's of March 2026, whose note is the
    longest recorded, a merger communication, two Form 25s for warrants before its own, and five
    later registrations with an SEC staff action after them. A fourth Form 25 would be past the
    limit, and then no prospectus is read at all."""
    amended = [f"0001234567-19-00000{n}" for n in range(1, back + 1)]
    removed = [f"0001354457-19-00090{n}" for n in (1, 2)]
    others = [
        (f"0001234567-2{n}-00001{n}", f"202{n}-0{n + 1}-01", f"333-90{n}") for n in range(1, 6)
    ]
    rows = [
        *(form_row(a, f"2019-05-{6 + n:02d}", "F-1/A") | {"fileNumber": "333-230977"}
          for n, a in enumerate(amended, 1)),
        form_row("0001234567-19-000425", "2019-08-01", "425"),
        *(form_row(a, f"2019-09-0{n}") for n, a in enumerate(removed, 1)),
        *(form_row(a, on, "F-1") | {"fileNumber": number} for a, on, number in others),
        form_row(STAFF_ACTION, "2026-09-01", "SEC STAFF ACTION"),
    ]  # fmt: skip
    tickers = {"0": {"cik_str": LUCKIN.value, "ticker": "LKNCY", "title": "Luckin Coffee Inc."}}
    served: dict[str, Route] = {
        company_tickers_url(): json.dumps(tickers).encode(),
        submissions_url(LUCKIN): with_rows("luckin", rows, {}),
        filing_index_url(LUCKIN, F1): _bytes(f"settling_index_luckin_{F1.dashed}.json"),
        filing_document_url(LUCKIN, F1, header_document_name(F1)): _bytes(
            f"settling_header_luckin_{F1.dashed}.html"
        ),
        **{raw_url("luckin", a): WARRANTS for a in removed},
        **{search_url(LUCKIN.value, n): order_page(LUCKIN.value, STAFF_ACTION) for *_, n in others},
    }
    body = _bytes("statement_cgl_0001493152-26-011571_formf-1a.htm")
    for each in amended:
        served |= filed(LUCKIN, AccessionNumber.parse(each), "F-1/A", "f1a.htm", body)
    return served


@pytest.mark.parametrize(("back", "status"), [(3, "read"), (4, "no_prospectus")])
def test_the_busiest_call_makes_twenty_requests_and_stays_under_the_client_s_limit(
    tmp_path: Path, back: int, status: str
) -> None:
    result, asked = classified(tmp_path, "2026-10-31", busiest(back), ticker="LKNCY")
    statement, final = result.settlement.documents
    assert (statement.status, final.status) == (status, "read")
    assert [len(p.note.anchor_text) for p in statement.passed_over] == [298] * back
    assert (len(result.other_registrations), result.ipo_header_lookup.status) == (5, "read")
    assert [f.status for f in result.form25_lookups] == ["read"] * 3
    searches = [lookup.status for lookup in result.abandonment_lookups]
    assert searches == ["read"] * 3 + ["limit_reached"] * (len(searches) - 3) != ["read"] * 3
    # 1 ticker map, 1 record, 3 searches, 2 for the header, 3 Form 25s, 5 pages and 5 documents.
    assert len(set(asked)) == len(asked) == 20
    assert len(result.model_dump_json(by_alias=True)) < BUSIEST_CHARS == 30_000

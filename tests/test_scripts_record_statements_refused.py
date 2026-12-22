"""What refuses a run of the statements selector (D97): a record that disagrees, before any filing
is fetched, a filing's page or document that disagrees, an answer of a tool's that fits no file
name, a file that is there already, and too many bytes. Each prints one line, written here by hand,
and leaves every file as it was."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from listinglens.tools.args import ExtractFinancialsArgs, ListRedFlagsArgs
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.service import ToolService
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.reading_record_support import New, Row, drop, record
from tests.statement_record_support import (
    AGM,
    ATA,
    BODIES,
    CGL,
    COINBASE,
    ENTRY,
    FILED,
    HACKER,
    KEPT,
    LATEST,
    LUCKIN,
    NO_3,
    NO_4,
    RECORD,
    ROWS,
    Bodies,
    Change,
    Runner,
    committed_files,
    listing,
    refused,
    rows,
    runner,
    serve,
)


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    return runner(tmp_path, monkeypatch)


OURS, AT = "not recorded: fitness_fanatics:", "at 2026-12-19"
LATER: Row = ("0001493152-26-055555", "2026-12-15", "F-1/A", ENTRY, "formf-1a.htm")
CNFINANCE = json.loads((EDGAR_FIXTURES_DIR / "submissions_cnfinance.json").read_bytes())
HELD = "submissions_cnfinance.json"


def hold(name: str, body: bytes) -> Change:
    return lambda _, committed: committed.update({name: body})


def lose(name: str) -> Change:
    def change(_: Bodies, committed: Bodies) -> None:
        del committed[name]

    return change


def without(accession: str) -> bytes:
    """CNFinance's record without this filing."""
    held = json.loads(json.dumps(CNFINANCE))
    recent = held["filings"]["recent"]
    at = recent["accessionNumber"].index(accession)
    for column in recent.values():
        del column[at]
    return json.dumps(held).encode()


OTHER = record(New("cnfinance", "0001733868", "CNFinance", (ROWS[0],)))
# What a record decides, refused before any filing is fetched: the change, and the line printed.
BY_RECORD: dict[str, tuple[Change, str]] = {
    "name": (
        rows(*ROWS, name="Other Ltd"),
        "not confirmed: fitness_fanatics: the SEC has CIK 0002065232 as 'Other Ltd'",
    ),
    "cik": (
        rows(*ROWS, cik="0001998284"),
        "not confirmed: fitness_fanatics: the SEC has CIK 0001998284 as 'Fitness Fanatics Ltd'",
    ),
    "404": (drop(RECORD), f"{OURS} its record is 404"),
    "entry": (rows(*ROWS[:3]), f"{OURS} {AT} its entry is 333-289484, not {ENTRY}"),
    "no entry": (rows(ROWS[2]), f"{OURS} {AT} its entry is nothing, not {ENTRY}"),
    "latest": (
        rows(*ROWS, LATER),
        f"{OURS} {AT} the latest statement of {ENTRY} is {LATER[0]}, not {LATEST}",
    ),
    "none earlier": (
        rows(*ROWS[:3], ROWS[-1]),
        f"{OURS} {AT} the latest statement of {ENTRY} is its only one",
    ),
    "cnfinance": (lose(HELD), f"not recorded: cnfinance: {HELD} is not committed"),
    "cnfinance entry": (
        hold(HELD, OTHER),
        f"not recorded: cnfinance: {AT} its entry is 333-289484, not 333-226126",
    ),
    "cnfinance no. 3": (
        hold(HELD, without(NO_3.accession)),
        f"not recorded: cnfinance: {NO_3.accession} is no statement of 333-226126",
    ),
}


def types(filing: str, accession: str, said: str) -> str:
    return f"not recorded: {filing}: the index page of {accession} types {said}"


FIRST = FILED[0]
HACKERS_PAGE = f"reading_indexpage_{HACKER.at}.htm"
COINBASES, LUCKINS = f"settling_{COINBASE.at}_{COINBASE.raw}", f"settling_{LUCKIN.at}_other.htm"
ACTION: Row = ("9999999997-26-009001", "2026-12-01", "SEC STAFF ACTION", "", "filename1.pdf")
SEARCH = (
    f"https://efts.sec.gov/LATEST/search-index?q=%22declared+abandoned%22+%22{ENTRY}%22"
    "&forms=SEC+STAFF+ACTION&ciks=0002065232"
)
TOTAL = sum(len(body) for *_, body in committed_files())
THERE, APART = f"statement_indexpage_{ATA.at}.htm", f"{AGM.at}_{AGM.raw}"


def unread(bodies: Bodies, committed: Bodies) -> None:
    rows(*ROWS, ACTION)(bodies, committed)
    bodies[SEARCH] = b"{}"


BY_ANSWER: dict[str, tuple[Change, str]] = {
    "types none": (
        serve(ATA.page, listing(ATA, kind="EX-99")),
        types("aacg", ATA.accession, "nothing as F-1/A, not one file"),
    ),
    "types two": (
        serve(COINBASE.page, listing(COINBASE, COINBASE.raw, "b.htm")),
        types("coinbase", COINBASE.accession, f"{COINBASE.raw}, b.htm as S-1/A, not one file"),
    ),
    "types another": (
        serve(LUCKIN.page, listing(LUCKIN, "other.htm")),
        f"not recorded: luckin: {LUCKINS} is not committed",
    ),
    "fitness types two": (
        serve(FIRST.page, listing(FIRST, FIRST.raw, "formf-1.pdf")),
        types("fitness_fanatics", FIRST.accession, "formf-1.htm, formf-1.pdf as F-1, not one file"),
    ),
    "fitness types a pdf": (
        serve(FIRST.page, listing(FIRST, "formf-1.pdf")),
        types("fitness_fanatics", FIRST.accession, "formf-1.pdf as F-1, not HTML or text"),
    ),
    "hacker types another": (
        hold(HACKERS_PAGE, listing(HACKER, "x.htm")),
        types("hacker_interstellar", HACKER.accession, "x.htm as F-1, not ea0243202-08.htm"),
    ),
    "no committed page": (
        lose(HACKERS_PAGE),
        f"not recorded: hacker_interstellar: {HACKERS_PAGE} is not committed",
    ),
    "cgl types two": (
        serve(CGL.page, listing(CGL, CGL.raw, "b.htm")),
        types("cgl", CGL.accession, "formf-1a.htm, b.htm as F-1/A, not one file"),
    ),
    "cgl without its cik": (
        serve(CGL.page, listing(CGL, cik="0001998284")),
        f"not recorded: cgl: the index page of {CGL.accession} does not hold CIK 0001934387",
    ),
    "page 404": (
        drop(NO_3.page),
        f"not recorded: cnfinance: the index page of {NO_3.accession} is 404",
    ),
    "another filing's page": (
        serve(NO_3.page, listing(NO_4)),
        f"not recorded: cnfinance: MalformedPayload: Malformed payload from {NO_3.page}: ",
    ),
    "document 404": (drop(AGM.main), f"not recorded: agmh: {AGM.raw} is 404"),
    "document empty": (serve(NO_4.main, b""), f"not recorded: cnfinance: {NO_4.raw} is empty"),
    "no cut point": (
        serve(CGL.main, b"x" * 400_001),
        "not recorded: cgl: formf-1a.htm has no cut point in its window",
    ),
    "another start": (
        serve(COINBASE.main, b" " + BODIES[COINBASE.main]),
        f"not recorded: coinbase: {COINBASE.raw} does not begin with {COINBASES}",
    ),
    "a tool's search": (unread, f"{OURS} MalformedPayload: Malformed payload from {SEARCH}: "),
    "there": (hold(THERE, b"held"), f"{THERE} exists already"),
    "cap": (
        serve(ATA.page, listing(ATA) + b" " * 3_000_000),
        f"{TOTAL + 3_000_000:,} bytes in 28 files, over 3,000,000",
    ),
}


@pytest.mark.parametrize("why", [*BY_RECORD, *BY_ANSWER])
def test_a_record_or_an_answer_that_disagrees_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], why: str
) -> None:
    change, told = (BY_RECORD | BY_ANSWER)[why]
    harness = run(change)
    err = refused(harness, capsys)
    assert err == told or ("MalformedPayload" in told and err.startswith(told))
    assert why in BY_ANSWER or not any("/Archives/" in url for url in harness.asked())


def test_each_filing_refused_in_one_run_prints_its_own_line_and_nothing_is_written(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    """The run goes on past a refusal of either kind, a rule's or an unreadable page's."""
    wrong = [BY_ANSWER[why] for why in ("types none", "another filing's page", "cgl types two")]

    def change(bodies: Bodies, committed: Bodies) -> None:
        for one, _ in wrong:
            one(bodies, committed)

    harness = run(change)
    before = {name: (harness.edgar / name).read_bytes() for name in harness.held()}
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["statements"])
    out, err = capsys.readouterr()
    assert (caught.value.code, out, len(err.splitlines())) == (1, "", 3)
    for line, (_, told) in zip(err.splitlines(), wrong, strict=True):
        assert line == told or ("MalformedPayload" in told and line.startswith(told))
    assert {name: (harness.edgar / name).read_bytes() for name in harness.held()} == before
    assert not (harness.edgar.parent / "scratch").exists()


def test_a_whole_document_kept_already_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    (harness.edgar.parent / "scratch").mkdir()
    (harness.edgar.parent / "scratch" / APART).write_bytes(b"held")
    assert refused(harness, capsys) == f"{KEPT}/{APART} exists already"


FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK0002065232.json"


class _Asking(ToolService):
    """The tools, if list_red_flags came to read the company's facts too."""

    def list_red_flags(self, args: ListRedFlagsArgs) -> ListRedFlagsResult:
        self.extract_financials(ExtractFinancialsArgs(cik=args.cik))
        return super().list_red_flags(args)


def test_an_answer_that_fits_no_file_name_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    facts = b'{"cik": 2065232, "entityName": "Fitness Fanatics Ltd", "facts": {}}'
    harness = run(serve(FACTS, facts))
    monkeypatch.setattr(harness.module.statements, "ToolService", _Asking)
    told = f"{OURS} a tool asked for {FACTS}, which fits no file name"
    assert refused(harness, capsys) == told and FACTS in harness.asked()


SEARCHES = "https://efts.sec.gov/LATEST/search-index?"
CONCERN = "q=%22substantial+doubt%22+%22going+concern%22&forms=10-K%2C10-K405%2C10KSB%2C20-F%2C6-K"
FOLDER = "https://www.sec.gov/Archives/edgar/data"
NAMED = {
    SEARCH: f"statement_search_fitness_fanatics_{ENTRY}.json",
    f"{SEARCHES}{CONCERN}&ciks=0002065232": "statement_search_fitness_fanatics_going_concern.json",
    f"{SEARCHES}{CONCERN}&ciks=0002065232&from=100": (
        "statement_search_fitness_fanatics_going_concern_from100.json"
    ),
    f"{FOLDER}/2065232/000149315226053883/ex-fee.htm": (
        f"statement_fitness_fanatics_{LATEST}_ex-fee.htm"
    ),
}
UNNAMED = (
    FACTS,
    "https://data.sec.gov/submissions/CIK0001998284.json",
    "https://www.sec.gov/files/company_tickers.json",
    f"{SEARCHES}{CONCERN}&ciks=0001998284",  # another company's
    f"{SEARCHES}{CONCERN}&ciks=0002065232&startdt=2026-01-01",
    f"{SEARCHES}{CONCERN}&ciks=0002065232&from=x",
    f"{SEARCHES}q=%22other+words%22&ciks=0002065232",
    f"{FOLDER}/1998284/000149315226053883/ex-fee.htm",  # another company's
    f"{FOLDER}/2065232/000149315226053883/",
)


def test_a_name_is_given_only_to_exactly_the_url_it_describes(run: Runner) -> None:
    module = run(None).module.statements
    assert {url: module.tool_file(module.FITNESS, url) for url in NAMED} == NAMED
    for url in UNNAMED:
        with pytest.raises(module.Refused) as caught:
            module.tool_file(module.FITNESS, url)
        assert str(caught.value) == f"{OURS} a tool asked for {url}, which fits no file name"

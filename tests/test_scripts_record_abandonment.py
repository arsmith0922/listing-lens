"""The abandonment selector (D96): Jingrui Wang Pu's committed record and Lafayette Energy's fetched
one, each search the product's own functions ask for, Lafayette's latest statement whole in
.scratch/abandonment/ and as a window, its index page, and whatever else the tools ask for at DAY,
written only once every check passes. A mock serves everything, Lafayette's rows between the ones
the architect read are stand-ins, and every expectation here is written by hand."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx
import pytest

from listinglens.domain.identifiers import Cik
from listinglens.flags.warning_search import going_concern_query
from listinglens.ingestion.endpoints import full_text_search_url
from listinglens.ingestion.service import IngestionService
from listinglens.routes.abandonment import abandonment_query
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.efts_pages import hit, page
from tests.form25_record_support import CONTACT, Run, harness_builder
from tests.reading_record_support import New, Row, cut, drop, record, said, scratch
from tests.test_payloads_index_page import FORMAT, _doc, _page, _table

Bodies = dict[str, bytes]
Change = Callable[[Bodies, Bodies], None]
Runner = Callable[[Change | None], Run]
EDGAR, KEPT = "tests/fixtures/edgar", ".scratch/abandonment"
JINGRUI, LAFAYETTE = "0001998284", "0001936031"
FIRST, SECOND, THEIRS = "333-285871", "333-298785", "333-276319"
ORDER, ORDER_TWO = "9999999997-26-001188", "9999999997-26-001309"
S1A, RAW = "0001654954-25-003034", "lafayette_s1a.htm"
ROWS: tuple[Row, ...] = (
    ("0001654954-23-002887", "2023-03-10", "S-1", "333-270446", "l1.htm"),
    ("0001654954-23-010733", "2023-08-17", "RW", "333-270446", "l2.htm"),
    ("0001654954-23-016075", "2023-12-29", "S-1", THEIRS, "l3.htm"),
    (S1A, "2025-03-19", "S-1/A", THEIRS, RAW),
    (ORDER_TWO, "2026-08-07", "SEC STAFF ACTION", "", "filename1.pdf"),
)
OURS = New("lafayette_energy", LAFAYETTE, "Lafayette Energy Corp", ROWS)
FOLDER = "https://www.sec.gov/Archives/edgar/data/1936031/000165495425003034"
RECORD = f"https://data.sec.gov/submissions/CIK{LAFAYETTE}.json"
INDEX, MAIN = f"{FOLDER}/{S1A}-index.htm", f"{FOLDER}/{RAW}"
HELD = "submissions_jingrui_wang_pu.json"
COMMITTED = {HELD: (EDGAR_FIXTURES_DIR / HELD).read_bytes()}
WHOLE = "".join(f"<p>line {n} of the offering</p>\n" for n in range(7_000)).encode()


def search_url(cik: str, number: str) -> str:
    asked = f"q=%22declared+abandoned%22+%22{number}%22&forms=SEC+STAFF+ACTION&ciks={cik}"
    return f"https://efts.sec.gov/LATEST/search-index?{asked}"


def found(*orders: str) -> bytes:
    """A search page with one hit for each order, null and empty where a real order's hit is."""
    hits: list[dict[str, object]] = []
    for order in orders:
        one = hit(1, adsh=order, name="filename1.pdf", form="SEC STAFF ACTION", file_type="ORDER")
        source = one["_source"]
        assert isinstance(source, dict)
        source |= {"period_ending": None, "file_description": None, "file_num": [], "film_num": []}
        hits.append(one)
    return page(hits, total=len(hits))


def listed(name: str = RAW, kind: str = "S-1/A") -> bytes:
    return _page(_table(FORMAT, _doc("1", "S-1/A", name, kind)), named=S1A)


ASKED, NEVER = search_url(JINGRUI, FIRST), search_url(JINGRUI, SECOND)
OTHER = search_url(LAFAYETTE, THEIRS)
BODIES: Bodies = {ASKED: found(ORDER), NEVER: found(), OTHER: found(ORDER_TWO)}
BODIES |= {RECORD: record(OURS), INDEX: listed(), MAIN: WHOLE}
# Each file a run commits, in order, with the URL its bytes came from.
FILES = (
    ("submissions_lafayette_energy.json", RECORD),
    (f"abandonment_search_jingrui_wang_pu_{FIRST}.json", ASKED),
    (f"abandonment_search_jingrui_wang_pu_{SECOND}.json", NEVER),
    (f"abandonment_search_lafayette_energy_{THEIRS}.json", OTHER),
    (f"abandonment_indexpage_lafayette_energy_{S1A}.htm", INDEX),
    (f"abandonment_lafayette_energy_{S1A}_{RAW}", MAIN),
)
WHOLE_NAME = f"lafayette_energy_{S1A}_{RAW}"
TOTAL = sum(len(cut(BODIES[url])) for _, url in FILES)


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None) -> Run:
        bodies, committed = dict(BODIES), dict(COMMITTED)
        if change is not None:
            change(bodies, committed)
        harness = builder(bodies, committed)
        monkeypatch.setattr(harness.module.abandonment, "SCRATCH", tmp_path / "scratch")
        return harness

    return _run


def serve(url: str, body: bytes) -> Change:
    return lambda bodies, _: bodies.update({url: body})


def rows(*held: Row, name: str = OURS.name, cik: str = OURS.cik) -> Change:
    """Lafayette's record served with these rows, name and CIK."""
    return serve(RECORD, record(New(OURS.stem, cik, name, held)))


def refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> str:
    """The run refused: exit 1, one line, and every file, recorded or kept apart, as it was."""

    def files() -> Bodies:
        held = harness.edgar.parent.rglob("*")
        return {str(path): path.read_bytes() for path in held if path.is_file()}

    before = files()
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["abandonment"])
    out, err = capsys.readouterr()
    assert (caught.value.code, out, err.count("\n"), files()) == (1, "", 1, before)
    return str(err.removesuffix("\n"))


def test_the_selector_is_listed_and_gated_like_the_others(
    run: Runner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    module = harness.module
    assert "abandonment" in module.SELECTORS and "abandonment" in (module.__doc__ or "")
    found_in = module.abandonment
    held = (found_in.DAY, found_in.WINDOW, found_in.CAP)
    assert held == (date(2026, 12, 19), 165_536, 3_000_000)
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    assert refused(harness, capsys).startswith("Refusing to run")
    assert harness.seen == []


def test_one_run_commits_each_file_and_keeps_the_whole_statement(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["abandonment"])
    captured = capsys.readouterr()
    bodies = [cut(BODIES[url]) for _, url in FILES]
    lines = [said(f"{EDGAR}/{n}", body) for (n, _), body in zip(FILES, bodies, strict=True)]
    at = "at 2026-12-19 asked for 0 more"
    told = f"the latest statement of {THEIRS} is the S-1/A {S1A} of 2025-03-19, {RAW}"
    lines[3:3] = [f"jingrui_wang_pu: list_red_flags {at}"]
    lines[5:5] = [f"lafayette_energy: {told}"]
    lines.append(said(f"{KEPT}/{WHOLE_NAME}", WHOLE))
    lines.append(f"lafayette_energy: classify_pathway and list_red_flags {at}")
    lines.append(f"6 files, {TOTAL:,} bytes in {EDGAR}, 1 document, {len(WHOLE):,} bytes in {KEPT}")
    out = captured.out.splitlines()
    assert out[: len(lines)] == lines and out[len(lines)].startswith("wrote ")
    assert out[-1] == f"in all: 6 files, {TOTAL:,} bytes (the manifest not counted)"
    assert captured.err == "" and CONTACT not in captured.out
    assert harness.held() == sorted(["manifest.json", HELD, *(name for name, _ in FILES)])
    assert scratch(harness) == [WHOLE_NAME]
    assert (harness.edgar.parent / "scratch" / WHOLE_NAME).read_bytes() == WHOLE
    entries = json.loads((harness.edgar / "manifest.json").read_bytes())[2:]  # after the seeded two
    assert [(entry["file"], entry["url"]) for entry in entries] == list(FILES)
    for (name, _), body, entry in zip(FILES, bodies, entries, strict=True):
        assert (harness.edgar / name).read_bytes() == body, name
        assert entry["sha256"] == hashlib.sha256(body).hexdigest(), name
    assert 165_400 < len(bodies[-1]) <= 165_536 < len(WHOLE)
    assert (entries[-1]["trimmed"], entries[-1]["full_size"]) == (True, len(WHOLE))
    assert entries[-1]["full_sha256"] == hashlib.sha256(WHOLE).hexdigest()
    assert not any("trimmed" in entry for entry in entries[:-1])
    # Each URL once, and Jingrui Wang Pu's committed record never.
    assert sorted(harness.asked()) == sorted(BODIES)


def test_each_search_is_recorded_at_the_url_the_product_requests(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["abandonment"])
    capsys.readouterr()
    entries = json.loads((harness.edgar / "manifest.json").read_bytes())
    recorded = {entry["file"]: entry["url"] for entry in entries}
    requested: list[str] = []

    class Client:
        def get(self, url: str) -> httpx.Response:
            requested.append(url)
            return httpx.Response(200, content=found())

    for cik, name in ((JINGRUI, FILES[1][0]), (JINGRUI, FILES[2][0]), (LAFAYETTE, FILES[3][0])):
        ask = abandonment_query(Cik.parse(cik), name[-15:-5])
        service = IngestionService(Client())
        service.search_documents(ask.query, forms=ask.forms, ciks=ask.ciks, window=ask.window)
        assert recorded[name] == requested.pop() and requested == []


# An annual report makes list_red_flags search for going-concern doubt (D87) and read what matches.
ANNUAL: Row = ("0001654954-24-004001", "2024-04-01", "10-K", "000-1", "l10k.htm")
CONCERN = going_concern_query(Cik.parse(LAFAYETTE))
SEARCH = full_text_search_url(CONCERN.query, forms=CONCERN.forms, ciks=CONCERN.ciks)
REPORT = "https://www.sec.gov/Archives/edgar/data/1936031/000165495424004001/l10k.htm"
MATCHED = page([hit(1, adsh=ANNUAL[0], name="l10k.htm", cik=LAFAYETTE)], total=1)


def annual(search: bytes = MATCHED) -> Change:
    held = record(OURS._replace(rows=(*ROWS[:3], ANNUAL, *ROWS[3:])))
    return lambda b, _: b.update({RECORD: held, SEARCH: search, REPORT: b"<p>A report.</p>"})


def test_whatever_else_a_tool_asks_for_is_recorded_whole(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(annual())
    harness.module.main(["abandonment"])
    out = capsys.readouterr().out
    assert "classify_pathway and list_red_flags at 2026-12-19 asked for 2 more\n" in out
    more = "abandonment_search_lafayette_energy_going_concern.json"
    assert (harness.edgar / more).read_bytes() == MATCHED
    report = f"abandonment_lafayette_energy_{ANNUAL[0]}_l10k.htm"
    assert (harness.edgar / report).read_bytes() == b"<p>A report.</p>"
    assert len(harness.held()) == 10 and len(set(harness.asked())) == len(harness.asked())


OUR, THEIR = "not recorded: lafayette_energy:", "not recorded: jingrui_wang_pu:"
RULE, FOR = "at 2026-12-19 the rule searches", "the search for"
NAMED, TYPED = "not confirmed: lafayette_energy: the SEC has CIK", "the index page types"
FORM = f"as S-1/A, and the record names {RAW}"
MALFORMED = f"{OUR} MalformedPayload: "  # then the product's own words
ODD = "0009999999-26-000001"
MORE: list[Row] = [
    (f"0001654954-24-00000{n}", f"2024-0{n}-02", "S-1", f"333-{n}", "s.htm") for n in (1, 2, 3)
]
BARE = record(New("jingrui_wang_pu", JINGRUI, "Jingrui Wang Pu", (MORE[0],)))
# What a record decides, refused before any search: the change, and the line printed.
BY_RECORD: dict[str, tuple[Change, str]] = {
    "none": (rows(*ROWS[:4]), f"{OUR} {RULE} nothing, not {THEIRS} alone"),
    "two": (rows(ROWS[0], *ROWS[2:]), f"{OUR} {RULE} {THEIRS}, 333-270446, not {THEIRS} alone"),
    "past the limit": (
        rows(*ROWS[2:], *MORE),
        f"{OUR} {RULE} 333-3, 333-2, 333-1, {THEIRS}, not {THEIRS} alone",
    ),
    "held": (lambda _, h: h.update({HELD: BARE}), f"{THEIR} {RULE} nothing, not {FIRST} alone"),
    "name": (rows(*ROWS, name="Other Corp"), f"{NAMED} {LAFAYETTE} as 'Other Corp'"),
    "cik": (rows(*ROWS, cik=JINGRUI), f"{NAMED} {JINGRUI} as 'Lafayette Energy Corp'"),
    "404": (drop(RECORD), f"{OUR} its record is 404"),
}
BY_ANSWER: dict[str, tuple[Change, str]] = {
    "unread": (serve(OTHER, b"{}"), MALFORMED),
    "full": (
        serve(ASKED, found(*[ORDER] * 100)),
        f"{THEIR} {FOR} {FIRST} fills its page of 100 hits",
    ),
    "nothing": (serve(ASKED, found()), f"{THEIR} {FOR} {FIRST} matches nothing, not {ORDER}"),
    "another": (serve(OTHER, found(ODD)), f"{OUR} {FOR} {THEIRS} matches {ODD}, not {ORDER_TWO}"),
    "negative": (
        serve(NEVER, found(ORDER)),
        f"{THEIR} {FOR} {SECOND} matches {ORDER}, not nothing",
    ),
    "odd": (serve(NEVER, found(ODD)), f"{THEIR} {FOR} {SECOND} matches {ODD}, not nothing"),
    "page": (serve(INDEX, b"<html></html>"), MALFORMED),
    "typed": (serve(INDEX, listed("x.htm")), f"{OUR} {TYPED} x.htm {FORM}"),
    "untyped": (serve(INDEX, listed(kind="EX-99")), f"{OUR} {TYPED} nothing {FORM}"),
    "document": (drop(MAIN), f"{OUR} {RAW} is 404"),
    "empty": (serve(MAIN, b""), f"{OUR} {RAW} is empty or has no cut point in its window"),
    "a tool's search": (annual(b"{}"), MALFORMED),
    "there": (lambda _, h: h.update({FILES[3][0]: b"x"}), f"{FILES[3][0]} exists already"),
    "cap": (
        serve(INDEX, listed() + b" " * 3_000_000),
        f"{TOTAL + 3_000_000:,} bytes in 6 files, over 3,000,000",
    ),
}


@pytest.mark.parametrize("why", [*BY_RECORD, *BY_ANSWER])
def test_a_record_or_an_answer_that_disagrees_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], why: str
) -> None:
    change, told = (BY_RECORD | BY_ANSWER)[why]
    harness = run(change)
    err = refused(harness, capsys)
    assert err == told or (told == MALFORMED and err.startswith(told))
    assert why in BY_ANSWER or not any("efts" in url for url in harness.asked())


def test_a_whole_statement_kept_already_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    (harness.edgar.parent / "scratch").mkdir()
    (harness.edgar.parent / "scratch" / WHOLE_NAME).write_bytes(b"held")
    assert refused(harness, capsys) == f"{KEPT}/{WHOLE_NAME} exists already"

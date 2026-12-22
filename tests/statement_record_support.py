"""What the mock serves the statements selector's tests (D97), and what a run of it should commit,
keep and print, all written by hand: the 21 filings in the order the run takes them, Fitness
Fanatics' record built on Xiao-I's, each index page and each main document. Its three earlier
statements' accessions are stand-ins, as Austin's run records the real ones. CNFinance's record and
the two index pages already committed are the real fixtures. Nothing touches the network."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple

import pytest

from tests.conftest import EDGAR_FIXTURES_DIR
from tests.form25_record_support import Run, harness_builder
from tests.reading_record_support import New, Row, cut, record, said
from tests.test_payloads_index_page import FORMAT, _doc, _page, _table

Bodies = dict[str, bytes]
Change = Callable[[Bodies, Bodies], None]
Runner = Callable[[Change | None], Run]
Counted = tuple[int, int, int, int, int]
EDGAR, KEPT = "tests/fixtures/edgar", ".scratch/statements"
ENTRY, LATEST, BEFORE = "333-298340", "0001493152-26-053883", "0001493152-26-050003"
ROWS: Final[tuple[Row, ...]] = (
    ("0001493152-25-011001", "2025-08-12", "F-1", "333-289484", "f1.htm"),
    ("9999999995-25-003001", "2025-09-30", "EFFECT", "333-289484", "xslEFFECTX01/primary_doc.xml"),
    ("0001493152-26-037001", "2026-08-13", "RW", "333-289484", "rw.htm"),
    ("0001493152-26-037002", "2026-08-14", "F-1", ENTRY, "formf-1.htm"),
    ("0001493152-26-043003", "2026-09-22", "F-1/A", ENTRY, "formf-1a.htm"),
    (BEFORE, "2026-11-03", "F-1/A", ENTRY, "formf-1a.htm"),
    (LATEST, "2026-11-24", "F-1/A", ENTRY, "formf-1a.htm"),
)
FITNESS = New("fitness_fanatics", "0002065232", "Fitness Fanatics Ltd", ROWS)
RECORD = "https://data.sec.gov/submissions/CIK0002065232.json"

NONE: Final[Counted] = (0, 0, 0, 0, 0)
WHOLE: Final[Counted] = (3, 2, 0, 0, 0)  # a contents entry, a heading and a use in a sentence
BIG: Final[Counted] = (4, 3, 1, 1, 0)  # the same, then a heading and the phrase past the window
EXHIBIT: Final[Counted] = (0, 0, 0, 0, 1)
INSIDE: Final[Counted] = (1, 0, 0, 0, 1)  # exhibit-only, with a use inside a sentence (CGL)


class Filing(NamedTuple):
    stem: str
    cik: str
    accession: str
    form: str
    raw: str  # the file its page types as its form
    how: str  # page, whole, record or apart, as statement_cases has it
    counted: Counted = NONE
    held: bool = False  # its index page is committed already

    @property
    def at(self) -> str:
        return f"{self.stem}_{self.accession}"

    def url(self, name: str) -> str:
        folder = f"{int(self.cik)}/{self.accession.replace('-', '')}"
        return f"https://www.sec.gov/Archives/edgar/data/{folder}/{name}"

    @property
    def page(self) -> str:
        return self.url(f"{self.accession}-index.htm")

    @property
    def main(self) -> str:
        return self.url(self.raw)


def _filing(stem: str, cik: str, rest: str, how: str, counted: Counted = NONE) -> Filing:
    accession, form, raw = rest.split()
    return Filing(stem, cik, accession, form, raw, how, counted)


ATA = _filing("aacg", "0001420529", "0001145549-08-000147 F-1/A h00839a2fv1za.htm", "page")
LUCKIN = _filing("luckin", "0001767582", "0001047469-19-002872 F-1/A a2238583zf-1a.htm", "page")
COINBASE = _filing(
    "coinbase",
    "0001679788",
    "0001628280-21-005373 S-1/A coinbaseglobalincs-1a2.htm",
    "whole",
    WHOLE,
)
NO_4 = Filing(
    "cnfinance",
    "0001733868",
    "0001193125-18-317180",
    "F-1/A",
    "d544187df1a.htm",
    "record",
    EXHIBIT,
    True,
)
NO_3 = NO_4._replace(accession="0001193125-18-314099", counted=WHOLE, held=False)
FILED = tuple(
    Filing(FITNESS.stem, FITNESS.cik, accession, form, raw, "record", counted)
    for (accession, _, form, _, raw), counted in zip(
        ROWS[3:], (WHOLE, WHOLE, BIG, EXHIBIT), strict=True
    )
)
HACKER = Filing(
    "hacker_interstellar",
    "0002070237",
    "0001213900-26-015852",
    "F-1",
    "ea0243202-08.htm",
    "record",
    WHOLE,
    True,
)
CGL = _filing("cgl", "0001934387", "0001493152-26-017168 F-1/A formf-1a.htm", "record", INSIDE)
AGM = _filing(
    "agmh", "0001705402", "0001185185-25-002066 F-1/A agmhf1a2121625.htm", "apart", EXHIBIT
)
FILINGS: Final = (
    ATA,
    _filing("agmh", "0001705402", "0001213900-17-012457 F-1/A ff12017a7_agmgroup.htm", "page"),
    _filing("aixi", "0001935172", "0001213900-23-017726 F-1/A ff12023a2_xiaoicorp.htm", "page"),
    LUCKIN,
    _filing(
        "trans_american",
        "0001990446",
        "0001683168-24-000829 S-1/A transamaqua_s1a4.htm",
        "whole",
        WHOLE,
    ),
    COINBASE,
    _filing(
        "coinbase",
        "0001679788",
        "0001628280-21-006850 424B4 coinbaseglobalinc424b.htm",
        "whole",
        WHOLE,
    ),
    _filing("spotify", "0001639920", "0001193125-18-092759 F-1/A d494294df1a.htm", "whole", WHOLE),
    _filing(
        "spotify", "0001639920", "0001193125-18-105231 424B4 d494294d424b4.htm", "whole", WHOLE
    ),
    _filing(
        "amplitude", "0001866692", "0001193125-21-271522 S-1/A d143868ds1a.htm", "whole", WHOLE
    ),
    _filing(
        "amplitude", "0001866692", "0001193125-21-284799 424B4 d143868d424b4.htm", "whole", WHOLE
    ),
    NO_4,
    NO_3,
    *FILED,
    HACKER,
    CGL,
    CGL._replace(accession="0001493152-26-011571"),
    AGM,
)


def listing(filing: Filing, *names: str, kind: str | None = None, cik: str | None = None) -> bytes:
    """An index page of the filing that types these files as its form, or its own one."""
    form = filing.form if kind is None else kind
    rows = [_doc(str(n), "x", name, form) for n, name in enumerate(names or (filing.raw,), 1)]
    page = _page(_table(FORMAT, *rows, _doc("9", "x", "ex5.htm", "EX-5.1")), named=filing.accession)
    return page + f"<p>CIK={filing.cik if cik is None else cik}</p>".encode()


def document(filing: Filing) -> bytes:
    """A main document that holds exactly the words its counts say."""
    head = f"<html><body>\n<p>{filing.accession} {filing.raw}</p>\n"
    entry = "<table><tr><td>Risk Factors</td><td>12</td></tr></table>\n"
    use = '<p>Read "<i>Risk Factors</i>" before you decide.</p>\n'
    only = "<p>The company files this amendment as an exhibit-only filing.</p>\n"
    past = "<p>RISK FACTORS</p>\n<p>This is a firm commitment initial public offering.</p>\n"
    whole = head + entry + use + "<p><b>Risk&nbsp;Factors</b></p>\n"
    texts = {NONE: head, WHOLE: whole, EXHIBIT: head + only, INSIDE: head + only + use}
    texts[BIG] = whole + "".join(f"<p>line {n}</p>\n" for n in range(30_000)) + past
    return texts[filing.counted].encode()


BODIES: Bodies = {RECORD: record(FITNESS)}
BODIES |= {f.page: listing(f) for f in FILINGS if not f.held}
BODIES |= {f.main: document(f) for f in FILINGS if f.how != "page"}
PAGES_HELD = tuple(f"reading_indexpage_{f.at}.htm" for f in FILINGS if f.held)
COMMITTED: Final[Bodies] = (
    {
        name: (EDGAR_FIXTURES_DIR / name).read_bytes()
        for name in ("submissions_cnfinance.json", *PAGES_HELD)
    }
    | {  # the start of each main document the settle step reads, as D86 committed it
        f"settling_{f.at}_{f.raw}": document(f)[:60] for f in FILINGS if f.how in ("page", "whole")
    }
)


def committed_files() -> list[tuple[str, str, bytes]]:
    """Each file a run commits, in order, with its URL and its bytes, by hand."""
    files = [("submissions_fitness_fanatics.json", RECORD, BODIES[RECORD])]
    for f in FILINGS:
        if f.how != "apart" and not f.held:
            files.append((f"statement_indexpage_{f.at}.htm", f.page, BODIES[f.page]))
        if f.how == "record":
            body = BODIES[f.main]
            kept = body if len(body) <= 400_000 else cut(body)
            files.append((f"statement_{f.at}_{f.raw}", f.main, kept))
    return files


def kept_files() -> list[tuple[str, bytes]]:
    """Each file a run keeps in .scratch/statements/ only, in order."""
    files: list[tuple[str, bytes]] = []
    for f in FILINGS:
        files += [(f"indexpage_{f.at}.htm", BODIES[f.page])] if f.how == "apart" else []
        files += [(f"{f.at}_{f.raw}", BODIES[f.main])] if f.how != "page" else []
    return files


def counts_said(path: str, n: Counted) -> str:
    return (
        f'{path}: "risk factors" {n[0]}, alone on a line {n[1]}, "this is a firm commitment '
        f'initial public offering" {n[2]}, "firm commitment initial public offering" {n[3]}, '
        f'"exhibit-only" {n[4]}'
    )


def printed(stage: str = "in_registration") -> list[str]:
    """Every line a run prints before writing, in order, by hand."""
    commit = {url: said(f"{EDGAR}/{name}", body) for name, url, body in committed_files()}
    lines = [commit[RECORD]]
    for f in FILINGS:
        if f.how == "apart":
            lines.append(said(f"{KEPT}/indexpage_{f.at}.htm", BODIES[f.page]))
        lines += [commit[url] for url in (f.page, f.main) if url in commit]
        if f.how != "page":
            path = f"{KEPT}/{f.at}_{f.raw}"
            lines += [said(path, BODIES[f.main]), counts_said(path, f.counted)]
    answers = "at 2026-12-19 classify_pathway answers candidates offering_forms_alike"
    lines.append(f"fitness_fanatics: {answers}, stage {stage}")
    lines.append("fitness_fanatics: it and list_red_flags asked for 0 more")
    total, whole = sum(len(b) for *_, b in committed_files()), sum(len(b) for _, b in kept_files())
    lines.append(f"28 files, {total:,} bytes in {EDGAR}, 18 files, {whole:,} bytes in {KEPT}")
    return lines


def runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None) -> Run:
        bodies, committed = dict(BODIES), dict(COMMITTED)
        if change is not None:
            change(bodies, committed)
        harness = builder(bodies, committed)
        monkeypatch.setattr(harness.module.statements, "SCRATCH", tmp_path / "scratch")
        return harness

    return _run


def serve(url: str, body: bytes) -> Change:
    return lambda bodies, _: bodies.update({url: body})


def rows(*held: Row, name: str = FITNESS.name, cik: str = FITNESS.cik) -> Change:
    """Fitness Fanatics' record served with these rows, name and CIK."""
    return serve(RECORD, record(New(FITNESS.stem, cik, name, held)))


def refused(harness: Run, capsys: pytest.CaptureFixture[str], selector: str = "statements") -> str:
    """The run refused: exit 1, one line, and every file, recorded or kept apart, as it was."""

    def files() -> Bodies:
        held = harness.edgar.parent.rglob("*")
        return {str(path): path.read_bytes() for path in held if path.is_file()}

    before = files()
    with pytest.raises(SystemExit) as caught:
        harness.module.main([selector])
    out, err = capsys.readouterr()
    assert (caught.value.code, out, err.count("\n"), files()) == (1, "", 1, before)
    return str(err.removesuffix("\n"))
